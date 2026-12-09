"""Core grid + deck/slide scaffolding. Layout primitives (dsl/primitives.py) are built
on top of this — nothing outside this file should touch raw python-pptx Inches/Pt math
directly. That constraint is the point: it's what keeps a theme's tokens (margins, colors,
fonts) enforced everywhere instead of hand-typed per slide. See references/design-principles.md.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

from . import template_mode as tm
from .theme import Theme, load_theme

# 16:9 slide, inches
SLIDE_W_IN = 13.333
SLIDE_H_IN = 7.5

# Spacing scale (calibrated 2026-09-03 against measured output + published design-system
# research — a spacing and typography calibration pass). An 8px-style grid is a
# SCREEN-pixel convention; this file's native unit is inches (the deck must open correctly in
# native PowerPoint, not just render via LibreOffice), so the equivalent discipline here is a
# clean sixteenths-of-an-inch scale — same idea (a small fixed vocabulary, reject arbitrary
# in-between values), different unit. Name = numerator over 16.
SPACE_1_IN = 0.0625   # 1/16" — tightest gap worth using on purpose (e.g. label-to-body)
SPACE_2_IN = 0.125    # 2/16" — internal card/box padding
SPACE_3_IN = 0.1875   # 3/16" — grid gutter between same-row siblings
SPACE_4_IN = 0.25     # 4/16" — gap between adjacent content blocks (card row to table, etc.)
SPACE_6_IN = 0.375    # 6/16" — gap between distinct visual GROUPS (~2x a same-group gutter,
                       #         per Gestalt proximity: within-group spacing must read as
                       #         smaller than between-group spacing)
SPACE_8_IN = 0.5      # 8/16" — slide margin (also the published minimum safe-zone)

# Micro-typography density tiers (2026-09-05, per the density-as-3-dimensions design: this
# tier is ONLY the third dimension — font/padding scale — never a stand-in for the other two
# (which archetype gets picked, and how much evidence a content schema requires). A primitive
# takes a `density` string and scales its OWN padding/gap/font constants by these factors; it
# never changes which primitive gets used or how many fields the content has. "standard" (1.0
# everywhere) reproduces the exact numbers this DSL already shipped with — changing the
# default here would be a silent behavior change across every existing call site.
DENSITY_TIERS = {
    "compact": {"pad": 0.72, "font": 0.90, "gap": 0.70},   # case-comp-style packing
    "standard": {"pad": 1.00, "font": 1.00, "gap": 1.00},  # the validated default
    "spacious": {"pad": 1.35, "font": 1.08, "gap": 1.50},  # keynote/executive-summary style
}
DEFAULT_DENSITY = "standard"


def density_factors(density: str) -> dict:
    if density not in DENSITY_TIERS:
        raise ValueError(f"Unknown density '{density}'. Available: {', '.join(DENSITY_TIERS)}")
    return DENSITY_TIERS[density]


# Layout grid, per the slide design system (skills/slidecraft/references/seasonedslides-skill.md):
# consistent left/right margins on every slide, title zone ~12-15% of height,
# footer zone ~5-8% of height.
MARGIN_IN = SPACE_8_IN  # 0.5in — at the published 0.5-0.75in safe-zone minimum, on-scale
TITLE_ZONE_H_IN = 1.55  # room for a category badge + a 2-line action title at 26pt — widened
                         # 2026-09-03 after LINE_HEIGHT_SAFETY_MARGIN (see below) revealed the
                         # previous 1.35 was already too tight; the geometry checker now FAILs
                         # this box explicitly if it's ever undersized again
FOOTER_ZONE_H_IN = 0.5
GRID_COLS = 12
GRID_GUTTER_IN = SPACE_3_IN
# A FIXED absolute corner radius, not a percentage of each shape's own shortest side — an 8%
# relative radius (this pass's first attempt) gives visibly different-looking curves on a
# 0.8in-tall card vs. a 3in-tall card on the SAME slide, which reads as inconsistent rather
# than as one design system. Real card systems fix the absolute radius and let it be a smaller
# proportion of bigger shapes (2026-09-03 calibration follow-up).
CORNER_RADIUS_IN = 0.09

BODY_TOP_IN = TITLE_ZONE_H_IN + SPACE_3_IN
BODY_BOTTOM_IN = SLIDE_H_IN - FOOTER_ZONE_H_IN - 0.1
BODY_H_IN = BODY_BOTTOM_IN - BODY_TOP_IN
CONTENT_W_IN = SLIDE_W_IN - 2 * MARGIN_IN

BODY_TOP_IN_DEFAULT, BODY_BOTTOM_IN_DEFAULT = BODY_TOP_IN, BODY_BOTTOM_IN
MARGIN_IN_DEFAULT, CONTENT_W_IN_DEFAULT = MARGIN_IN, CONTENT_W_IN
_DEFAULT_GEOMETRY = dict(SLIDE_W_IN=SLIDE_W_IN, SLIDE_H_IN=SLIDE_H_IN, MARGIN_IN=MARGIN_IN,
                         CONTENT_W_IN=CONTENT_W_IN, TITLE_ZONE_H_IN=TITLE_ZONE_H_IN,
                         FOOTER_ZONE_H_IN=FOOTER_ZONE_H_IN, BODY_TOP_IN=BODY_TOP_IN,
                         BODY_BOTTOM_IN=BODY_BOTTOM_IN, BODY_H_IN=BODY_H_IN)


def set_geometry(values: dict | None = None) -> dict:
    """Rebind the slide-geometry module constants (slide size, margins, body zone) and return the
    values now in force. `None` restores the built-in 13.333 x 7.5 in grid.

    The constants are module globals because col_x() and every header/footer helper read them at
    call time. Template mode (SlideCraftDeck(template=...)) is the only caller that passes values.
    The state is process-wide, so build one deck at a time; SlideCraftDeck re-applies its own
    values whenever it adds a slide, which keeps sequential and interleaved add_slide calls right.
    Code that did `from dsl.core import BODY_TOP_IN` holds a copy taken at import time and keeps
    the default; read `deck.body_top_in` / `deck.body_bottom_in` when building on a template."""
    g = globals()
    vals = dict(_DEFAULT_GEOMETRY if values is None else values)
    for k in _DEFAULT_GEOMETRY:
        g[k] = vals[k]
    return vals


_MARKUP_RE = re.compile(r"\*\*(.+?)\*\*|\{\{(.+?)\}\}")


def protect_widows(text: str) -> str:
    """Glue the last two words of every line/paragraph together with a non-breaking space, so
    natural word-wrap can never strand a single word alone on the box's last line — the
    "unbalanced box" pattern flagged in review (2026-09-04).

    Deliberately NOT a word-wrap simulator: an earlier draft of this fix tried to predict actual
    line breaks from an average-character-width estimate, which a second review correctly
    rejected as unreliable (proportional fonts vary character width too much for a char-count
    model to predict real wrap points, and a wrong prediction would train users to ignore QA
    output). This needs no wrap prediction at all — whatever line the text actually breaks to,
    gluing the final word pair together guarantees that line has at least two words on it, or
    none of the tail flows to its own line. Standard word-processor widow control uses the same
    trick. Applied automatically inside add_textbox/add_bulleted_text — never call this yourself
    for text going through those.
    """
    def _protect_one(line: str) -> str:
        idx = line.rfind(" ")
        if idx == -1:
            return line
        return line[:idx] + " " + line[idx + 1:]

    return "\n".join(_protect_one(line) for line in text.split("\n"))


def parse_markup(text: str) -> list[tuple[str, bool, bool]]:
    """Phrase-level emphasis markup:
    `**word**` -> bold, same color. `{{word}}` -> bold + accent color.
    Encodes the standing rule ("bold 2-4 key words per bullet, every slide") as something
    the DSL enforces structurally rather than something remembered per-slide.

    TRAP (hit during v1 build, demo/build_demo.py): never use `{{}}` on text that's already
    being placed on an accent-filled background (e.g. inside a `variant="highlight"` card, or
    a stat_callout's own big number) — the run renders in theme.accent regardless of the
    `color` you passed to add_textbox, so accent-on-accent text goes invisible. `{{}}` is for
    highlighting a phrase WITHIN normal-colored text, not for text already isolated on an
    accent surface.

    Returns a list of (segment_text, bold, accent) triples in order."""
    segments: list[tuple[str, bool, bool]] = []
    pos = 0
    for m in _MARKUP_RE.finditer(text):
        if m.start() > pos:
            segments.append((text[pos:m.start()], False, False))
        if m.group(1) is not None:
            segments.append((m.group(1), True, False))
        else:
            segments.append((m.group(2), True, True))
        pos = m.end()
    if pos < len(text):
        segments.append((text[pos:], False, False))
    return segments or [(text, False, False)]


# Rough average glyph width as a fraction of font size, and line-height factors. Shared by
# every primitive that auto-sizes a container AND by qa/geometry_check.py's overflow check —
# ONE estimator, not two independently-maintained guesses (that drift was a real bug: the
# checker's first version used its own separate estimate and disagreed with the DSL).
#
# Two factors, not one (calibrated 2026-09-03): published typography guidance is explicit that
# heading and body line-height should NOT share a value — headings read best tight (1.0-1.35x,
# since they're rarely more than 1-2 lines and extra leading just looks like a mistake), body
# text needs more air to stay readable (1.4-1.6x is the common recommendation). A single 1.25
# factor for everything (the original value here) split the difference in a way that was
# technically fine for headings but noticeably tight for body copy — since this tool's decks
# are viewed at a distance in compact boxes rather than read up close for long stretches, body
# lands at the tighter end of the readability range (1.35) rather than the full 1.5-1.6.
HEADING_LINE_HEIGHT_FACTOR = 1.2
BODY_LINE_HEIGHT_FACTOR = 1.35
AVG_CHAR_WIDTH_FACTOR = 0.52
# The line-spacing-compounding issue this margin originally worked around (see git history,
# 2026-09-03) is now fixed at the root: add_textbox/add_bulleted_text set an EXACT
# point line-spacing (a:spcPts) instead of a relative multiple (a:spcPct), which removes the
# renderer-dependent ambiguity entirely. A small margin remains for a different, unrelated
# reason — AVG_CHAR_WIDTH_FACTOR is still an approximation of average glyph width, not a real
# per-font measurement, so wrapped line COUNT can still come out slightly low for wide text.
LINE_HEIGHT_SAFETY_MARGIN = 1.08


def estimate_text_block_height_in(text: str, size_pt: float, width_in: float,
                                   line_height_factor: float = BODY_LINE_HEIGHT_FACTOR) -> float:
    """How tall a text block needs to be to hold `text` (markup stripped) at `size_pt` in a
    box `width_in` wide, wrapping naturally. Paragraph breaks (\\n\\n or \\n) each force a new
    line regardless of remaining width, matching how add_bulleted_text/add_textbox render them.
    Pass `HEADING_LINE_HEIGHT_FACTOR` for title-sized text — see the module-level note above on
    why heading and body text use different factors. Must match whatever line_height_factor the
    matching add_textbox/add_bulleted_text call actually renders with, or the estimate and the
    real render drift apart (exactly the kind of two-estimators-disagreeing bug already hit
    once with the QA checker)."""
    plain = "".join(seg for seg, _, _ in parse_markup(text))
    char_w_in = (size_pt * AVG_CHAR_WIDTH_FACTOR) / 72.0
    chars_per_line = max(1, int(width_in / char_w_in))
    line_h_in = (size_pt * line_height_factor) / 72.0
    total_lines = 0
    for para in re.split(r"\n+", plain):
        para = para.strip()
        if not para:
            continue
        total_lines += max(1, -(-len(para) // chars_per_line))  # ceil div
    return max(1, total_lines) * line_h_in * LINE_HEIGHT_SAFETY_MARGIN


def _strip_style(shape):
    """Remove the <p:style> effectRef/fillRef/lnRef block python-pptx puts on every autoshape.
    Without this, an explicit empty <a:effectLst/> (the normal way to say "no shadow") is
    still overridden by the theme's effectRef in LibreOffice's renderer — confirmed by
    inspecting the raw XML during the v1 build ("unwanted drop shadows").
    Removing the whole style block is unambiguous in both LibreOffice and native PowerPoint."""
    style = shape._element.find(qn("p:style"))
    if style is not None:
        shape._element.remove(style)


def col_x(col_start: int, col_span: int) -> tuple[float, float]:
    """1-indexed column start (1..12) and span -> (left_in, width_in) within the content area."""
    col_w = (CONTENT_W_IN - GRID_GUTTER_IN * (GRID_COLS - 1)) / GRID_COLS
    left = MARGIN_IN + (col_start - 1) * (col_w + GRID_GUTTER_IN)
    width = col_span * col_w + (col_span - 1) * GRID_GUTTER_IN
    return left, width


def weighted_positions(col_start: int, col_span: int, n: int, weights: list[float] | None = None,
                        gutter: float = GRID_GUTTER_IN) -> list[tuple[float, float]]:
    """N siblings (equal by default, or proportional to `weights`) splitting the OUTER bounds of
    `col_x(col_start, col_span)` continuously — i.e. NOT quantized to the 12-column integer
    grid. That quantization is right for aligning independent elements/rows to each other, but
    wrong for subdividing one row into N pieces when 12 doesn't divide evenly by N: 5 items
    across 12 columns floors to spans of [2,2,2,2,2]=10 with 2 columns leftover, and dumping
    that leftover onto the first items (the previous approach) produces visibly unequal card
    widths on screen — a real bug a user caught immediately just by looking
    (2026-09-04). Continuous division has no such rounding artifact: every sibling gets exactly
    its proportional share of the real available width, gutters included."""
    outer_left, outer_width = col_x(col_start, col_span)
    if not weights:
        weights = [1.0] * n
    assert len(weights) == n
    total_w = sum(weights)
    available = outer_width - gutter * (n - 1)
    positions = []
    x = outer_left
    for w in weights:
        item_w = available * (w / total_w)
        positions.append((x, item_w))
        x += item_w + gutter
    return positions


@dataclass
class SlideMeta:
    action_title: str
    category_badge: str | None = None
    source: str | None = None
    page_number: int | None = None
    confidentiality_note: str | None = None


class SlideBuilder:
    """Wraps one python-pptx slide + the active theme. Primitives are added as methods
    (monkey-patched from primitives.py) that only ever call col_x()/theme tokens for
    positioning — never a bare Inches() literal."""

    def __init__(self, slide, theme: Theme, deck: "SlideCraftDeck"):
        self.slide = slide
        self.theme = theme
        self.deck = deck
        self._elements: list[dict] = []  # for the geometry QA pass

    # -- low-level shape helpers, used by primitives.py --

    def add_textbox(
        self,
        col_start: int,
        col_span: int,
        top_in: float,
        height_in: float,
        text: str,
        *,
        size_pt: float,
        color: RGBColor,
        bold: bool = False,
        font: str | None = None,
        align: PP_ALIGN = PP_ALIGN.LEFT,
        anchor: MSO_ANCHOR = MSO_ANCHOR.TOP,
        word_wrap: bool = True,
        line_height_factor: float = BODY_LINE_HEIGHT_FACTOR,
        tag: str = "text",
        left_in: float | None = None,
        width_in: float | None = None,
    ):
        if left_in is not None and width_in is not None:
            left, width = left_in, width_in
        else:
            left, width = col_x(col_start, col_span)
        box = self.slide.shapes.add_textbox(Inches(left), Inches(top_in), Inches(width), Inches(height_in))
        tf = box.text_frame
        tf.word_wrap = word_wrap
        # Zero internal margins when the caller passed an explicit left_in/width_in — that means
        # they already did precise inset math (e.g. primitives.py's _inset()), and the
        # textbox's own ~0.05in default margin would silently add MORE inset on top of it.
        # Caught in review, 2026-09-03: a card's intended 0.125in padding was rendering as
        # 0.175in for exactly this reason.
        if left_in is not None and width_in is not None:
            tf.margin_left = tf.margin_right = Inches(0)
        else:
            tf.margin_left = tf.margin_right = Inches(0.05)
        tf.margin_top = tf.margin_bottom = Inches(0.03)
        tf.vertical_anchor = anchor
        p = tf.paragraphs[0]
        p.alignment = align
        # Exact POINT line spacing (a:spcPts), not a relative multiple (a:spcPct) — a relative
        # multiple is defined against the renderer's own "single line spacing" for the current
        # font, which LibreOffice and PowerPoint compute differently (confirmed by a real
        # regression: a relative 1.2x factor rendered taller in LibreOffice than the estimator
        # assumed, badly enough to strike a divider through a title's second line). An exact
        # point value has no such ambiguity (2026-09-03 calibration follow-up).
        p.line_spacing = Pt(size_pt * line_height_factor)
        # A literal "\n" in `text` forces a real line break at that exact point (a genuine
        # <a:br/> via add_line_break(), not a raw newline embedded in run text — the latter
        # isn't reliably interpreted as a break by every renderer). This is the tool a rag-
        # quality fix needs: after rendering and looking, if a line's wrap point creates a bad
        # rag or a widow, insert "\n" at the word you want the break to fall after and re-render
        # — see the render-view-adjust loop, added 2026-09-04.
        lines = protect_widows(text).split("\n")
        for line_idx, line in enumerate(lines):
            if line_idx > 0:
                p.add_line_break()
            for seg_text, seg_bold, seg_accent in parse_markup(line):
                run = p.add_run()
                run.text = seg_text
                run.font.size = Pt(size_pt)
                run.font.bold = bold or seg_bold
                run.font.name = font or self.theme.font_body
                run.font.color.rgb = self.theme.accent if seg_accent else color
        box.name = f"{tag}::{len(self._elements)}"
        plain_text = "".join(seg for seg, _, _ in parse_markup(text))
        self._elements.append(
            {"tag": tag, "left": left, "top": top_in, "width": width, "height": height_in, "text": plain_text}
        )
        return box

    def add_rect(
        self,
        col_start: int,
        col_span: int,
        top_in: float,
        height_in: float,
        *,
        fill: RGBColor | None,
        line: RGBColor | None = None,
        line_width_pt: float = 0.75,
        rounded: bool = False,
        corner_radius_in: float = CORNER_RADIUS_IN,
        dashed: bool = False,
        tag: str = "rect",
        left_in: float | None = None,
        width_in: float | None = None,
    ):
        if left_in is not None and width_in is not None:
            left, width = left_in, width_in
        else:
            left, width = col_x(col_start, col_span)
        shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
        shp = self.slide.shapes.add_shape(shape_type, Inches(left), Inches(top_in), Inches(width), Inches(height_in))
        if rounded:
            # OOXML's roundRect adjustment is a PERCENTAGE of the shape's own shortest side —
            # PowerPoint's default (16.67%) is visibly softer than the 5-10% "business card"
            # convention, but a FIXED percentage also looks inconsistent across differently-
            # sized cards on the same slide (a percentage of a short card's short side is a
            # smaller absolute radius than the same percentage of a tall card's). Convert a
            # fixed absolute radius to the right percentage per-shape instead, so every card
            # gets the same visual curve regardless of its own dimensions.
            shortest_side = min(width, height_in)
            shp.adjustments[0] = min(0.5, corner_radius_in / shortest_side) if shortest_side else 0.08
        if fill is None:
            shp.fill.background()
        else:
            shp.fill.solid()
            shp.fill.fore_color.rgb = fill
        if line is None:
            shp.line.fill.background()
        else:
            shp.line.color.rgb = line
            shp.line.width = Pt(line_width_pt)
            if dashed:
                # No high-level python-pptx API for dash style — same raw-oxml pattern
                # add_bulleted_text already uses for bullet color/font (a:buClr/a:buFont).
                # Real case-comp decks use a dashed border constantly to mark a sub-box as
                # "grouped under" its parent section without a heavier solid outline —
                # unsupported here until a dense slide needed it
                # (2026-09-05).
                ln = shp.line._get_or_add_ln()
                ln.append(ln.makeelement(qn("a:prstDash"), {"val": "dash"}))
        shp.shadow.inherit = False
        _strip_style(shp)  # inherit=False alone leaves p:style/effectRef, which LibreOffice
                            # still honors — see _strip_style's docstring for the full story
        shp.name = f"{tag}::{len(self._elements)}"
        self._elements.append(
            {"tag": tag, "left": left, "top": top_in, "width": width, "height": height_in}
        )
        return shp

    def add_bulleted_text(
        self,
        col_start: int,
        col_span: int,
        top_in: float,
        height_in: float,
        paragraphs: list[str],
        *,
        size_pt: float,
        color: RGBColor,
        bullet_color: RGBColor | None = None,
        font: str | None = None,
        para_spacing_pt: float = 6.0,
        line_height_factor: float = BODY_LINE_HEIGHT_FACTOR,
        tag: str = "bulleted_text",
        left_in: float | None = None,
        width_in: float | None = None,
    ):
        """Each string in `paragraphs` becomes its own visual bullet point (a small dot marker
        + hanging indent), not just a paragraph gap — a real marker reads as "distinct items"
        far more clearly than whitespace alone (review finding, 2026-09-03)."""
        if left_in is not None and width_in is not None:
            left, width = left_in, width_in
        else:
            left, width = col_x(col_start, col_span)
        box = self.slide.shapes.add_textbox(Inches(left), Inches(top_in), Inches(width), Inches(height_in))
        tf = box.text_frame
        tf.word_wrap = True
        if left_in is not None and width_in is not None:
            tf.margin_left = tf.margin_right = Inches(0)  # see add_textbox's matching note
        else:
            tf.margin_left = tf.margin_right = Inches(0.05)
        tf.margin_top = tf.margin_bottom = Inches(0.03)
        bullet_indent_in = 0.16
        for i, para_text in enumerate(paragraphs):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.space_before = Pt(0 if i == 0 else para_spacing_pt)
            p.line_spacing = Pt(size_pt * line_height_factor)  # exact points — see add_textbox's note
            pPr = p._pPr  # always creates+returns the element, never None
            pPr.set("marL", str(Inches(bullet_indent_in)))
            pPr.set("indent", str(-Inches(bullet_indent_in)))
            bu_char = pPr.makeelement(qn("a:buChar"), {"char": "•"})
            bu_font = pPr.makeelement(qn("a:buFont"), {"typeface": "Arial"})
            bu_clr = pPr.makeelement(qn("a:buClr"))
            srgb = bu_clr.makeelement(qn("a:srgbClr"), {"val": str(bullet_color or color)})
            bu_clr.append(srgb)
            pPr.append(bu_clr)
            pPr.append(bu_font)
            pPr.append(bu_char)
            # Same forced-break support as add_textbox — see its matching note.
            for line_idx, line in enumerate(protect_widows(para_text).split("\n")):
                if line_idx > 0:
                    p.add_line_break()
                for seg_text, seg_bold, seg_accent in parse_markup(line):
                    run = p.add_run()
                    run.text = seg_text
                    run.font.size = Pt(size_pt)
                    run.font.bold = seg_bold
                    run.font.name = font or self.theme.font_body
                    run.font.color.rgb = self.theme.accent if seg_accent else color
        box.name = f"{tag}::{len(self._elements)}"
        plain_text = " ".join("".join(seg for seg, _, _ in parse_markup(t)) for t in paragraphs)
        self._elements.append(
            {"tag": tag, "left": left, "top": top_in, "width": width, "height": height_in, "text": plain_text}
        )
        return box

    def add_image(
        self,
        col_start: int,
        col_span: int,
        top_in: float,
        image_path: str,
        *,
        height_in: float | None = None,
        tag: str = "image",
        left_in: float | None = None,
        width_in: float | None = None,
    ):
        """A real embedded picture (logo, packaging render, product photo) — the one content
        type every other primitive in this file deliberately can't produce. Preserves the
        image's own aspect ratio: pass a width (via col_span or width_in) and leave `height_in`
        unset to let python-pptx scale height automatically from the image's real proportions,
        the same way dragging a corner handle in PowerPoint works, rather than stretching width
        and height independently.

        Tagged with the same `tag::index` convention as every shape in this file specifically
        so qa/geometry_check.py's extract_boxes() can see it — that function skips any shape
        whose name has no `::`, which is exactly what a plain python-pptx `add_picture()` call
        made outside this DSL (e.g. a post-processing pass on an already-built .pptx) would
        produce: a picture invisible to every boundary/overlap/dead-space check, silently, with
        no warning. Route image placement through this method instead of raw post-processing
        for anything that should actually be checked.
        """
        if left_in is not None and width_in is not None:
            left, width = left_in, width_in
        else:
            left, width = col_x(col_start, col_span)
        kwargs = {"height": Inches(height_in)} if height_in is not None else {}
        pic = self.slide.shapes.add_picture(image_path, Inches(left), Inches(top_in), Inches(width), **kwargs)
        actual_height_in = pic.height / 914400
        pic.name = f"{tag}::{len(self._elements)}"
        self._elements.append(
            {"tag": tag, "left": left, "top": top_in, "width": width, "height": actual_height_in}
        )
        return actual_height_in

    def add_rule(self, top_in: float, *, color: RGBColor, height_pt: float = 2.25, tag: str = "rule"):
        """A thin full-content-width horizontal rule (the MBB 'divider under the title' move)."""
        h_in = height_pt / 72.0
        return self.add_rect(1, GRID_COLS, top_in, h_in, fill=color, line=None, tag=tag)

    # -- header / footer, applied once per slide by the deck --

    def apply_header(self, meta: SlideMeta):
        if self.deck.template_mode:
            return self._apply_header_template(meta)
        left, width = col_x(1, GRID_COLS)
        if meta.category_badge:
            self.add_textbox(
                1, GRID_COLS, SPACE_2_IN, 0.28, meta.category_badge.upper(),
                size_pt=10.5, color=self.theme.accent, bold=True,
                font=self.theme.font_body, tag="category_badge",
                line_height_factor=HEADING_LINE_HEIGHT_FACTOR,
            )
        title_top = 0.4 if meta.category_badge else 0.18
        self.add_textbox(
            1, GRID_COLS, title_top, TITLE_ZONE_H_IN - title_top, meta.action_title,
            size_pt=26, color=self.theme.heading_navy, bold=True,
            font=self.theme.font_display, tag="action_title",
            line_height_factor=HEADING_LINE_HEIGHT_FACTOR,
        )
        self.add_rule(TITLE_ZONE_H_IN, color=self.theme.accent, tag="header_divider")

    def apply_footer(self, meta: SlideMeta):
        if self.deck.template_mode:
            return self._apply_footer_template(meta)
        top = SLIDE_H_IN - FOOTER_ZONE_H_IN
        line_h = 0.22  # each footer line gets a fixed, tight slot so lines never overflow the zone
        self.add_rect(1, GRID_COLS, top - 0.02, 0.01, fill=self.theme.neutral[1] if self.theme.neutral else None, line=None, tag="footer_rule")
        if meta.source:
            self.add_textbox(
                1, 8, top + 0.04, line_h, f"Source: {meta.source}",
                size_pt=8.5, color=self.theme.neutral[0] if self.theme.neutral else self.theme.text_primary,
                font=self.theme.font_body, tag="footer_source",
            )
        if meta.confidentiality_note:
            self.add_textbox(
                1, 8, top + 0.04 + line_h, line_h, meta.confidentiality_note,
                size_pt=7.5, color=self.theme.neutral[0] if self.theme.neutral else self.theme.text_primary,
                font=self.theme.font_body, tag="footer_confidentiality",
            )
        if meta.page_number is not None:
            self.add_textbox(
                12, 1, top + 0.04, line_h, str(meta.page_number),
                size_pt=9, color=self.theme.neutral[0] if self.theme.neutral else self.theme.text_primary,
                align=PP_ALIGN.RIGHT, font=self.theme.font_body, tag="footer_page_number",
            )

    # -- template mode: the title lives in the template's own title placeholder --

    def _apply_header_template(self, meta: SlideMeta):
        deck = self.deck
        z = deck.zone
        ph = self.slide.shapes.title or tm.title_placeholder(self.slide)
        text = meta.action_title
        ph.text_frame.text = text
        ph.text_frame.word_wrap = True
        size = deck.fit_title_size(ph, text)
        if size is not None:
            for r in ph.text_frame.paragraphs[0].runs:
                r.font.size = Pt(size)
        # Named like every DSL shape so qa/geometry_check.py sees the title (it keys on the name).
        ph.name = f"action_title::{len(self._elements)}"
        self._elements.append({"tag": "action_title", "left": ph.left / 914400, "top": ph.top / 914400,
                               "width": ph.width / 914400, "height": ph.height / 914400, "text": text})
        if meta.category_badge:
            badge_top = z.title_top - 0.30
            if badge_top >= 0.04:
                self.add_textbox(1, 1, badge_top, 0.28, meta.category_badge.upper(), size_pt=10.5,
                                 color=self.theme.accent, bold=True, font=self.theme.font_body,
                                 tag="category_badge", line_height_factor=HEADING_LINE_HEIGHT_FACTOR,
                                 left_in=z.title_left, width_in=z.title_width)
            else:
                deck.warn_once("badge", "category_badge skipped: the template's title starts too close to the slide top for a kicker line above it")

    def _apply_footer_template(self, meta: SlideMeta):
        deck = self.deck
        z = deck.zone
        grey = self.theme.neutral[0] if self.theme.neutral else self.theme.text_primary
        top = z.body_bottom + 0.08
        for el in deck.footer_elements():
            self.slide.shapes._spTree.append(el)
        parts = ([f"Source: {meta.source}"] if meta.source else []) + ([meta.confidentiality_note] if meta.confidentiality_note else [])
        own_number = meta.page_number is not None and not deck.template_has_slide_number
        right_reserve = 0.8 if own_number else 0.0
        if parts:
            self.add_textbox(1, 1, top, 0.24, "  |  ".join(parts), size_pt=8.5, color=grey,
                             font=self.theme.font_body, tag="footer_source",
                             left_in=z.left, width_in=z.width - right_reserve)
        if own_number:
            self.add_textbox(1, 1, top, 0.24, str(meta.page_number), size_pt=9, color=grey,
                             align=PP_ALIGN.RIGHT, font=self.theme.font_body, tag="footer_page_number",
                             left_in=z.left + z.width - 0.7, width_in=0.7)


class SlideCraftDeck:
    """A deck under construction. Two modes:

    * built-in (default): a blank 13.333 x 7.5 in deck; the header, rule and footer are drawn by
      the DSL.
    * template mode, `SlideCraftDeck(template="company.pptx")`: the template's slide size,
      masters and layouts are used. Every content slide sits on one layout (`layout=`, else
      "Title Only", "Title and Content", else the first layout with a title), the action title
      goes into that layout's real title placeholder, and the footer and slide number carry
      through. The body zone is derived from the template; see dsl/template_mode.py and
      docs/templates.md. Read `deck.body_top_in` / `deck.body_bottom_in` instead of importing
      BODY_TOP_IN / BODY_BOTTOM_IN, which stay at the built-in values.

    `theme` is a theme id or a Theme. Left out, it is "classic-navy", or, in template mode, a theme
    derived from the template's own colours and fonts (dsl/theme_derive.py).
    `footer_text` sets the template footer text on each slide (default: the text the template's
    own sample slides carry). `title_size_pt` forces the title size (default: the template's own,
    shrunk when a long title would not fit its placeholder).
    """

    def __init__(self, theme: str | Theme | None = None, template: str | Path | None = None,
                 layout: str | int | None = None, footer_text: str | None = None,
                 title_size_pt: float | None = None):
        self.template_mode = template is not None
        self._page = 0
        self._warned: set[str] = set()
        self.warnings: list[str] = []
        self.zone = None
        if not self.template_mode:
            self.theme = theme if isinstance(theme, Theme) else load_theme(theme or "classic-navy")
            set_geometry(None)
            self._geometry = None
            self.prs = Presentation()
            self.prs.slide_width = Emu(int(SLIDE_W_IN * 914400))
            self.prs.slide_height = Emu(int(SLIDE_H_IN * 914400))
            self._blank_layout = self.prs.slide_layouts[6]  # blank layout
            return
        self.template_path = Path(template)
        self.prs = tm.open_template(self.template_path)
        self._harvested = tm.harvest_and_drop_sample_slides(self.prs)
        self._footer_text = footer_text
        self._title_size_override = title_size_pt
        self.content_layout = tm.pick_layout(self.prs, tm.CONTENT_LAYOUT_PREFERENCE, override=layout)
        self.zone = tm.derive_body_zone(self.prs, self.content_layout)
        self.warnings.extend(self.zone.notes)
        self.template_has_slide_number = tm.has_slide_number_placeholder(self.content_layout)
        self._title_base_pt = title_size_pt or tm.effective_title_size_pt(self.content_layout)
        if theme is None:
            from .theme_derive import theme_from_pptx
            d = theme_from_pptx(self.template_path, "from-template", display_name=f"From {self.template_path.name}")
            theme = Theme(id="from-template", display_name=d.spec["display_name"], source="generated",
                          colors=d.spec["colors"], fonts=d.spec["fonts"], notes="derived from the template")
        self.theme = theme if isinstance(theme, Theme) else load_theme(theme)
        z = self.zone
        r = lambda v: round(v, 3)
        self._geometry = dict(
            SLIDE_W_IN=r(z.slide_w), SLIDE_H_IN=r(z.slide_h), MARGIN_IN=r(z.left), CONTENT_W_IN=r(z.width),
            TITLE_ZONE_H_IN=r(z.title_bottom), FOOTER_ZONE_H_IN=r(z.slide_h - z.body_bottom),
            BODY_TOP_IN=r(z.body_top), BODY_BOTTOM_IN=r(z.body_bottom), BODY_H_IN=r(z.body_bottom - z.body_top))
        set_geometry(self._geometry)
        # Lets scripts/check_template_deck.py run the geometry check against this deck's own zone.
        self.prs.core_properties.comments = "slidecraft-geometry " + json.dumps(self._geometry, separators=(",", ":"))

    # -- geometry the caller can read --
    @property
    def body_top_in(self) -> float:
        return self._geometry["BODY_TOP_IN"] if self._geometry else BODY_TOP_IN_DEFAULT

    @property
    def body_bottom_in(self) -> float:
        return self._geometry["BODY_BOTTOM_IN"] if self._geometry else BODY_BOTTOM_IN_DEFAULT

    @property
    def content_left_in(self) -> float:
        return self._geometry["MARGIN_IN"] if self._geometry else MARGIN_IN_DEFAULT

    @property
    def content_width_in(self) -> float:
        return self._geometry["CONTENT_W_IN"] if self._geometry else CONTENT_W_IN_DEFAULT

    def _activate(self):
        set_geometry(self._geometry)

    def warn_once(self, key: str, message: str):
        if key not in self._warned:
            self._warned.add(key)
            self.warnings.append(message)

    # -- template helpers used by SlideBuilder --
    def footer_elements(self):
        return tm.footer_shapes_for_slide(self._slide_layout_for_footer, self._harvested, self._footer_text)

    def fit_title_size(self, ph, text: str) -> float | None:
        """Size to set on the title runs: the template's own size, shrunk (never below 60%, or 14pt)
        until the text fits the placeholder by the same estimator the checker uses. None = leave
        the template's size alone because it could not be determined."""
        base = self._title_base_pt
        if not base:
            return None
        w = ph.width / 914400 - 0.2
        h = ph.height / 914400
        size = base
        floor = max(14.0, base * 0.6)
        while size > floor and estimate_text_block_height_in(text, size, w, HEADING_LINE_HEIGHT_FACTOR) > h:
            size -= 1
        if size < base:
            self.warn_once(f"title:{text[:30]}", f"title shrunk from {base:g} to {size:g} pt to fit: {text[:50]!r}")
        return size

    def _new_template_slide(self, layout):
        slide = self.prs.slides.add_slide(layout)
        self._slide_layout_for_footer = layout
        return slide

    def add_slide(self, meta: SlideMeta, layout: str | int | None = None) -> SlideBuilder:
        self._activate()
        if self.template_mode:
            lay = self.content_layout if layout is None else tm.pick_layout(self.prs, override=layout)
            slide = self._new_template_slide(lay)
            tm.strip_unused_placeholders(slide)
        else:
            slide = self.prs.slides.add_slide(self._blank_layout)
            bg = slide.background
            bg.fill.solid()
            bg.fill.fore_color.rgb = self.theme.background
        self._page += 1
        if meta.page_number is None:
            meta.page_number = self._page
        builder = SlideBuilder(slide, self.theme, self)
        builder.apply_header(meta)
        builder.apply_footer(meta)
        builder._meta = meta
        return builder

    def _new_bare_slide(self, bg_color: RGBColor) -> SlideBuilder:
        """A slide with NEITHER the standard header (badge/title/divider) NOR footer applied —
        for the deck-level composition slides (title, section divider, closing) that are a
        different genre from content slides and shouldn't carry the content-slide chrome.
        Not exposed publicly; add_title_slide/add_section_divider/add_closing_slide below are
        the real API, same reasoning as add_slide not exposing raw shape placement."""
        self._activate()
        slide = self.prs.slides.add_slide(self._blank_layout)
        bg = slide.background
        bg.fill.solid()
        bg.fill.fore_color.rgb = bg_color
        self._page += 1
        return SlideBuilder(slide, self.theme, self)

    def _template_special_slide(self, kind: str, headline: str, secondary: str | None) -> SlideBuilder:
        """Cover, section divider or closing slide on the template's own layouts: "Title Slide" (or
        any layout with a centred title) for cover and closing, "Section Header" for dividers,
        else the content layout. Headline goes in the title placeholder, `secondary` (subtitle,
        or the section number) in the subtitle/body placeholder when there is one."""
        self._activate()
        prs = self.prs
        lay = None
        prefs = tm.SECTION_LAYOUT_PREFERENCE if kind == "section" else ()
        for name in prefs + tm.COVER_LAYOUT_PREFERENCE:
            cand = tm.layout_by_name(prs, name)
            if cand is not None and tm._has_title(cand):
                lay = cand
                break
        if lay is None:
            for cand in prs.slide_layouts:
                if any(tm._ph_type(p) == tm.PP_PLACEHOLDER.CENTER_TITLE for p in cand.placeholders):
                    lay = cand
                    break
        if lay is None:
            lay = self.content_layout
            self.warn_once("nocover", "no cover/section layout found in the template; those slides use the content layout")
        slide = self._new_template_slide(lay)
        (slide.shapes.title or tm.title_placeholder(slide)).text_frame.text = headline
        sub = None
        for ph in slide.placeholders:
            t = tm._ph_type(ph)
            if ph.placeholder_format.idx != 0 and t in (tm.PP_PLACEHOLDER.SUBTITLE, tm.PP_PLACEHOLDER.BODY):
                sub = ph
                break
        if sub is not None and secondary:
            sub.text_frame.text = secondary
        elif secondary and kind == "section":
            (slide.shapes.title or tm.title_placeholder(slide)).text_frame.text = f"{secondary}  {headline}"
        elif secondary:
            self.warn_once("nosub", "the cover layout has no subtitle placeholder; subtitle text was dropped")
        keep = (tm.PP_PLACEHOLDER.TITLE, tm.PP_PLACEHOLDER.CENTER_TITLE)
        tm.strip_unused_placeholders(slide, keep_types=keep, keep_ids=(sub.placeholder_format.idx,) if sub is not None and secondary else ())
        self._page += 1
        return SlideBuilder(slide, self.theme, self)

    def add_title_slide(self, title: str, subtitle: str | None = None) -> SlideBuilder:
        """The deck's own cover: full-bleed theme.heading_navy background, a short accent
        kicker rule, the title in large background-colored (light) text, an optional
        subtitle in accent. Left-aligned, not centered — matches the content slides' own
        left-aligned title convention (the layout-grid rule) rather than introducing
        a second alignment convention just for this one slide. In template mode this is the
        template's own "Title Slide" layout instead."""
        if self.template_mode:
            return self._template_special_slide("cover", title, subtitle)
        sb = self._new_bare_slide(self.theme.heading_navy)
        rule_top = 3.0
        sb.add_rect(1, 1, rule_top, 0.045, fill=self.theme.accent, line=None, tag="title_slide_rule",
                    left_in=MARGIN_IN, width_in=0.6)
        title_top = rule_top + 0.15
        title_h = estimate_text_block_height_in(title, 40, CONTENT_W_IN, HEADING_LINE_HEIGHT_FACTOR) + 0.1
        sb.add_textbox(1, 1, title_top, title_h, title, size_pt=40, bold=True,
                        color=self.theme.background, font=self.theme.font_display, tag="title_slide_title",
                        left_in=MARGIN_IN, width_in=CONTENT_W_IN, line_height_factor=HEADING_LINE_HEIGHT_FACTOR)
        if subtitle:
            sb.add_textbox(1, 1, title_top + title_h + 0.12, 0.5, subtitle, size_pt=15,
                            color=self.theme.accent, font=self.theme.font_body, tag="title_slide_subtitle",
                            left_in=MARGIN_IN, width_in=CONTENT_W_IN)
        return sb

    def add_section_divider(self, number: str, title: str) -> SlideBuilder:
        """A between-sections marker: white background, thin accent bars top and bottom
        (a common
        consulting divider pattern), a large accent
        number, and the section title beneath it — both centered, since a divider is a full
        stop between arguments, not itself part of the left-aligned argument flow."""
        if self.template_mode:
            return self._template_special_slide("section", title, number)
        sb = self._new_bare_slide(self.theme.background)
        bar_h = 0.12
        sb.add_rect(1, GRID_COLS, 0, bar_h, fill=self.theme.accent, line=None, tag="divider_bar")
        sb.add_rect(1, GRID_COLS, SLIDE_H_IN - bar_h, bar_h, fill=self.theme.accent, line=None, tag="divider_bar")
        number_top = SLIDE_H_IN / 2 - 1.1
        sb.add_textbox(1, GRID_COLS, number_top, 0.9, number, size_pt=48, bold=True,
                        color=self.theme.accent, font=self.theme.font_display, align=PP_ALIGN.CENTER,
                        anchor=MSO_ANCHOR.MIDDLE, tag="divider_number", line_height_factor=HEADING_LINE_HEIGHT_FACTOR)
        sb.add_textbox(1, GRID_COLS, number_top + 0.95, 0.6, title, size_pt=26, bold=True,
                        color=self.theme.heading_navy, font=self.theme.font_display, align=PP_ALIGN.CENTER,
                        anchor=MSO_ANCHOR.MIDDLE, tag="divider_title", line_height_factor=HEADING_LINE_HEIGHT_FACTOR)
        return sb

    def add_closing_slide(self, headline: str, subtext: str | None = None) -> SlideBuilder:
        """The deck's own last slide: same full-bleed navy treatment as the title slide (a
        deck should visually bookend, per the header/footer-consistency convention already
        used for content slides) but centered rather than left-aligned — there's no more
        argument to align with a running flow, this is a single closing statement."""
        if self.template_mode:
            return self._template_special_slide("closing", headline, subtext)
        sb = self._new_bare_slide(self.theme.heading_navy)
        headline_h = estimate_text_block_height_in(headline, 32, CONTENT_W_IN, HEADING_LINE_HEIGHT_FACTOR) + 0.1
        headline_top = SLIDE_H_IN / 2 - headline_h / 2 - (0.35 if subtext else 0)
        sb.add_textbox(1, GRID_COLS, headline_top, headline_h, headline, size_pt=32, bold=True,
                        color=self.theme.background, font=self.theme.font_display, align=PP_ALIGN.CENTER,
                        anchor=MSO_ANCHOR.MIDDLE, tag="closing_headline", line_height_factor=HEADING_LINE_HEIGHT_FACTOR)
        if subtext:
            sb.add_textbox(1, GRID_COLS, headline_top + headline_h + 0.15, 0.5, subtext, size_pt=14,
                            color=self.theme.accent, font=self.theme.font_body, align=PP_ALIGN.CENTER,
                            anchor=MSO_ANCHOR.MIDDLE, tag="closing_subtext")
        return sb

    def save(self, path: str):
        if self.template_mode:
            # Footer placeholders copied from a sample slide can repeat a shape id; PowerPoint
            # reports that as a damaged file, LibreOffice does not.
            from .infographic_kit import make_powerpoint_safe
            make_powerpoint_safe(self.prs)
        self.prs.save(str(path))
