"""Builds the 'default' theme: a plain, formal style -- Times New Roman 11pt, 1.15
spacing, no color anywhere, hierarchy via bold/italic/size only, bordered tables, US
Letter. Change the constants below to make your own, then run normalize_theme.py.

This ONLY mutates python-docx's built-in/latent styles (Normal, Heading 1-4, Title,
Caption, Table Grid) via the documented style-property API -- it never calls
styles.add_style() to synthesize a brand-new custom style definition, which python-docx
does not do as reliably as Word itself.

Run: python scripts/build_default_theme.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_LINE_SPACING
from docx.oxml.ns import qn
from docx.shared import Inches, Pt

THEME_FONT_ATTRS = ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme")


def _force_literal_font(style, font_name: str) -> None:
    """Set font.name AND strip any pre-existing *Theme rFonts attributes.

    Word's blank-document template links Title/Heading N to theme fonts
    (w:asciiTheme="majorHAnsi", commonly Calibri Light) via BOTH a literal w:ascii
    name and a theme reference on the same rFonts element -- python-docx's font.name
    setter only writes the literal name, leaving the theme reference in place, and
    the theme reference wins in rendering (confirmed: Title/Heading 1 rendered in a
    visibly different sans-serif font than Normal, which had no pre-existing theme
    ref and rendered correctly). This must run on every style this theme touches
    that might carry a theme font ref, not just Title/Heading.
    """
    style.font.name = font_name
    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        return
    for attr in THEME_FONT_ATTRS:
        key = qn(f"w:{attr}")
        if key in rfonts.attrib:
            del rfonts.attrib[key]

THEME_NAME = "default"
BODY_FONT = "Times New Roman"
BODY_SIZE = Pt(11)
LINE_SPACING = 1.15


def _strip_border_and_color(style) -> None:
    """The blank template gives Title a blue rule and Subtitle/TOC Heading/Heading 5-9
    theme colours. Remove them so 'no colour anywhere' holds in the rendered page."""
    element = style.element
    for tag in ("w:pBdr",):
        for el in element.findall(".//" + qn(tag)):
            el.getparent().remove(el)
    rpr = element.find(qn("w:rPr"))
    if rpr is not None:
        color = rpr.find(qn("w:color"))
        if color is not None:
            rpr.remove(color)


def _no_color(font) -> None:
    """Leave font.color unset (python-docx default = 'automatic', i.e. no explicit
    color) -- deliberate, per the 'no colors anywhere' spec, not an oversight."""
    font.color.rgb = None


def _base_paragraph_format(pf) -> None:
    pf.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
    pf.line_spacing = LINE_SPACING
    pf.space_after = Pt(8)
    pf.space_before = Pt(0)


def build() -> Document:
    doc = Document()

    section = doc.sections[0]
    section.page_width = Inches(8.5)
    section.page_height = Inches(11)
    section.left_margin = Inches(1)
    section.right_margin = Inches(1)
    section.top_margin = Inches(1)
    section.bottom_margin = Inches(1)

    normal = doc.styles["Normal"]
    _force_literal_font(normal, BODY_FONT)
    normal.font.size = BODY_SIZE
    _no_color(normal.font)
    _base_paragraph_format(normal.paragraph_format)

    title = doc.styles["Title"]
    _force_literal_font(title, BODY_FONT)
    title.font.size = Pt(20)
    title.font.bold = True
    _no_color(title.font)
    title.paragraph_format.space_after = Pt(12)

    heading_sizes = {1: (14, True, False), 2: (12, True, False), 3: (11, True, True), 4: (11, False, True)}
    for level, (size, bold, italic) in heading_sizes.items():
        style = doc.styles[f"Heading {level}"]
        _force_literal_font(style, BODY_FONT)
        style.font.size = Pt(size)
        style.font.bold = bold
        style.font.italic = italic
        _no_color(style.font)
        style.paragraph_format.space_before = Pt(12)
        style.paragraph_format.space_after = Pt(6)
        style.paragraph_format.keep_with_next = True

    if "Caption" in [s.name for s in doc.styles]:
        caption = doc.styles["Caption"]
        _force_literal_font(caption, BODY_FONT)
        caption.font.size = BODY_SIZE  # same size as body text, captions included
        caption.font.italic = True
        _no_color(caption.font)
        caption.paragraph_format.space_before = Pt(4)
        caption.paragraph_format.space_after = Pt(10)

    for quote_name in ("Quote", "Intense Quote"):
        if quote_name in [s.name for s in doc.styles]:
            q = doc.styles[quote_name]
            _force_literal_font(q, BODY_FONT)
            q.font.size = BODY_SIZE
            q.font.italic = True
            _no_color(q.font)

    for list_style_name in ("List Bullet", "List Number"):
        if list_style_name in [s.name for s in doc.styles]:
            ls = doc.styles[list_style_name]
            _force_literal_font(ls, BODY_FONT)
            ls.font.size = BODY_SIZE
            _no_color(ls.font)
            _base_paragraph_format(ls.paragraph_format)

    existing = [s.name for s in doc.styles]
    for name in ["Title", "Subtitle", "TOC Heading", "Caption"] + [f"Heading {n}" for n in range(1, 10)]:
        if name in existing:
            _force_literal_font(doc.styles[name], BODY_FONT)
            _strip_border_and_color(doc.styles[name])

    return doc


def main() -> None:
    doc = build()
    out_dir = Path(__file__).resolve().parent.parent / "build"
    out_dir.mkdir(exist_ok=True)
    out_path = out_dir / f"{THEME_NAME}.docx"
    doc.save(out_path)
    print(f"built {out_path}")


if __name__ == "__main__":
    main()
