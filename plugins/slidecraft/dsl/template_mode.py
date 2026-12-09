"""Template mode helpers: open a user's own .pptx/.potx, pick layouts, find the free body zone.

Used by SlideCraftDeck(template="company.pptx") in dsl/core.py. This module only reads and edits
python-pptx objects; it never imports core.py (core imports it), so the geometry it returns is
plain numbers in inches.

Body-zone heuristic (documented in docs/templates.md), for the chosen content layout:
  1. Title: the layout's title placeholder, positions inherited from the master when the layout
     has none. Its left edge and right edge become the content margins; its bottom edge plus
     0.15in becomes BODY_TOP.
  2. Footer: the highest top edge among the layout's footer / slide-number / date placeholders
     (those in the lower 40% of the slide). BODY_BOTTOM is that top minus 0.40in, which leaves a
     0.3in strip for the "Source:" line. With no footer placeholders, the footer top is taken as
     0.3in above the slide bottom.
  3. Master and layout "chrome": non-placeholder shapes (logos, bars, rules). Anything in the
     bottom 30% that overlaps the content width lifts the footer top; a shape in the top 35% whose bottom is below the title's
     bottom pushes BODY_TOP down (a rule under the title); a tall narrow shape (at least half the
     slide high, under 30% wide) hugging the left or right edge pulls that margin inward by 0.25in.
     Shapes covering nearly the whole slide (a background panel) are ignored.
  Chrome in the middle of the slide (a watermark, a large decorative picture) is NOT detected.
"""

from __future__ import annotations

import copy
import io
import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE, PP_PLACEHOLDER
from pptx.oxml import parse_xml
from pptx.oxml.ns import qn

EMU = 914400.0
MIN_SLIDE_W_IN, MIN_SLIDE_H_IN = 8.0, 4.5
MIN_BODY_H_IN = 2.5
TITLE_GAP_IN = 0.15
SOURCE_STRIP_IN = 0.40
SIDE_CLEARANCE_IN = 0.25

CONTENT_LAYOUT_PREFERENCE = ("Title Only", "Title and Content", "Title and Body", "Title, Content",
                             "Content with Title")
COVER_LAYOUT_PREFERENCE = ("Title Slide", "Cover", "Title")
SECTION_LAYOUT_PREFERENCE = ("Section Header", "Section Title", "Section", "Divider")

_TITLE_TYPES = (PP_PLACEHOLDER.TITLE, PP_PLACEHOLDER.CENTER_TITLE)
_FOOTER_TYPES = (PP_PLACEHOLDER.FOOTER, PP_PLACEHOLDER.SLIDE_NUMBER, PP_PLACEHOLDER.DATE)


@dataclass
class BodyZone:
    slide_w: float
    slide_h: float
    left: float
    width: float
    title_top: float
    title_bottom: float
    title_left: float
    title_width: float
    footer_top: float
    body_top: float
    body_bottom: float
    notes: list = field(default_factory=list)

    def as_dict(self) -> dict:
        return {k: round(v, 4) if isinstance(v, float) else v for k, v in self.__dict__.items() if k != "notes"}


def open_template(path: str | Path) -> Presentation:
    """Open a .pptx or .potx. python-pptx refuses .potx (its main part has a template content
    type), so that one is re-labelled in memory first. The file on disk is never touched."""
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"template not found: {path}")
    if path.suffix.lower() not in (".pptx", ".potx", ".pptm", ".potm", ".ppsx"):
        raise ValueError(f"template must be a .pptx or .potx file, got '{path.suffix}'")
    try:
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
            if "[Content_Types].xml" not in names:
                raise ValueError("not an Office file (no [Content_Types].xml)")
            ct = z.read("[Content_Types].xml").decode("utf-8")
            relabelled = re.sub(r"application/vnd\.openxmlformats-officedocument\.presentationml\.(template|slideshow)\.main\+xml",
                                "application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml", ct)
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as out:
                for n in names:
                    out.writestr(n, relabelled.encode("utf-8") if n == "[Content_Types].xml" else z.read(n))
            buf.seek(0)
    except zipfile.BadZipFile as exc:
        raise ValueError(f"{path} is not a valid .pptx/.potx (not a zip file)") from exc
    return Presentation(buf)


def harvest_and_drop_sample_slides(prs) -> dict:
    """Remove every slide the template ships with (their layouts and masters stay) and return the
    footer / slide-number / date placeholder XML plus the footer text found on the first sample
    slide that has them, so new slides can carry the same footer."""
    found = {"ftr": None, "sldNum": None, "footer_text": None}
    for slide in prs.slides:
        for sh in slide.shapes:
            if not sh.is_placeholder:
                continue
            ph = sh._element.find(".//" + qn("p:ph"))
            kind = ph.get("type")
            if kind in ("ftr", "sldNum") and found[kind] is None:
                found[kind] = copy.deepcopy(sh._element)
                if kind == "ftr" and sh.has_text_frame:
                    found["footer_text"] = sh.text_frame.text
    lst = prs.slides._sldIdLst
    for sid in list(lst):
        prs.part.drop_rel(sid.rId)
        lst.remove(sid)
    return found


def _norm(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip().lower())


def layout_by_name(prs, name) -> object | None:
    if isinstance(name, int):
        return prs.slide_layouts[name] if 0 <= name < len(prs.slide_layouts) else None
    for lay in prs.slide_layouts:
        if _norm(lay.name) == _norm(str(name)):
            return lay
    return None


def _has_title(layout) -> bool:
    return any(_ph_type(p) in _TITLE_TYPES for p in layout.placeholders)


def _ph_type(ph):
    try:
        return ph.placeholder_format.type
    except (ValueError, KeyError, AttributeError):
        return None


def pick_layout(prs, preference=CONTENT_LAYOUT_PREFERENCE, override=None, need_title_type=PP_PLACEHOLDER.TITLE):
    """`override` (name or index) wins and must exist. Otherwise the first preference name that
    exists and has a title; otherwise the first layout with a real TITLE placeholder; otherwise
    any layout with a title of either kind."""
    if override is not None:
        lay = layout_by_name(prs, override)
        if lay is None:
            names = ", ".join(repr(l.name) for l in prs.slide_layouts)
            raise ValueError(f"layout {override!r} not found in the template. Layouts: {names}")
        if not _has_title(lay):
            raise ValueError(f"layout {lay.name!r} has no title placeholder; the slide title needs one")
        return lay
    for name in preference:
        lay = layout_by_name(prs, name)
        if lay is not None and _has_title(lay):
            return lay
    for lay in prs.slide_layouts:
        if any(_ph_type(p) == need_title_type for p in lay.placeholders):
            return lay
    for lay in prs.slide_layouts:
        if _has_title(lay):
            return lay
    names = ", ".join(repr(l.name) for l in prs.slide_layouts) or "none"
    raise ValueError(f"no layout in the template has a title placeholder (layouts: {names}); "
                     "add one in PowerPoint (Slide Master view) or pass layout= naming a different template")


def _box(shape):
    try:
        return shape.left / EMU, shape.top / EMU, shape.width / EMU, shape.height / EMU
    except (TypeError, AttributeError):
        return None


def title_placeholder(layout):
    for ph in layout.placeholders:
        if _ph_type(ph) in _TITLE_TYPES:
            return ph
    return None


def derive_body_zone(prs, layout) -> BodyZone:
    sw, sh = prs.slide_width / EMU, prs.slide_height / EMU
    if sw < MIN_SLIDE_W_IN or sh < MIN_SLIDE_H_IN:
        raise ValueError(
            f"template slide size is {sw:.2f} x {sh:.2f} in, smaller than the {MIN_SLIDE_W_IN} x {MIN_SLIDE_H_IN} in "
            "the layout primitives need. In PowerPoint use Design > Slide Size > Widescreen (or Custom) and save.")
    notes: list[str] = []
    tp = title_placeholder(layout)
    tb = _box(tp) if tp is not None else None
    if tb is None:
        raise ValueError(f"layout {layout.name!r}: cannot read the title placeholder position")
    t_left, t_top, t_w, t_h = tb
    title_bottom = t_top + t_h

    footer_top = sh - 0.30
    saw_footer = False
    for ph in layout.placeholders:
        if _ph_type(ph) in _FOOTER_TYPES:
            b = _box(ph)
            if b and b[1] > sh * 0.6:
                footer_top = min(footer_top, b[1]) if saw_footer else b[1]
                saw_footer = True
    left, right = t_left, t_left + t_w

    shapes = [s for s in layout.shapes if not s.is_placeholder]
    show_master = layout._element.get("showMasterSp") != "0"
    if show_master:
        shapes += [s for s in layout.slide_master.shapes if not s.is_placeholder]
    for s in shapes:
        b = _box(s)
        if b is None:
            continue
        x, y, w, h = b
        if w >= 0.9 * sw and h >= 0.9 * sh:
            continue  # background panel
        overlaps_content = x < right and x + w > left
        if y >= 0.70 * sh:
            if overlaps_content:  # a logo parked in the far corner, outside the content width, does not count
                footer_top = min(footer_top, y)
        elif y + h <= 0.35 * sh and y + h > title_bottom and x < t_left + t_w and x + w > t_left:
            title_bottom = max(title_bottom, y + h)
            notes.append(f"shape '{s.name}' below the title lowers the body top")
        if h >= 0.5 * sh and w < 0.3 * sw:
            if x + w / 2 < sw / 2:
                left = max(left, x + w + SIDE_CLEARANCE_IN)
            else:
                right = min(right, x - SIDE_CLEARANCE_IN)

    width = right - left
    if width < 0.55 * sw:
        notes.append("title/side chrome leaves under 55% of the width; fell back to 0.5in margins")
        left, width = 0.5, sw - 1.0
    body_top = title_bottom + TITLE_GAP_IN
    body_bottom = footer_top - SOURCE_STRIP_IN
    if body_bottom - body_top < MIN_BODY_H_IN:
        raise ValueError(
            f"layout {layout.name!r} leaves only {body_bottom - body_top:.2f} in of body height "
            f"(title ends {title_bottom:.2f} in, footer starts {footer_top:.2f} in). Pick another layout= "
            "with a smaller title and footer, or shrink them in the slide master.")
    return BodyZone(sw, sh, left, width, t_top, title_bottom, t_left, t_w, footer_top, body_top, body_bottom, notes)


def effective_title_size_pt(layout) -> float | None:
    """Title font size from the layout's own list style, else the master's title style."""
    tp = title_placeholder(layout)
    if tp is None:
        return None
    paths = [
        (tp._element, ".//a:lstStyle/a:lvl1pPr/a:defRPr"),
        (layout.slide_master._element, ".//p:txStyles/p:titleStyle/a:lvl1pPr/a:defRPr"),
    ]
    for root, xp in paths:
        el = root.find(xp, {"a": "http://schemas.openxmlformats.org/drawingml/2006/main",
                            "p": "http://schemas.openxmlformats.org/presentationml/2006/main"})
        if el is not None and el.get("sz"):
            return int(el.get("sz")) / 100.0
    # the master's own title placeholder may carry the size
    for sp in layout.slide_master.placeholders:
        if _ph_type(sp) in _TITLE_TYPES:
            el = sp._element.find(".//a:lstStyle/a:lvl1pPr/a:defRPr", {"a": "http://schemas.openxmlformats.org/drawingml/2006/main"})
            if el is not None and el.get("sz"):
                return int(el.get("sz")) / 100.0
    return None


def footer_shapes_for_slide(layout, harvested: dict, footer_text: str | None) -> list:
    """XML elements to append to a new slide so it shows the footer and slide number the way the
    template's own slides do. Prefers the elements copied from a sample slide; otherwise builds
    them from the layout's placeholders."""
    out = []
    ns = ('xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
          'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"')
    text = footer_text if footer_text is not None else harvested.get("footer_text")
    for lph in layout.placeholders:
        kind = _ph_type(lph)
        if kind not in (PP_PLACEHOLDER.FOOTER, PP_PLACEHOLDER.SLIDE_NUMBER):
            continue
        is_ftr = kind == PP_PLACEHOLDER.FOOTER
        key = "ftr" if is_ftr else "sldNum"
        if is_ftr and not text:
            continue  # an empty footer placeholder shows nothing; skip it
        ph = lph._element.find(".//" + qn("p:ph"))
        attrs = " ".join(f'{k}="{v}"' for k, v in ph.attrib.items())
        if harvested.get(key) is not None:
            el = copy.deepcopy(harvested[key])
            if is_ftr and footer_text is not None:
                for i, t in enumerate(el.iter(qn("a:t"))):
                    t.text = footer_text if i == 0 else ""  # first run carries it; clear sample text
            out.append(el)
            continue
        if is_ftr:
            body = f'<a:p><a:r><a:rPr lang="en-US"/><a:t>{_xml_escape(text)}</a:t></a:r></a:p>'
        else:
            body = ('<a:p><a:fld id="{B6F15528-21DE-4FAA-801E-634DDDAF4B2B}" type="slidenum">'
                    '<a:rPr lang="en-US"/><a:t>‹#›</a:t></a:fld><a:endParaRPr lang="en-US"/></a:p>')
        xml = (f'<p:sp {ns}><p:nvSpPr><p:cNvPr id="900" name="{"Footer" if is_ftr else "Slide Number"} Placeholder"/>'
               f'<p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr><p:nvPr><p:ph {attrs}/></p:nvPr></p:nvSpPr>'
               f'<p:spPr/><p:txBody><a:bodyPr/><a:lstStyle/>{body}</p:txBody></p:sp>')
        out.append(parse_xml(xml))
    return out


def _xml_escape(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def has_slide_number_placeholder(layout) -> bool:
    return any(_ph_type(p) == PP_PLACEHOLDER.SLIDE_NUMBER for p in layout.placeholders)


def strip_unused_placeholders(slide, keep_types=_TITLE_TYPES + (PP_PLACEHOLDER.SUBTITLE,), keep_ids=()):
    """Delete empty placeholders that python-pptx cloned from the layout (body, picture, ...) so
    no 'Click to add text' ghosts are left on the slide."""
    for ph in list(slide.placeholders):
        if ph.placeholder_format.idx in keep_ids or _ph_type(ph) in keep_types:
            continue
        if ph.has_text_frame and ph.text_frame.text.strip():
            continue
        ph._element.getparent().remove(ph._element)
