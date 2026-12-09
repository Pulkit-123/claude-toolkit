"""Native-vector icons for slidecraft: recolourable, resizable, PowerPoint-editable.

NO ICONS ARE SHIPPED. You supply your own (see BRING-YOUR-OWN.md): a vector library built by
scripts/build_icon_library.py (<user folder>/icon_library.json) and/or PNG alpha masks
(<user folder>/icons/<name>.png). Without them list_icons() returns [] and add_icon() draws a
plain dot and prints a message.

How it works
------------
Each icon is stored as SVG-like path strings on a 1000-unit canvas (see scripts/build_icon_library.py).
`add_icon` writes a real PowerPoint freeform (a:custGeom) with a solid fill and no line, so the icon
stays sharp at any size, can be recoloured by the user (Shape Fill) and needs no image export.
Duotone source art (a dark icon with white details) was flattened to ONE colour with real
transparent holes, so any colour works on any background.

    from dsl.icons import list_icons, add_icon, add_icon_badge
    list_icons("money")                         # names whose name or tags match every word
    add_icon(slide, "rocket", 1.0, 1.0, 0.8, RGBColor(0x1F, 0x3A, 0x6E), tag="icon")
    add_icon_badge(slide, "shield-dollar", 3.0, 2.0, 1.0, RGBColor(0x1F, 0x3A, 0x6E), tag="icon_badge")

Names that exist only as PNG alpha masks still work: they
are recoloured and placed as pictures (not vector), exactly like infographic_kit.icon(). When a name
exists in both, the vector icon wins.

Positions and sizes are INCHES on the 13.333 x 7.5 in slide, like infographic_kit. (x, y) is the
top-left of the `size_in` square the icon is centred in (aspect ratio is preserved).
Shape naming: tag="foo" names the icon `foo::<index>` (the geometry_check convention, index =
position in slide.shapes). add_icon_badge names the circle `foo::<index>` and the glyph
`foo_glyph::<index>`.
"""
from __future__ import annotations

import io
import json

from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml import parse_xml
from pptx.oxml.ns import qn
from pptx.util import Inches

from .userdata import ICON_LIBRARY_PATH, ICON_PNG_DIR, missing_icon, warn_once

_LIB_PATH = ICON_LIBRARY_PATH
_PNG_DIR = ICON_PNG_DIR
_A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
_SCALE = 10  # DrawingML path coordinates must be integers: store 1000-unit canvas x 10

_lib_cache: dict | None = None      # read-only after first load
_xml_cache: dict[str, str] = {}     # name -> custGeom XML (pure function of the library)


# ---------------------------------------------------------------- library access
def _library() -> dict:
    global _lib_cache
    if _lib_cache is None:
        if _LIB_PATH.is_file():
            with open(_LIB_PATH, encoding="utf-8") as f:
                _lib_cache = json.load(f)["icons"]
        else:
            _lib_cache = {}
            if not _png_names():
                warn_once(f"no icons installed (looked for {_LIB_PATH} and {_PNG_DIR}); see BRING-YOUR-OWN.md")
    return _lib_cache


def _png_names() -> list[str]:
    return sorted(p.stem for p in _PNG_DIR.glob("*.png")) if _PNG_DIR.is_dir() else []


def list_icons(query: str | None = None) -> list[str]:
    """Icon names (sorted). With `query`, keep icons whose name, tags or group contain EVERY word.

    Vector icons come first in the library; PNG-mask icons are included too (matched by name only).
    """
    lib = _library()
    names = sorted(lib) + [n for n in _png_names() if n not in lib]
    if not query:
        return names
    words = query.lower().replace(",", " ").split()
    out = []
    for n in names:
        info = lib.get(n)
        hay = n.replace("-", " ") + " " + (" ".join(info["tags"]) + " " + info.get("group", "") if info else "")
        hay = hay.lower()
        if all(w in hay for w in words):
            out.append(n)
    return out


def icon_info(name: str) -> dict:
    """{'name', 'group', 'tags', 'aspect', 'kind'} for an icon; kind is 'vector' or 'png'."""
    lib = _library()
    if name in lib:
        i = lib[name]
        return {"name": name, "group": i.get("group", ""), "tags": list(i["tags"]), "aspect": i["aspect"],
                "kind": "vector"}
    if name in _png_names():
        return {"name": name, "group": "png-mask", "tags": [], "aspect": 1.0, "kind": "png"}
    raise KeyError(f"unknown icon {name!r}; try list_icons({name!r}); see BRING-YOUR-OWN.md")


# ---------------------------------------------------------------- helpers
def _rgb(color) -> RGBColor:
    if isinstance(color, RGBColor):
        return color
    if isinstance(color, str):
        return RGBColor.from_string(color.lstrip("#").upper())
    r, g, b = color
    return RGBColor(int(r), int(g), int(b))


def _name_shape(slide, sh, tag, suffix=""):
    if tag:
        sh.name = f"{tag}{suffix}::{len(slide.shapes) - 1}"
    return sh


def _cust_geom_xml(name: str) -> str:
    if name in _xml_cache:
        return _xml_cache[name]
    ic = _library()[name]
    W, H = round(ic["w"] * _SCALE), round(ic["h"] * _SCALE)
    parts = []
    for d in ic["paths"]:
        toks = d.split()
        i = 0
        cmds = []
        while i < len(toks):
            t = toks[i]
            if t == "M" or t == "L":
                x, y = round(float(toks[i + 1]) * _SCALE), round(float(toks[i + 2]) * _SCALE)
                tag = "moveTo" if t == "M" else "lnTo"
                cmds.append(f'<a:{tag}><a:pt x="{x}" y="{y}"/></a:{tag}>')
                i += 3
            elif t == "C":
                v = [round(float(toks[i + k]) * _SCALE) for k in range(1, 7)]
                pts = "".join(f'<a:pt x="{v[j]}" y="{v[j + 1]}"/>' for j in (0, 2, 4))
                cmds.append(f"<a:cubicBezTo>{pts}</a:cubicBezTo>")
                i += 7
            elif t == "Z":
                cmds.append("<a:close/>")
                i += 1
            else:
                raise ValueError(f"bad path token {t!r} in icon {name!r}")
        parts.append(f'<a:path w="{W}" h="{H}" stroke="0">{"".join(cmds)}</a:path>')
    xml = (f'<a:custGeom xmlns:a="{_A_NS}"><a:avLst/><a:gdLst/><a:ahLst/><a:cxnLst/>'
           f'<a:rect l="0" t="0" r="r" b="b"/><a:pathLst>{"".join(parts)}</a:pathLst></a:custGeom>')
    _xml_cache[name] = xml
    return xml


def _plain_shape(slide, kind, x, y, w, h, color):
    sh = slide.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    st = sh._element.find(qn("p:style"))
    if st is not None:
        sh._element.remove(st)   # no theme outline / shadow
    sh.fill.solid()
    sh.fill.fore_color.rgb = color
    sh.line.fill.background()
    return sh


def _add_png_icon(slide, name, x_in, y_in, size_in, color):
    from PIL import Image
    with Image.open(_PNG_DIR / f"{name}.png") as src:
        mask = src.convert("RGBA").getchannel("A")
    im = Image.new("RGBA", mask.size, (color[0], color[1], color[2], 0))
    im.putalpha(mask)
    buf = io.BytesIO()
    im.save(buf, "PNG")
    buf.seek(0)
    return slide.shapes.add_picture(buf, Inches(x_in), Inches(y_in), Inches(size_in), Inches(size_in))


# ---------------------------------------------------------------- public API
def add_icon(slide, name, x_in, y_in, size_in, color_rgb, tag=None):
    """Place icon `name` as a native freeform, solid `color_rgb`, no outline.

    The icon is scaled to fit inside a size_in x size_in square whose top-left is (x_in, y_in),
    preserving aspect ratio, and centred in that square. Returns the python-pptx shape.
    color_rgb: RGBColor, (r, g, b) or 'RRGGBB'. Falls back to your PNG masks;
    a name that is not installed draws a plain dot and prints a message.
    """
    color = _rgb(color_rgb)
    lib = _library()
    if name not in lib:
        if name in _png_names():
            sh = _add_png_icon(slide, name, x_in, y_in, size_in, color)
            return _name_shape(slide, sh, tag)
        missing_icon(name)
        d = size_in * 0.45
        sh = _plain_shape(slide, MSO_SHAPE.OVAL, x_in + (size_in - d) / 2, y_in + (size_in - d) / 2, d, d, color)
        return _name_shape(slide, sh, tag)
    ic = lib[name]
    k = size_in / max(ic["w"], ic["h"])
    w, h = ic["w"] * k, ic["h"] * k
    sh = _plain_shape(slide, MSO_SHAPE.RECTANGLE, x_in + (size_in - w) / 2, y_in + (size_in - h) / 2, w, h, color)
    sppr = sh._element.spPr
    prst = sppr.find(qn("a:prstGeom"))
    sppr.replace(prst, parse_xml(_cust_geom_xml(name)))
    return _name_shape(slide, sh, tag)


def add_icon_badge(slide, name, cx_in, cy_in, diameter_in, badge_color, icon_color=RGBColor(255, 255, 255), tag=None):
    """A filled circle (centre cx_in, cy_in) with the icon at 0.5x the diameter centred inside it.

    Returns the circle shape; the icon shape follows it in slide.shapes (z-order above the circle).
    """
    d = diameter_in
    circle = _plain_shape(slide, MSO_SHAPE.OVAL, cx_in - d / 2, cy_in - d / 2, d, d, _rgb(badge_color))
    _name_shape(slide, circle, tag)
    s = d * 0.5
    glyph = add_icon(slide, name, cx_in - s / 2, cy_in - s / 2, s, icon_color)
    _name_shape(slide, glyph, f"{tag}_glyph" if tag else None)
    return circle
