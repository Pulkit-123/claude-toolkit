"""Make a slidecraft theme from something the user already has: a .pptx or .potx file, a short list
of brand hex colours, or a logo image. Pure functions, no deck building; the command-line front end
is scripts/theme_from_pptx.py, and template mode (dsl/core.py) calls theme_from_pptx() directly.

What a theme needs (themes/themes.yaml): text_primary, heading_navy, accent, accent_secondary,
neutral_1..4, semantic_negative, semantic_positive, background, an optional categorical list, and
a font pair with fallbacks. Everything except the brand colours themselves is derived here, with
two contrast rules that the primitives rely on:

  * `accent` is used both as text on the background (the {{highlight}} markup, category badges)
    and as a solid fill carrying `background`-coloured text (the "highlight" card), so it is
    darkened until it reaches 4.5:1 against the background (WCAG AA for normal text).
  * `heading_navy` is the title colour and the full-bleed cover colour, so it is darkened to at
    least 9:1 against the background. The cover subtitle is drawn in `accent` on `heading_navy`;
    that pair is reported (not forced) because forcing it would fight the first rule.

Every adjustment is recorded in `adjustments` so the user can see which brand colours were nudged.
"""

from __future__ import annotations

import colorsys
import json
import re
import zipfile
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from xml.etree import ElementTree as ET

HEX_RE = re.compile(r"^#?([0-9a-fA-F]{6})$")
NS = {"a": "http://schemas.openxmlformats.org/drawingml/2006/main",
      "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}

SERIF_HINTS = ("georgia", "times", "cambria", "garamond", "palatino", "book antiqua", "constantia",
               "baskerville", "didot", "playfair", "merriweather", "lora", "serif", "caslon", "reckless")


# ---------------------------------------------------------------- colour maths

def norm_hex(value: str) -> str:
    value = value.strip()
    if re.fullmatch(r"#?[0-9a-fA-F]{3}", value):  # "#fa0" -> "#ffaa00"
        value = "".join(c * 2 for c in value.lstrip("#"))
    m = HEX_RE.match(value)
    if not m:
        raise ValueError(f"not a 6-digit hex colour: {value!r}")
    return "#" + m.group(1).upper()


def to_rgb(h: str) -> tuple[int, int, int]:
    h = norm_hex(h)[1:]
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def to_hex(rgb) -> str:
    return "#%02X%02X%02X" % tuple(max(0, min(255, int(round(c)))) for c in rgb)


def luminance(h: str) -> float:
    def lin(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(c) for c in to_rgb(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def mix(a: str, b: str, t: float) -> str:
    """t=0 -> a, t=1 -> b."""
    ra, rb = to_rgb(a), to_rgb(b)
    return to_hex(tuple(x + (y - x) * t for x, y in zip(ra, rb)))


def hls(h: str) -> tuple[float, float, float]:
    r, g, b = (c / 255 for c in to_rgb(h))
    return colorsys.rgb_to_hls(r, g, b)


def from_hls(hh: float, ll: float, ss: float) -> str:
    r, g, b = colorsys.hls_to_rgb(hh % 1.0, max(0, min(1, ll)), max(0, min(1, ss)))
    return to_hex((r * 255, g * 255, b * 255))


def saturation(h: str) -> float:
    r, g, b = (c / 255 for c in to_rgb(h))
    mx, mn = max(r, g, b), min(r, g, b)
    return 0.0 if mx == 0 else (mx - mn) / mx


def hue_distance(a: str, b: str) -> float:
    d = abs(hls(a)[0] - hls(b)[0])
    return min(d, 1 - d) * 360


def rgb_distance(a: str, b: str) -> float:
    return sum((x - y) ** 2 for x, y in zip(to_rgb(a), to_rgb(b))) ** 0.5


def ensure_contrast(fg: str, bg: str, minimum: float, adjustments: list | None = None, label: str = "") -> str:
    """Move `fg` toward black (on a light bg) or white (on a dark bg) in small steps, keeping its
    hue, until it reaches `minimum`:1 against `bg`. Returns fg unchanged when already fine."""
    if contrast(fg, bg) >= minimum:
        return fg
    target = "#000000" if luminance(bg) > 0.4 else "#FFFFFF"
    out = fg
    for step in range(1, 101):
        out = mix(fg, target, step / 100)
        if contrast(out, bg) >= minimum:
            break
    if adjustments is not None:
        adjustments.append(f"{label or fg} {fg} -> {out} (contrast with {bg} {contrast(fg, bg):.2f}:1 -> {contrast(out, bg):.2f}:1, needed {minimum}:1)")
    return out


# ---------------------------------------------------------------- derivation

@dataclass
class DerivedTheme:
    theme_id: str
    spec: dict
    adjustments: list = field(default_factory=list)
    notes: list = field(default_factory=list)


def _tinted_neutrals(primary: str, background: str, adjustments: list) -> dict:
    hue = hls(primary)[0]
    sat = 0.10 if saturation(primary) > 0.15 else 0.0
    n1 = from_hls(hue, 0.36, sat)
    n2 = from_hls(hue, 0.68, sat)
    n3 = from_hls(hue, 0.92, sat)
    n4 = from_hls(hue, 0.965, sat)
    # neutral_1 is label/caption text drawn on neutral_3 card fills and on the background
    n1 = ensure_contrast(n1, n3, 4.5, adjustments, "neutral_1")
    return {"neutral_1": n1, "neutral_2": n2, "neutral_3": n3, "neutral_4": n4}


def _categorical(seed: list[str], accent: str, background: str, adjustments: list) -> list[str]:
    """Six mutually distinguishable colours: the user's own first, then hue-spaced fillers."""
    out: list[str] = []

    def far_enough(c):
        return all(rgb_distance(c, o) > 70 or hue_distance(c, o) > 28 for o in out) and \
               all(rgb_distance(c, o) > 45 for o in out)

    for c in seed:
        c = ensure_contrast(c, background, 3.5, adjustments, "categorical")
        if far_enough(c):
            out.append(c)
        if len(out) == 6:
            return out
    base_h = hls(accent)[0]
    for k in range(1, 40):
        c = from_hls(base_h + k * 0.17, 0.42, 0.55)
        c = ensure_contrast(c, background, 3.5)
        if far_enough(c):
            out.append(c)
        if len(out) == 6:
            break
    return out


def derive_theme(theme_id: str, *, primary: str, accent: str | None = None, secondary: str | None = None,
                 extras: list[str] | None = None, background: str = "#FFFFFF",
                 display_font: str | None = None, body_font: str | None = None,
                 display_name: str | None = None, source: str = "generated",
                 provenance: str = "", dark: str | None = None) -> DerivedTheme:
    """Full theme spec from a few brand colours. `primary` becomes the title/cover colour (darkened
    to stay readable), `accent` the emphasis colour (defaults to `primary` lightened a little),
    `secondary` the supporting colour (defaults to a hue-shifted accent), `extras` feed the
    categorical palette. `dark` optionally sets the body-text colour (e.g. a template's dk1)."""
    adj: list[str] = []
    notes: list[str] = []
    background = norm_hex(background)
    primary = norm_hex(primary)
    accent_in = norm_hex(accent) if accent else None
    if accent_in is None:
        h, l, s = hls(primary)
        accent_in = from_hls(h, min(0.5, max(l, 0.3)), max(s, 0.45))
        notes.append("only one colour given: accent derived from it")
    accent_final = ensure_contrast(accent_in, background, 4.5, adj, "accent")

    heading = ensure_contrast(primary, background, 9.0, adj, "heading_navy")
    # A very dark accent (over 6:1) would vanish on the dark cover. Lighten it toward the 4.5:1 floor (it
    # stays AA on the background) while that still helps the cover subtitle.
    if contrast(accent_final, heading) < 3.0 and contrast(accent_final, background) > 6.0:
        lighter = accent_final
        for step in range(1, 101):
            cand = mix(accent_final, background, step / 100)
            if contrast(cand, background) < 4.55:
                break
            lighter = cand
            if contrast(lighter, heading) >= 3.0:
                break
        if lighter != accent_final:
            adj.append(f"accent {accent_final} -> {lighter} (lightened to the 4.5:1 floor so it stays visible on the dark cover)")
            accent_final = lighter
    # Heading doubles as the cover fill: make it dark enough that accent is at least legible on it
    if contrast(accent_final, heading) < 3.0 and luminance(heading) > 0.02:
        darker = heading
        for step in range(1, 101):
            darker = mix(heading, "#000000", step / 100)
            if contrast(accent_final, darker) >= 3.0 or luminance(darker) < 0.008:
                break
        if darker != heading:
            adj.append(f"heading_navy {heading} -> {darker} (so the cover subtitle in accent reaches {contrast(accent_final, darker):.1f}:1)")
            heading = darker
    cover_ratio = contrast(accent_final, heading)
    if cover_ratio < 3.0:
        notes.append(f"cover subtitle (accent on heading_navy) is only {cover_ratio:.1f}:1; pick a lighter accent or accept a dim subtitle")

    text_base = norm_hex(dark) if dark else mix(heading, "#000000", 0.35)
    text_primary = ensure_contrast(text_base, background, 12.0, adj, "text_primary")

    if secondary:
        sec = norm_hex(secondary)
    else:
        h, l, s = hls(accent_final)
        sec = from_hls(h + 0.12, 0.55, max(0.4, min(s, 0.7)))
        notes.append("accent_secondary derived (hue shift of accent)")
    sec = ensure_contrast(sec, background, 3.0, adj, "accent_secondary")

    neutrals = _tinted_neutrals(primary, background, adj)
    neg = ensure_contrast("#B3261E", neutrals["neutral_3"], 4.5, adj, "semantic_negative")
    pos = ensure_contrast("#1E7A4C", neutrals["neutral_3"], 4.5, adj, "semantic_positive")
    categorical = _categorical([accent_final, heading if luminance(heading) > 0.02 else primary, sec] + [norm_hex(e) for e in (extras or [])],
                               accent_final, background, adj)

    serif = lambda f: f is not None and any(k in f.lower() for k in SERIF_HINTS)
    disp = display_font or "Arial"
    body = body_font or "Arial"
    spec = {
        "display_name": display_name or theme_id,
        "source": source,
        "provenance": provenance,
        "colors": {
            "text_primary": text_primary, "heading_navy": heading, "accent": accent_final,
            "accent_secondary": sec, **neutrals, "semantic_negative": neg, "semantic_positive": pos,
            "background": background, "categorical": categorical,
        },
        "fonts": {
            "display": disp, "body": body,
            "fallback_display": "Georgia" if serif(disp) else "Arial",
            "fallback_body": "Georgia" if serif(body) else "Arial",
        },
        "logo": None,
        "notes": "",
    }
    return DerivedTheme(theme_id, spec, adj, notes)


def theme_from_colors(theme_id: str, hex_colors: list[str], **kw) -> DerivedTheme:
    """Order matters: first = primary (titles, cover), second = accent, third = secondary, the
    rest only widen the categorical palette."""
    cols = [norm_hex(c) for c in hex_colors if c.strip()]
    if not cols:
        raise ValueError("give at least one hex colour")
    return derive_theme(theme_id, primary=cols[0], accent=cols[1] if len(cols) > 1 else None,
                        secondary=cols[2] if len(cols) > 2 else None, extras=cols[3:],
                        provenance=kw.pop("provenance", f"Derived from brand colours {', '.join(cols)}."), **kw)


# ---------------------------------------------------------------- from an image

def colors_from_image(path: str | Path, n: int = 5) -> list[str]:
    """The 3 to 5 most distinct non-white, non-grey colours of a logo (Pillow), most dominant first."""
    from PIL import Image
    with Image.open(path) as im:
        im = im.convert("RGBA")
        im.thumbnail((200, 200))
        flat = Image.new("RGB", im.size, (255, 255, 255))
        alpha_mask = im.split()[3]
        flat.paste(im.convert("RGB"), mask=alpha_mask)
        pix = list(flat.getdata())
        opaque = list(alpha_mask.getdata())
    # Bucket to 16 levels per channel and count, ignoring transparent pixels
    buckets: dict[tuple, list] = defaultdict(lambda: [0, 0, 0, 0])
    for (r, g, b), a in zip(pix, opaque):
        if a < 128:
            continue
        key = (r >> 4, g >> 4, b >> 4)
        e = buckets[key]
        e[0] += 1; e[1] += r; e[2] += g; e[3] += b
    cands = []
    for cnt, sr, sg, sb in buckets.values():
        c = to_hex((sr / cnt, sg / cnt, sb / cnt))
        h, l, s = hls(c)
        if l > 0.93 or (saturation(c) < 0.22 and True) or l < 0.06 and saturation(c) < 0.4:
            continue  # near-white, grey, or near-black
        cands.append((cnt, c))
    cands.sort(reverse=True)
    chosen: list[str] = []
    for cnt, c in cands:
        if all(rgb_distance(c, o) > 70 for o in chosen):
            chosen.append(c)
        if len(chosen) == n:
            break
    if len(chosen) < 1:
        raise ValueError("no non-white, non-grey colours found in the image (is it a black and white logo?)")
    return chosen


# ---------------------------------------------------------------- from a pptx / potx

def _theme_part_name(z: zipfile.ZipFile) -> str:
    try:
        rels = ET.fromstring(z.read("ppt/slideMasters/_rels/slideMaster1.xml.rels"))
        for rel in rels:
            if rel.get("Type", "").endswith("/theme"):
                return "ppt/theme/" + rel.get("Target").split("/")[-1]
    except KeyError:
        pass
    names = sorted(n for n in z.namelist() if re.match(r"ppt/theme/theme\d+\.xml$", n))
    if not names:
        raise ValueError("no ppt/theme/theme*.xml in this file; is it a real .pptx/.potx?")
    return names[0]


def _clr(el) -> str | None:
    """Hex of a colour element child (srgbClr / sysClr lastClr), ignoring scheme refs."""
    if el is None:
        return None
    for child in el:
        tag = child.tag.split("}")[1]
        if tag == "srgbClr":
            return "#" + child.get("val").upper()
        if tag == "sysClr":
            return "#" + (child.get("lastClr") or "000000").upper()
    return None


def read_pptx_theme(path: str | Path) -> dict:
    """{'colors': {dk1, lt1, dk2, lt2, accent1..6, hlink, folHlink}, 'major': font, 'minor': font,
    'name': theme name, 'sample': [(hex, area_share), ...] dominant chromatic fills on slide 1}"""
    path = Path(path)
    if path.suffix.lower() not in (".pptx", ".potx", ".ppsx", ".pptm", ".potm"):
        raise ValueError(f"expected a .pptx or .potx file, got {path.suffix or 'no extension'}")
    try:
        z = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, FileNotFoundError) as exc:
        raise ValueError(f"cannot open {path}: {exc}") from exc
    with z:
        part = _theme_part_name(z)
        root = ET.fromstring(z.read(part))
        scheme = root.find(".//a:clrScheme", NS)
        if scheme is None:
            raise ValueError(f"{part} has no colour scheme")
        colors = {}
        for el in scheme:
            colors[el.tag.split("}")[1]] = _clr(el)
        fonts = root.find(".//a:fontScheme", NS)
        major = minor = None
        if fonts is not None:
            mj = fonts.find("a:majorFont/a:latin", NS)
            mn = fonts.find("a:minorFont/a:latin", NS)
            major = mj.get("typeface") if mj is not None else None
            minor = mn.get("typeface") if mn is not None else None
        sample = _sample_slide1(z, colors)
        return {"colors": colors, "major": major, "minor": minor,
                "name": root.get("name") or path.stem, "sample": sample, "part": part}


def _sample_slide1(z: zipfile.ZipFile, scheme: dict) -> list:
    """Dominant chromatic solid fills among slide 1's own shapes (area-weighted). Template files
    often have no slides; then this is simply empty."""
    slides = sorted((n for n in z.namelist() if re.match(r"ppt/slides/slide\d+\.xml$", n)),
                    key=lambda n: int(re.findall(r"\d+", n)[-1]))
    if not slides:
        return []
    root = ET.fromstring(z.read(slides[0]))
    area: dict[str, float] = defaultdict(float)
    for sp in root.iter("{%s}sp" % NS["p"]):
        fill = sp.find("p:spPr/a:solidFill", NS)
        xfrm = sp.find("p:spPr/a:xfrm", NS)
        if fill is None or xfrm is None:
            continue
        ext = xfrm.find("a:ext", NS)
        if ext is None:
            continue
        a = int(ext.get("cx", 0)) * int(ext.get("cy", 0))
        c = _clr(fill)
        if c is None:
            sch = fill.find("a:schemeClr", NS)
            if sch is not None:
                key = {"tx1": "dk1", "bg1": "lt1", "tx2": "dk2", "bg2": "lt2"}.get(sch.get("val"), sch.get("val"))
                c = scheme.get(key)
        if c is None:
            continue
        h, l, s = hls(c)
        if saturation(c) < 0.25 or l > 0.93 or l < 0.08:
            continue
        area[c] += a
    total = sum(area.values())
    return [(c, v / total) for c, v in sorted(area.items(), key=lambda kv: -kv[1])][:4] if total else []


def theme_from_pptx(path: str | Path, theme_id: str, display_name: str | None = None) -> DerivedTheme:
    info = read_pptx_theme(path)
    cs = info["colors"]
    accents = [cs[k] for k in ("accent1", "accent2", "accent3", "accent4", "accent5", "accent6") if cs.get(k)]
    dk1, lt1, dk2, lt2 = cs.get("dk1") or "#000000", cs.get("lt1") or "#FFFFFF", cs.get("dk2"), cs.get("lt2")
    background = lt1 if luminance(lt1) > 0.8 else "#FFFFFF"
    chromatic = [c for c in accents if saturation(c) >= 0.2] or accents
    notes = []
    if not chromatic:
        raise ValueError("template theme defines no usable accent1..accent6 colours (srgbClr/sysClr)")
    accent = chromatic[0]
    # A brand colour that dominates slide 1 but is not one of the theme's accents wins: designers
    # often hard-code the real brand colour on the cover shapes and leave the Office palette alone.
    for c, share in info["sample"]:
        if share >= 0.3 and all(rgb_distance(c, a) > 40 for a in accents):
            notes.append(f"slide 1 is dominated by {c} ({share:.0%} of coloured area), not in the theme palette; used as accent")
            chromatic = [c] + chromatic
            accent = c
            break
    primary = dk2 if dk2 and luminance(dk2) < 0.25 and saturation(dk2) > 0.1 else (
        dk1 if saturation(dk1) > 0.1 else (dk2 or dk1))
    secondary = next((c for c in chromatic if c != accent and hue_distance(c, accent) > 30), None)
    minor, major = info["minor"], info["major"]
    clean = lambda f: None if (not f or f.startswith("+")) else f
    d = derive_theme(
        theme_id, primary=primary, accent=accent, secondary=secondary,
        extras=[c for c in chromatic if c not in (accent, secondary)], background=background,
        display_font=clean(major), body_font=clean(minor),
        display_name=display_name or theme_id, source="generated",
        provenance=f"Mapped from the theme '{info['name']}' in {Path(path).name} (dk1 {dk1}, dk2 {dk2}, lt1 {lt1}, accent1..6 {' '.join(accents)}).",
        dark=dk1 if luminance(dk1) < 0.1 else None)
    d.notes.extend(notes)
    d.notes.append(f"fonts: heading '{major}', body '{minor}' (fallback Arial/Georgia if not installed)")
    return d


# ---------------------------------------------------------------- YAML text

def _q(s: str) -> str:
    return json.dumps(s, ensure_ascii=False)


def spec_to_yaml(theme_id: str, spec: dict, header_comment: str = "") -> str:
    """Text of one themes.yaml entry in the same layout as the built-in file."""
    c, f = spec["colors"], spec["fonts"]
    lines = []
    if header_comment:
        lines += [f"# {ln}" if ln else "#" for ln in header_comment.splitlines()]
    lines += [f"{theme_id}:", f"  display_name: {_q(spec['display_name'])}", f"  source: {spec['source']}"]
    if spec.get("provenance"):
        lines.append(f"  provenance: {_q(spec['provenance'])}")
    lines.append("  colors:")
    for k in ("text_primary", "heading_navy", "accent", "accent_secondary", "neutral_1", "neutral_2",
              "neutral_3", "neutral_4", "semantic_negative", "semantic_positive", "background"):
        lines.append(f"    {k}: {_q(c[k])}")
    if c.get("categorical"):
        lines.append("    categorical: [" + ", ".join(_q(x) for x in c["categorical"]) + "]")
    lines.append("  fonts:")
    for k in ("display", "body", "fallback_display", "fallback_body"):
        lines.append(f"    {k}: {_q(f[k])}")
    lines.append("  logo: null")
    lines.append(f"  notes: {_q(spec.get('notes', ''))}")
    return "\n".join(lines) + "\n"
