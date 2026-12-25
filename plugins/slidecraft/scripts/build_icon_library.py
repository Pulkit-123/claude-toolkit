#!/usr/bin/env python3
"""Mine a template deck YOU supply for native-vector icons and build icon_library.json.

Nothing is shipped: no template deck, no curation file, no icons. All three live in your slidecraft
folder ($SLIDECRAFT_HOME, else ~/.slidecraft). Check that the deck's licence allows this use.
See BRING-YOUR-OWN.md.

  icon_pack.pptx      your template deck (or set SLIDECRAFT_ICON_PACK to its path)
  icon_curation.json  written by you (or your Claude) after looking at the `candidates` sheets

How extraction works
--------------------
1. Walk every slide's shape tree (groups included), composing group transforms (offset, scale,
   flip, rotation) so every leaf is expressed in absolute slide EMU.
2. A node is an ICON CANDIDATE when it is a single custGeom freeform, or a group whose leaves are
   all custGeom freeforms (plus plain ellipse/rect parts), has no text/picture, is small (each
   side 0.12 to 1.6 in), is not extremely thin, and has a solid-filled main colour. Larger nodes
   are descended into instead.
3. The leaf paths are flattened to one fixed canvas (longest side = 1000 units, aspect kept) and
   serialised as SVG-like path strings: "M x y L x y C x1 y1 x2 y2 x y Z". Each source a:path
   stays a separate path (so overlapping same-colour pieces union rather than XOR). Leaves that
   are white or the slide background colour are role "cut" (rendered as a second colour,
   default white, or subtracted as real holes when they sit fully inside a main part).
4. Near-duplicates are dropped by comparing normalised, quantised path data.
5. Curation is data, not code: icon_curation.json maps a stable candidate key
   ("s<slide>:<shape id path>" or "svg:image<N>") to {name, group, tags, desc}. Only curated candidates reach the library, so
   rebuilding is reproducible. Use `candidates` to render contact sheets and curate by eye.

Usage (macOS: python3, Windows: py):
  python3 scripts/build_icon_library.py candidates [out_dir]   # extract + contact sheets of ALL candidates
  python3 scripts/build_icon_library.py build                  # write icon_library.json from curation
  python3 scripts/build_icon_library.py catalog                # write ICON_CATALOG.md and icon_catalog*.png
  python3 scripts/build_icon_library.py svg                    # report which pack SVGs are path-only
Needs: lxml, Pillow. shapely is used if present for hole subtraction.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import sys
import zipfile
from pathlib import Path

from lxml import etree

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dsl.userdata import ICON_LIBRARY_PATH, USER_DIR  # noqa: E402

PACK = Path(os.environ.get("SLIDECRAFT_ICON_PACK") or USER_DIR / "icon_pack.pptx").expanduser()
CURATION = USER_DIR / "icon_curation.json"
OUT_JSON = ICON_LIBRARY_PATH

NS = {
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
}
A = "{%s}" % NS["a"]
P = "{%s}" % NS["p"]
EMU_IN = 914400.0
CANVAS = 1000.0

MIN_SIDE_IN = 0.12
MAX_SIDE_IN = 1.6
MAX_ASPECT = 3.0


# --------------------------------------------------------------------------- affine helpers
def mat_mul(m, n):
    """Return m*n for 2x3 affine matrices (a, b, c, d, e, f); applies n first, then m."""
    a1, b1, c1, d1, e1, f1 = m
    a2, b2, c2, d2, e2, f2 = n
    return (a1 * a2 + c1 * b2, b1 * a2 + d1 * b2,
            a1 * c2 + c1 * d2, b1 * c2 + d1 * d2,
            a1 * e2 + c1 * f2 + e1, b1 * e2 + d1 * f2 + f1)


def mat_apply(m, x, y):
    a, b, c, d, e, f = m
    return (a * x + c * y + e, b * x + d * y + f)


def xfrm_matrix(xfrm, child_box=None):
    """Matrix mapping a shape's local frame to its parent's coordinates.

    Local frame: for a shape, (0,0)-(cx,cy); for a group, child space (chOff, chExt).
    """
    off = xfrm.find(A + "off")
    ext = xfrm.find(A + "ext")
    ox, oy = float(off.get("x")), float(off.get("y"))
    cx, cy = float(ext.get("cx")), float(ext.get("cy"))
    rot = int(xfrm.get("rot", "0")) / 60000.0
    flip_h = xfrm.get("flipH") in ("1", "true")
    flip_v = xfrm.get("flipV") in ("1", "true")
    if child_box is not None:
        chx, chy, chw, chh = child_box
    else:
        chx, chy, chw, chh = 0.0, 0.0, cx, cy
    sx = cx / chw if chw else 1.0
    sy = cy / chh if chh else 1.0
    m = (1, 0, 0, 1, -chx, -chy)                      # to child-origin
    m = mat_mul((sx, 0, 0, sy, 0, 0), m)              # scale to the parent extent, origin at (0,0)
    ccx, ccy = cx / 2.0, cy / 2.0
    if flip_h:
        m = mat_mul((-1, 0, 0, 1, cx, 0), m)
    if flip_v:
        m = mat_mul((1, 0, 0, -1, 0, cy), m)
    if rot:
        th = math.radians(rot)
        cs, sn = math.cos(th), math.sin(th)
        r = (cs, sn, -sn, cs, ccx - cs * ccx + sn * ccy, ccy - sn * ccx - cs * ccy)
        m = mat_mul(r, m)
    return mat_mul((1, 0, 0, 1, ox, oy), m)


# --------------------------------------------------------------------------- colour
def load_theme(z):
    t = etree.fromstring(z.read("ppt/theme/theme1.xml"))
    cs = t.find(".//a:clrScheme", NS)
    out = {}
    for el in cs:
        tag = etree.QName(el).localname
        c = el[0]
        out[tag] = c.get("val") if etree.QName(c).localname == "srgbClr" else c.get("lastClr", "000000")
    return out


def resolve_color(fill_el, theme):
    """Return (hex, desc) for a solidFill element, applying simple lumMod/lumOff/alpha tweaks."""
    c = fill_el[0]
    kind = etree.QName(c).localname
    if kind == "srgbClr":
        hexv = c.get("val").upper()
    elif kind == "schemeClr":
        v = c.get("val")
        v = {"bg1": "lt1", "tx1": "dk1", "bg2": "lt2", "tx2": "dk2"}.get(v, v)
        hexv = theme.get(v, "808080").upper()
    elif kind == "sysClr":
        hexv = c.get("lastClr", "000000").upper()
    else:
        hexv = "808080"
    r, g, b = (int(hexv[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    lum_mod = lum_off = None
    alpha = 1.0
    for ch in c:
        n = etree.QName(ch).localname
        if n == "lumMod":
            lum_mod = int(ch.get("val")) / 100000.0
        elif n == "lumOff":
            lum_off = int(ch.get("val")) / 100000.0
        elif n == "alpha":
            alpha = int(ch.get("val")) / 100000.0
    if lum_mod is not None or lum_off is not None:
        import colorsys
        h, l, s = colorsys.rgb_to_hls(r, g, b)
        l = min(1.0, max(0.0, l * (lum_mod if lum_mod is not None else 1.0) + (lum_off or 0.0)))
        r, g, b = colorsys.hls_to_rgb(h, l, s)
    return "%02X%02X%02X" % (round(r * 255), round(g * 255), round(b * 255)), alpha


def is_light(hexv):
    r, g, b = (int(hexv[i:i + 2], 16) for i in (0, 2, 4))
    return (0.299 * r + 0.587 * g + 0.114 * b) > 235


# --------------------------------------------------------------------------- leaves
class Leaf:
    __slots__ = ("paths", "color", "alpha", "kind", "stroke_only")

    def __init__(self, paths, color, alpha, kind, stroke_only):
        self.paths = paths          # list of subpath-lists; each path = list of commands in EMU
        self.color = color
        self.alpha = alpha
        self.kind = kind
        self.stroke_only = stroke_only


def _num(v):
    return float(v)


def custgeom_paths(sp):
    """Yield each a:path as a list of subpaths. A subpath is [("M",x,y),("L",x,y),("C",...),("Z",)]
    in the path's own coordinate space, plus the (w, h) of that space."""
    cg = sp.find(".//" + A + "custGeom")
    pl = cg.find(A + "pathLst")
    out = []
    for path in pl.findall(A + "path"):
        if path.get("fill") == "none":
            continue
        w = _num(path.get("w", "0"))
        h = _num(path.get("h", "0"))
        cmds = []
        for el in path:
            n = etree.QName(el).localname
            pts = [(float(pt.get("x")), float(pt.get("y"))) for pt in el.findall(A + "pt")]
            if n == "moveTo":
                cmds.append(("M",) + pts[0])
            elif n == "lnTo":
                cmds.append(("L",) + pts[0])
            elif n == "cubicBezTo":
                cmds.append(("C",) + pts[0] + pts[1] + pts[2])
            elif n == "quadBezTo":
                (x0, y0) = _last_point(cmds)
                (qx, qy), (x, y) = pts
                cmds.append(("C", x0 + 2 / 3 * (qx - x0), y0 + 2 / 3 * (qy - y0),
                             x + 2 / 3 * (qx - x), y + 2 / 3 * (qy - y), x, y))
            elif n == "close":
                cmds.append(("Z",))
            elif n == "arcTo":
                return None  # not present in the pack; refuse rather than guess
        out.append((w, h, cmds))
    return out


def _last_point(cmds):
    for c in reversed(cmds):
        if c[0] in "MLC":
            return c[-2], c[-1]
    return (0.0, 0.0)


def prst_paths(prst):
    """Tiny set of preset shapes as (w,h,cmds) in a 1000x1000-ish local space (scaled by shape ext)."""
    k = 0.5522847498
    if prst == "ellipse":
        W = H = 1000.0
        cx = cy = 500.0
        r = 500.0
        cmds = [("M", cx + r, cy),
                ("C", cx + r, cy + k * r, cx + k * r, cy + r, cx, cy + r),
                ("C", cx - k * r, cy + r, cx - r, cy + k * r, cx - r, cy),
                ("C", cx - r, cy - k * r, cx - k * r, cy - r, cx, cy - r),
                ("C", cx + k * r, cy - r, cx + r, cy - k * r, cx + r, cy), ("Z",)]
        return [(W, H, cmds)]
    if prst in ("rect",):
        return [(1000.0, 1000.0, [("M", 0, 0), ("L", 1000, 0), ("L", 1000, 1000), ("L", 0, 1000), ("Z",)])]
    if prst == "triangle":
        return [(1000.0, 1000.0, [("M", 500, 0), ("L", 1000, 1000), ("L", 0, 1000), ("Z",)])]
    return None


def shape_fill(sp, theme):
    """Return (hex, alpha, stroke_only) or None if no usable solid fill."""
    sppr = sp.find(P + "spPr")
    if sppr is None:
        return None
    sf = sppr.find(A + "solidFill")
    if sf is not None:
        c, al = resolve_color(sf, theme)
        return c, al, False
    if sppr.find(A + "gradFill") is not None:
        gs = sppr.find(".//" + A + "gs")
        if gs is not None and len(gs):
            fake = etree.Element("x")
            fake.append(gs[0])
            c, al = resolve_color(fake, theme)
            return c, al, False
    ln = sppr.find(A + "ln")
    if sppr.find(A + "noFill") is not None and ln is not None and ln.find(A + "solidFill") is not None:
        c, al = resolve_color(ln.find(A + "solidFill"), theme)
        return c, al, True
    # style-based fill (fillRef) -> accent colour guess
    st = sp.find(P + "style")
    if st is not None and sppr.find(A + "noFill") is None:
        fr = st.find(A + "fillRef")
        if fr is not None and len(fr):
            fake = etree.Element("x")
            fake.append(fr[0])
            c, al = resolve_color(fake, theme)
            return c, al, False
    return None


class Node:
    """A candidate subtree summary."""
    def __init__(self, key, el):
        self.key = key
        self.el = el
        self.leaves = []
        self.bad = None       # reason string if not icon-like
        self.bbox = None


def collect_leaves(el, m, theme, node):
    """Collect Leaf objects (absolute EMU) for element `el` (p:sp or p:grpSp), composing matrix m."""
    tag = etree.QName(el).localname
    if tag == "sp":
        if el.find(P + "txBody") is not None:
            txt = "".join(el.xpath(".//a:t/text()", namespaces=NS)).strip()
            if txt:
                node.bad = "text"
                return
        xf = el.find(P + "spPr/" + A + "xfrm")
        if xf is None:
            node.bad = "noxfrm"
            return
        local = xfrm_matrix(xf)
        full = mat_mul(m, local)
        ext = xf.find(A + "ext")
        cx, cy = float(ext.get("cx")), float(ext.get("cy"))
        if el.find(".//" + A + "custGeom") is not None:
            kind = "free"
            raw = custgeom_paths(el)
        else:
            pg = el.find(".//" + A + "prstGeom")
            prst = pg.get("prst") if pg is not None else None
            raw = prst_paths(prst)
            kind = "prst:" + str(prst)
        if raw is None:
            node.bad = "unsupported geometry " + kind
            return
        fill = shape_fill(el, theme)
        if fill is None:
            return  # invisible helper shape: ignore it rather than reject the group
        color, alpha, stroke_only = fill
        paths = []
        for (w, h, cmds) in raw:
            sx = cx / w if w else 1.0
            sy = cy / h if h else 1.0
            out = []
            for c in cmds:
                if c[0] == "Z":
                    out.append(c)
                    continue
                vals = []
                for i in range(1, len(c), 2):
                    X, Y = mat_apply(full, c[i] * sx, c[i + 1] * sy)
                    vals += [X, Y]
                out.append((c[0],) + tuple(vals))
            paths.append(out)
        if paths:
            node.leaves.append(Leaf(paths, color, alpha, kind, stroke_only))
    elif tag == "grpSp":
        xf = el.find(P + "grpSpPr/" + A + "xfrm")
        if xf is None:
            node.bad = "noxfrm"
            return
        chOff, chExt = xf.find(A + "chOff"), xf.find(A + "chExt")
        box = (float(chOff.get("x")), float(chOff.get("y")), float(chExt.get("cx")), float(chExt.get("cy")))
        gm = mat_mul(m, xfrm_matrix(xf, box))
        for ch in el:
            n = etree.QName(ch).localname
            if n in ("sp", "grpSp"):
                collect_leaves(ch, gm, theme, node)
                if node.bad:
                    return
            elif n in ("pic", "graphicFrame", "cxnSp"):
                node.bad = n
                return
    else:
        node.bad = tag


def node_bbox(leaves):
    xs, ys = [], []
    for lf in leaves:
        for path in lf.paths:
            for c in path:
                for i in range(1, len(c), 2):
                    xs.append(c[i])
                    ys.append(c[i + 1])
    if not xs:
        return None
    return min(xs), min(ys), max(xs), max(ys)


def evaluate(el, key, theme):
    node = Node(key, el)
    collect_leaves(el, (1, 0, 0, 1, 0, 0), theme, node)
    if node.bad is None:
        node.bbox = node_bbox(node.leaves)
        if node.bbox is None:
            node.bad = "empty"
    return node


def icon_like(node):
    if node.bad:
        return False
    x0, y0, x1, y1 = node.bbox
    w, h = (x1 - x0) / EMU_IN, (y1 - y0) / EMU_IN
    if not (MIN_SIDE_IN <= max(w, h) <= MAX_SIDE_IN):
        return False
    if min(w, h) < 0.04 or max(w, h) / max(min(w, h), 1e-6) > MAX_ASPECT:
        return False
    if any(lf.stroke_only for lf in node.leaves):
        return False
    return True


def walk(tree, theme, slide_no, prefix=""):
    """Yield candidate Nodes: the outermost icon-like subtrees."""
    for i, ch in enumerate(tree):
        n = etree.QName(ch).localname
        if n not in ("sp", "grpSp"):
            continue
        sid = ch.find(".//" + P + "cNvPr")
        key = "s%d:%s%s" % (slide_no, prefix, sid.get("id") if sid is not None else i)
        # skip shapes that are obviously whole-slide / placeholders
        node = evaluate(ch, key, theme)
        if icon_like(node):
            yield node
        elif n == "grpSp":
            yield from walk(ch, theme, slide_no, prefix + (sid.get("id") if sid is not None else str(i)) + ".")


# --------------------------------------------------------------------------- normalisation
def fmt(v):
    s = ("%.1f" % v).rstrip("0").rstrip(".")
    return s if s not in ("-0", "") else "0"


def flatten_sub(sub, n=14):
    """Flatten one subpath (list of command tuples) to a list of (x, y) points."""
    pts = []
    for c in sub:
        if c[0] == "M":
            pts = pts + [(c[1], c[2])] if pts else [(c[1], c[2])]
        elif c[0] == "L":
            pts.append((c[1], c[2]))
        elif c[0] == "C":
            p0 = pts[-1] if pts else (c[1], c[2])
            for k in range(1, n + 1):
                u = k / float(n)
                v = 1 - u
                pts.append((v ** 3 * p0[0] + 3 * v * v * u * c[1] + 3 * v * u * u * c[3] + u ** 3 * c[5],
                            v ** 3 * p0[1] + 3 * v * v * u * c[2] + 3 * v * u * u * c[4] + u ** 3 * c[6]))
    return pts


def split_subpaths(cmds):
    """Split a command list on 'M' into subpaths."""
    subs, cur = [], []
    for c in cmds:
        if c[0] == "M" and cur:
            subs.append(cur)
            cur = []
        cur.append(c)
    if cur:
        subs.append(cur)
    return subs


def leaf_polygon(lf):
    """Even-odd shapely geometry of a leaf (all its a:path subpaths XORed)."""
    from shapely.geometry import Polygon
    geom = None
    for cmds in lf.paths:
        for sub in split_subpaths(cmds):
            pts = flatten_sub(sub)
            if len(pts) < 3:
                continue
            poly = Polygon(pts)
            if not poly.is_valid:
                poly = poly.buffer(0)
            geom = poly if geom is None else geom.symmetric_difference(poly)
    return geom


def cmds_to_d(cmds, x0, y0, scale):
    d = []
    for c in cmds:
        if c[0] == "Z":
            d.append("Z")
            continue
        vals = []
        for i in range(1, len(c), 2):
            vals += [fmt((c[i] - x0) * scale), fmt((c[i + 1] - y0) * scale)]
        d.append(c[0] + " " + " ".join(vals))
    return " ".join(d)


def ring_to_d(coords, x0, y0, scale):
    pts = list(coords)[:-1]
    if len(pts) < 3:
        return ""
    return ("M " + " L ".join("%s %s" % (fmt((x - x0) * scale), fmt((y - y0) * scale)) for x, y in pts)) + " Z"


def finish(leaves):
    """Leaves (z-ordered, absolute coordinates) -> dict(aspect, w, h, paths[str], n_colors, main_color).

    Light (white/background) leaves are subtracted from what was painted before them (painter's
    algorithm), so duotone icons become ONE colour with real transparent holes. If no light leaf
    touches ink, the original Bezier paths are kept untouched.
    """
    try:
        from shapely.geometry import Polygon, MultiPolygon
        from shapely.geometry.polygon import orient
    except ImportError:  # shapely is optional: keep original paths, no hole subtraction
        Polygon = MultiPolygon = orient = None
    if all(is_light(lf.color) for lf in leaves):
        # white icon on a dark slide: nothing to subtract, so every leaf is ink
        for lf in leaves:
            lf.color = "FFFFFE"
        light = lambda c: False  # noqa: E731 - deliberate here
    else:
        light = is_light
    weights = {}
    for lf in leaves:
        if light(lf.color):
            continue
        b = node_bbox([lf])
        weights[lf.color] = weights.get(lf.color, 0) + (b[2] - b[0]) * (b[3] - b[1])
    if not weights:
        return None
    main_color = max(weights, key=weights.get)
    ink = None
    touched = False
    if Polygon is None:
        ink_leaves = [lf for lf in leaves if not light(lf.color)]
        b = node_bbox(ink_leaves)
        if b is None:
            return None
        x0, y0, x1, y1 = b
        w, h = x1 - x0, y1 - y0
        if w <= 0 or h <= 0:
            return None
        scale = CANVAS / max(w, h)
        paths = [" ".join(cmds_to_d(c, x0, y0, scale) for c in lf.paths) for lf in ink_leaves]
        return {
            "aspect": round(w / h, 4),
            "w": round(w * scale, 1),
            "h": round(h * scale, 1),
            "paths": paths,
            "n_colors": len({lf.color for lf in ink_leaves}),
            "main_color": main_color,
            "cut": False,
        }
    for lf in leaves:
        g = leaf_polygon(lf)
        if g is None or g.is_empty:
            continue
        if light(lf.color):
            if ink is not None and ink.intersects(g):
                touched = True
                ink = ink.difference(g)
        else:
            ink = g if ink is None else ink.union(g)
    if ink is None or ink.is_empty:
        return None
    x0, y0, x1, y1 = ink.bounds
    w, h = x1 - x0, y1 - y0
    if w <= 0 or h <= 0:
        return None
    scale = CANVAS / max(w, h)
    paths = []
    if touched:
        ink = ink.simplify(0.15 / scale)
        polys = list(ink.geoms) if isinstance(ink, MultiPolygon) else [ink]
        for pg in polys:
            if not isinstance(pg, Polygon) or pg.area * scale * scale < 4:
                continue
            pg = orient(pg, 1.0)
            d = ring_to_d(pg.exterior.coords, x0, y0, scale)
            for r in pg.interiors:
                d += " " + ring_to_d(r.coords, x0, y0, scale)
            paths.append(d.strip())
    else:
        for lf in leaves:
            if light(lf.color):
                continue
            paths.append(" ".join(cmds_to_d(c, x0, y0, scale) for c in lf.paths))
    if not paths:
        return None
    return {
        "aspect": round(w / h, 4),
        "w": round(w * scale, 1),
        "h": round(h * scale, 1),
        "paths": paths,
        "n_colors": len({lf.color for lf in leaves if not light(lf.color)}),
        "main_color": main_color,
        "cut": touched,
    }


def signature(norm):
    """Quantised fingerprint (aspect + coarse 12x12 occupancy) for near-duplicate detection."""
    img = raster(norm, 24, pad=0.0, ss=1).getchannel("A")
    bits = "".join("1" if v > 127 else "0" for v in img.tobytes())
    return hashlib.md5((str(round(norm["aspect"], 1)) + bits).encode()).hexdigest()


# --------------------------------------------------------------------------- path parsing / raster
def parse_d(d):
    toks = d.split()
    i = 0
    subs = []
    cur = None
    while i < len(toks):
        t = toks[i]
        if t == "M":
            cur = [(float(toks[i + 1]), float(toks[i + 2]))]
            subs.append(cur)
            i += 3
        elif t == "L":
            cur.append((float(toks[i + 1]), float(toks[i + 2])))
            i += 3
        elif t == "C":
            p0 = cur[-1]
            p1 = (float(toks[i + 1]), float(toks[i + 2]))
            p2 = (float(toks[i + 3]), float(toks[i + 4]))
            p3 = (float(toks[i + 5]), float(toks[i + 6]))
            for k in range(1, 13):
                u = k / 12.0
                v = 1 - u
                cur.append((v ** 3 * p0[0] + 3 * v * v * u * p1[0] + 3 * v * u * u * p2[0] + u ** 3 * p3[0],
                            v ** 3 * p0[1] + 3 * v * v * u * p1[1] + 3 * v * u * u * p2[1] + u ** 3 * p3[1]))
            i += 7
        elif t == "Z":
            i += 1
        else:
            raise ValueError("bad path token " + t)
    return subs


def raster(icon, px, fg=(30, 40, 80), pad=0.06, ss=3):
    """Rasterise an icon dict (w/h/paths) into an RGBA image of px x px (centred)."""
    from PIL import Image, ImageChops, ImageDraw
    S = px * ss
    inner = S * (1 - 2 * pad)
    w, h = icon.get("w", 1000.0), icon.get("h", 1000.0)
    k = inner / max(w, h)
    ox, oy = (S - w * k) / 2, (S - h * k) / 2
    total = Image.new("1", (S, S), 0)
    for dstr in icon["paths"]:
        mask = Image.new("1", (S, S), 0)
        for sub in parse_d(dstr):
            if len(sub) < 3:
                continue
            m2 = Image.new("1", (S, S), 0)
            ImageDraw.Draw(m2).polygon([(ox + x * k, oy + y * k) for x, y in sub], fill=1)
            mask = ImageChops.logical_xor(mask, m2)
        total = ImageChops.logical_or(total, mask)
    img = Image.new("RGBA", (S, S), fg + (255,))
    clear = Image.new("RGBA", (S, S), (255, 255, 255, 0))
    clear.paste(img, (0, 0), total)
    return clear.resize((px, px), Image.LANCZOS)


# --------------------------------------------------------------------------- SVG icons
_TOK = re.compile(r"([MmLlHhVvCcSsQqTtAaZz])|(-?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)")


def _arc_to_cubics(x1, y1, rx, ry, phi, fa, fs, x2, y2):
    if rx == 0 or ry == 0:
        return [("L", x2, y2)]
    phi = math.radians(phi)
    cp, sp_ = math.cos(phi), math.sin(phi)
    dx, dy = (x1 - x2) / 2, (y1 - y2) / 2
    x1p, y1p = cp * dx + sp_ * dy, -sp_ * dx + cp * dy
    rx, ry = abs(rx), abs(ry)
    lam = x1p ** 2 / rx ** 2 + y1p ** 2 / ry ** 2
    if lam > 1:
        rx *= math.sqrt(lam)
        ry *= math.sqrt(lam)
    num = rx ** 2 * ry ** 2 - rx ** 2 * y1p ** 2 - ry ** 2 * x1p ** 2
    den = rx ** 2 * y1p ** 2 + ry ** 2 * x1p ** 2
    co = math.sqrt(max(0.0, num / den)) * (-1 if fa == fs else 1)
    cxp, cyp = co * rx * y1p / ry, -co * ry * x1p / rx
    cx = cp * cxp - sp_ * cyp + (x1 + x2) / 2
    cy = sp_ * cxp + cp * cyp + (y1 + y2) / 2

    def ang(ux, uy, vx, vy):
        a = math.atan2(ux * vy - uy * vx, ux * vx + uy * vy)
        return a

    t1 = ang(1, 0, (x1p - cxp) / rx, (y1p - cyp) / ry)
    dt = ang((x1p - cxp) / rx, (y1p - cyp) / ry, (-x1p - cxp) / rx, (-y1p - cyp) / ry)
    if not fs and dt > 0:
        dt -= 2 * math.pi
    elif fs and dt < 0:
        dt += 2 * math.pi
    n = max(1, int(math.ceil(abs(dt) / (math.pi / 2))))
    step = dt / n
    out = []
    for i in range(n):
        a1, a2 = t1 + i * step, t1 + (i + 1) * step
        al = 4.0 / 3.0 * math.tan((a2 - a1) / 4)
        pts = []
        for (a, sgn) in ((a1, 1), (a2, 1)):
            pts.append((math.cos(a), math.sin(a)))
        c1 = (pts[0][0] - al * math.sin(a1), pts[0][1] + al * math.cos(a1))
        c2 = (pts[1][0] + al * math.sin(a2), pts[1][1] - al * math.cos(a2))
        e = pts[1]
        res = []
        for (ux, uy) in (c1, c2, e):
            X = rx * ux
            Y = ry * uy
            res += [cp * X - sp_ * Y + cx, sp_ * X + cp * Y + cy]
        out.append(("C",) + tuple(res))
    return out


def svg_path_cmds(d):
    """Parse an SVG path d-string into absolute M/L/C/Z tuples (arcs and quads become cubics)."""
    toks = [(m.group(1), m.group(2)) for m in _TOK.finditer(d)]
    i = 0
    out = []
    cx = cy = sx = sy = 0.0
    last_c = None  # last cubic control for S
    last_q = None
    cmd = None

    def nums(k):
        nonlocal i
        vals = []
        for _ in range(k):
            vals.append(float(toks[i][1]))
            i += 1
        return vals

    while i < len(toks):
        if toks[i][0]:
            cmd = toks[i][0]
            i += 1
            if cmd in "Zz":
                out.append(("Z",))
                cx, cy = sx, sy
                last_c = last_q = None
                continue
        rel = cmd.islower()
        c = cmd.upper()
        if c == "M":
            x, y = nums(2)
            if rel:
                x, y = cx + x, cy + y
            out.append(("M", x, y))
            cx, cy, sx, sy = x, y, x, y
            cmd = "l" if rel else "L"
            last_c = last_q = None
        elif c == "L":
            x, y = nums(2)
            if rel:
                x, y = cx + x, cy + y
            out.append(("L", x, y))
            cx, cy = x, y
            last_c = last_q = None
        elif c == "H":
            (x,) = nums(1)
            x = cx + x if rel else x
            out.append(("L", x, cy))
            cx = x
            last_c = last_q = None
        elif c == "V":
            (y,) = nums(1)
            y = cy + y if rel else y
            out.append(("L", cx, y))
            cy = y
            last_c = last_q = None
        elif c == "C":
            v = nums(6)
            if rel:
                v = [v[0] + cx, v[1] + cy, v[2] + cx, v[3] + cy, v[4] + cx, v[5] + cy]
            out.append(("C",) + tuple(v))
            last_c = (v[2], v[3])
            cx, cy = v[4], v[5]
            last_q = None
        elif c == "S":
            v = nums(4)
            if rel:
                v = [v[0] + cx, v[1] + cy, v[2] + cx, v[3] + cy]
            c1 = (2 * cx - last_c[0], 2 * cy - last_c[1]) if last_c else (cx, cy)
            out.append(("C", c1[0], c1[1], v[0], v[1], v[2], v[3]))
            last_c = (v[0], v[1])
            cx, cy = v[2], v[3]
            last_q = None
        elif c in "QT":
            if c == "Q":
                v = nums(4)
                if rel:
                    v = [v[0] + cx, v[1] + cy, v[2] + cx, v[3] + cy]
                q = (v[0], v[1])
                e = (v[2], v[3])
            else:
                v = nums(2)
                e = (v[0] + cx, v[1] + cy) if rel else (v[0], v[1])
                q = (2 * cx - last_q[0], 2 * cy - last_q[1]) if last_q else (cx, cy)
            out.append(("C", cx + 2 / 3 * (q[0] - cx), cy + 2 / 3 * (q[1] - cy),
                        e[0] + 2 / 3 * (q[0] - e[0]), e[1] + 2 / 3 * (q[1] - e[1]), e[0], e[1]))
            last_q = q
            cx, cy = e
            last_c = None
        elif c == "A":
            rx, ry, phi, fa, fs, x, y = nums(7)
            if rel:
                x, y = cx + x, cy + y
            out.extend(_arc_to_cubics(cx, cy, rx, ry, phi, int(fa), int(fs), x, y))
            cx, cy = x, y
            last_c = last_q = None
        else:
            raise ValueError("path command " + cmd)
    return out


def svg_leaves(text):
    """Leaves for a path-only SVG (path, circle, rect). Returns None if anything else is drawn."""
    root = etree.fromstring(text.encode("utf-8"))
    leaves = []
    for el in root.iter():
        if not isinstance(el.tag, str):
            continue
        n = etree.QName(el).localname
        if n in ("svg", "g", "defs", "style", "title", "desc"):
            continue
        fill = (el.get("fill") or "#000000").upper()
        if fill == "NONE" or not fill.startswith("#") or len(fill) != 7:
            return None
        if el.get("stroke") not in (None, "none"):
            return None
        if n == "path":
            cmds = svg_path_cmds(el.get("d"))
        elif n == "circle":
            cx, cy, r = float(el.get("cx")), float(el.get("cy")), float(el.get("r"))
            k = 0.5522847498 * r
            cmds = [("M", cx + r, cy), ("C", cx + r, cy + k, cx + k, cy + r, cx, cy + r),
                    ("C", cx - k, cy + r, cx - r, cy + k, cx - r, cy),
                    ("C", cx - r, cy - k, cx - k, cy - r, cx, cy - r),
                    ("C", cx + k, cy - r, cx + r, cy - k, cx + r, cy), ("Z",)]
        elif n == "rect":
            x, y, w, h = (float(el.get(k, "0")) for k in ("x", "y", "width", "height"))
            cmds = [("M", x, y), ("L", x + w, y), ("L", x + w, y + h), ("L", x, y + h), ("Z",)]
        else:
            return None
        leaves.append(Leaf([cmds], fill[1:], 1.0, "svg", False))
    return leaves or None


# --------------------------------------------------------------------------- pipeline
def load_candidates(max_dups=True, min_chars=0):
    """All icon candidates: pack freeforms/groups first, then the pack's path-only SVG icons."""
    z = zipfile.ZipFile(PACK)
    theme = load_theme(z)
    names = sorted((n for n in z.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)),
                   key=lambda n: int(re.findall(r"\d+", n)[0]))
    seen = {}
    cands = []

    def add(norm, key):
        if norm is None or len(norm["paths"]) > 60:
            return
        if sum(len(p) for p in norm["paths"]) < min_chars:
            return
        if max_dups:
            sig = signature(norm)
            if sig in seen:
                seen[sig]["dups"] = seen[sig].get("dups", 0) + 1
                return
            seen[sig] = norm
        norm["key"] = key
        cands.append(norm)

    for n in names:
        no = int(re.findall(r"\d+", n)[0])
        root = etree.fromstring(z.read(n))
        tree = root.find(".//" + P + "spTree")
        for node in walk(tree, theme, no):
            add(finish(node.leaves), node.key)
    svgs = sorted((n for n in z.namelist() if n.endswith(".svg")),
                  key=lambda n: int((re.findall(r"\d+", n) or ["0"])[0]))
    for n in svgs:
        lv = svg_leaves(z.read(n).decode("utf-8"))
        if lv:
            add(finish(lv), "svg:" + Path(n).stem)
    z.close()
    return cands


def cmd_candidates(out_dir):
    from PIL import Image, ImageDraw, ImageFont
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    cands = load_candidates(min_chars=150)
    print(len(cands), "unique candidates")
    with open(out / "candidates.json", "w", encoding="utf-8") as f:
        json.dump(cands, f)
    cell, cols, rows = 110, 14, 10
    font = ImageFont.load_default()
    per = cols * rows
    for s in range(0, len(cands), per):
        sheet = Image.new("RGB", (cols * cell, rows * cell), "white")
        dr = ImageDraw.Draw(sheet)
        for i, c in enumerate(cands[s:s + per]):
            im = raster(c, 80)
            cx, cy = (i % cols) * cell, (i // cols) * cell
            sheet.paste(im, (cx + 15, cy + 4), im)
            dr.text((cx + 3, cy + 90), "%d" % (s + i), fill=(200, 0, 0), font=font)
            dr.text((cx + 30, cy + 90), c["key"].replace("svg:image", "v"), fill=(90, 90, 90), font=font)
        p = out / ("cand%02d.png" % (s // per))
        sheet.save(p)
        print(p)


def cmd_build():
    with open(CURATION, encoding="utf-8") as f:
        cur = json.load(f)
    cands = {c["key"]: c for c in load_candidates(max_dups=False)}
    icons = {}
    for key, meta in cur.items():
        if key.startswith("_"):
            continue
        c = cands.get(key)
        if c is None:
            print("MISSING candidate", key, meta.get("name"))
            continue
        name = meta["name"]
        if name in icons:
            print("DUPLICATE name", name)
            continue
        paths = c["paths"]
        icons[name] = {
            "tags": meta["tags"],
            "group": meta.get("group", "misc"),
            "aspect": c["aspect"],
            "w": c["w"],
            "h": c["h"],
            "paths": paths,
        }
    data = {
        "version": 1,
        "canvas": 1000,
        "note": "Derived from a template deck you supplied; its licence governs how you may use or share it.",
        "icons": dict(sorted(icons.items())),
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=True, separators=(",", ":"))
    print("wrote", OUT_JSON, len(icons), "icons,", OUT_JSON.stat().st_size, "bytes")


GROUP_ORDER = ["people", "business", "finance", "charts", "process", "ideas", "goals", "growth", "awards",
               "communication", "documents", "tech", "time", "places", "status", "alerts", "arrows",
               "media", "tools", "nature", "health"]
GROUP_TITLES = {"people": "People and teams", "business": "Business", "finance": "Money and finance",
                "charts": "Charts and data", "process": "Process and workflow", "ideas": "Ideas and thinking",
                "goals": "Goals and targets", "growth": "Growth", "awards": "Awards and quality",
                "communication": "Communication and marketing", "documents": "Documents and reports",
                "tech": "Technology", "time": "Time", "places": "Places", "status": "Status marks",
                "alerts": "Alerts", "arrows": "Arrows", "media": "Media", "tools": "Tools and search",
                "nature": "Nature", "health": "Health"}


def _font(size):
    from PIL import ImageFont
    for f in ("/System/Library/Fonts/Helvetica.ttc", "C:/Windows/Fonts/arial.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def cmd_catalog():
    """Write ICON_CATALOG.md and icon_catalog*.png (beside icon_library.json) from the library + curation."""
    from PIL import Image, ImageDraw
    with open(OUT_JSON, encoding="utf-8") as f:
        lib = json.load(f)["icons"]
    with open(CURATION, encoding="utf-8") as f:
        raw_cur = json.load(f)
    cur = {v["name"]: v for k, v in raw_cur.items() if not k.startswith("_") and isinstance(v, dict) and "name" in v}
    groups = {}
    for n, ic in lib.items():
        groups.setdefault(ic["group"], []).append(n)
    order = [g for g in GROUP_ORDER if g in groups] + [g for g in groups if g not in GROUP_ORDER]
    assets = OUT_JSON.parent
    for old in assets.glob("icon_catalog*.png"):
        old.unlink()
    # ---- contact sheets
    cols, cw, ch, head = 8, 190, 150, 30
    page_h = 1500
    f_name, f_head = _font(15), _font(20)
    pages, img, dr, y = [], None, None, 0

    def new_page():
        im = Image.new("RGB", (cols * cw, page_h), "white")
        return im, ImageDraw.Draw(im)

    img, dr = new_page()
    for g in order:
        rows = (len(groups[g]) + cols - 1) // cols
        if y + head + ch > page_h - 10 or (y > 0 and y + head + rows * ch > page_h and rows * ch < page_h / 2):
            pages.append((img, y))
            img, dr = new_page()
            y = 0
        dr.text((10, y + 4), GROUP_TITLES.get(g, g), fill=(25, 40, 144), font=f_head)
        y += head
        for i, n in enumerate(sorted(groups[g])):
            c = i % cols
            if i and c == 0:
                y += ch
            if y + ch > page_h:
                pages.append((img, y))
                img, dr = new_page()
                y = 0
            ic = raster(lib[n], 100, fg=(25, 40, 144), pad=0.04)
            x = c * cw
            img.paste(ic, (x + (cw - 100) // 2, y + 4), ic)
            tw = dr.textlength(n, font=f_name)
            dr.text((x + (cw - tw) / 2, y + 112), n, fill=(60, 60, 60), font=f_name)
        y += ch
    pages.append((img, y))
    files = []
    for k, (im, h) in enumerate(pages):
        name = "icon_catalog.png" if k == 0 else "icon_catalog_%d.png" % (k + 1)
        im.crop((0, 0, im.width, min(page_h, h + 10))).save(assets / name)
        files.append(name)
    # ---- markdown
    png = sorted(p.stem for p in (assets / "icons").glob("*.png"))
    md = ["# Icon catalog", "",
          "%d native-vector icons (single colour, recolourable, resizable, editable in PowerPoint) plus %d PNG-mask icons."
          % (len(lib), len(png)), "",
          "Pick by meaning: scan the tables below or the contact sheets (%s), then use the **name** in `add_icon`."
          % ", ".join("`%s`" % f for f in files), "",
          "## Usage", "",
          "```python",
          "from dsl.icons import list_icons, add_icon, add_icon_badge",
          "list_icons('money')                        # search by name, tag or group (every word must match)",
          "add_icon(slide, 'rocket', x_in, y_in, size_in, RGBColor(0x19, 0x28, 0x90), tag='icon')",
          "add_icon_badge(slide, 'shield-dollar', cx_in, cy_in, diameter_in, badge_rgb, tag='icon_badge')",
          "```", "",
          "- `size_in` is the side of a square the icon is centred in; aspect ratio is kept. Positions are inches.",
          "- `tag='icon'` names the shape `icon::<index>` (the checker convention); the badge circle gets `<tag>::<index>` "
          "and its glyph `<tag>_glyph::<index>`.",
          "- Icons are one flat colour. Originally two-tone art (dark plus white details) was flattened so the white "
          "parts are real transparent holes: any colour works on any background. Icons that were genuinely "
          "multi-colour in the pack were left out.",
          "- Thin-line icons get weak below about 0.5 in or in white on a mid colour; prefer solid ones for badges.",
          "- Each icon is a custGeom freeform with several sub-paths; ungrouped, one shape per icon. Users can change "
          "Shape Fill in PowerPoint.", "",
          "## Licensing", "",
          "The icons come from a template deck you supplied; its licence governs how you may use or share them. "
          "Rebuild with `build_icon_library.py build` (reads icon_curation.json), then `catalog`.", ""]
    for g in order:
        md += ["## %s" % GROUP_TITLES.get(g, g), "", "| Name | Tags | Shows |", "|---|---|---|"]
        for n in sorted(groups[g]):
            md.append("| `%s` | %s | %s |" % (n, ", ".join(lib[n]["tags"]), cur.get(n, {}).get("desc", "")))
        md.append("")
    md += ["## PNG-mask icons (older, raster, work through the same API)", "",
           ", ".join("`%s`" % n for n in png) + ".", "",
           "These are alpha-mask PNGs recoloured at placement time: sharp enough for small icons but not vector. "
           "Where a name exists in both sets the vector icon wins.", ""]
    (assets / "ICON_CATALOG.md").write_text("\n".join(md), encoding="utf-8")
    print("wrote ICON_CATALOG.md and", ", ".join(files))


def cmd_svg():
    z = zipfile.ZipFile(PACK)
    svgs = [n for n in z.namelist() if n.endswith(".svg")]
    pathonly = 0
    for n in svgs:
        t = z.read(n).decode("utf-8", "replace")
        if re.search(r"<(path|g)\b", t) and not re.search(r"<(text|image|linearGradient|radialGradient|filter)\b", t):
            pathonly += 1
    print(len(svgs), "SVGs;", pathonly, "path-only (no text/image/gradient)")


def _need(path, what):
    if not path.is_file():
        sys.exit(f"Nothing to do: {what} not found at {path}. slidecraft ships none; see BRING-YOUR-OWN.md.")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    cmd = sys.argv[1]
    if cmd in ("candidates", "build", "svg"):
        _need(PACK, "your template deck")
    if cmd in ("build", "catalog"):
        _need(CURATION, "your icon_curation.json")
    if cmd == "catalog":
        _need(OUT_JSON, "icon_library.json (run `build` first)")
    if cmd == "candidates":
        cmd_candidates(sys.argv[2] if len(sys.argv) > 2 else str(USER_DIR / "icon_candidates"))
    elif cmd == "build":
        cmd_build()
    elif cmd == "catalog":
        cmd_catalog()
    elif cmd == "svg":
        cmd_svg()
    else:
        sys.exit(__doc__)
