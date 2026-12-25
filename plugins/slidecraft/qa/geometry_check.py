#!/usr/bin/env python3
"""Deterministic, zero-AI-token QA pass over a built .pptx (stage 1 of the two-stage QA).

Runs *before* any render/vision QA. Reads shape bounding boxes back out of the saved file
(via the `tag::index` names the DSL stamps onto every shape in dsl/core.py) and checks:

  1. boundary  — any shape running off the slide edges
  2. sibling overlap — two elements with the SAME tag (e.g. two "comparison_card" rects)
     overlapping each other. Same-tag siblings are always meant to sit side by side, so any
     overlap here is a real row-layout bug, not an intentional composite (a badge number sits
     on purpose over its own badge circle, but two different tags — that's fine and not flagged).
  3. alignment  — same-tag siblings that are supposed to form a row should share the same
     `top`, within a small tolerance. Catches the "one card centered, one top-aligned" class
     of bug that was flagged repeatedly in real use.
  4. text overflow (rough) — estimated character footprint vs. box area, per textbox.
  5. dead space — the largest contiguous unused vertical band inside the body zone. Replaces
     an earlier "total ink area / slide area" ratio check that was too weak: it passed a slide
     with a 2.5in+ contiguous empty band because a couple of large boxes elsewhere satisfied
     the global ratio ("premade objects not adapted to content" review finding,
     2026-09-03) — global area is the wrong metric, a big unbroken empty band is what a human
     eye actually notices.
  6. content-vs-box slack — for each container (a card, a callout box, a stat card), how much
     of its own height is actually justified by the estimated height of the text inside it.
     Catches a primitive stamped with more height than its content needs — the same review
     finding, checked automatically instead of relying on a human noticing it in a render.

This is intentionally approximate where vision does it better (true whitespace "feel",
emphasis judgment) — that is the second, visual stage. It exists to catch the cheap,
mechanical bug classes before spending a render + vision pass on them at all.

Known blind spots (by design of the object model, not bugs to chase): a rotated shape is measured by
its UNROTATED frame (python-pptx reports left/top/width/height before rotation), so a shape rotated
by roughly 90 or 270 degrees, or a thin diagonal stroke, occupies different space than its box says.
Tags of rotated or decorative parts (e.g. cycle_arrowhead, the ring arcs) are therefore exempt from
overlap checks; text sizes are estimated, not measured (no font metrics), so wrapped line counts can
be off by one for unusual fonts.

Usage: python3 geometry_check.py path/to/deck.pptx [--slide N] [--json] [--unregistered-tags]
Exit code: 0 if clean, 1 if any FAIL-level finding.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pptx import Presentation

from dsl.core import (  # noqa: E402 — sys.path insert must happen first
    BODY_BOTTOM_IN, BODY_H_IN, BODY_LINE_HEIGHT_FACTOR, BODY_TOP_IN, HEADING_LINE_HEIGHT_FACTOR,
    SLIDE_H_IN, SLIDE_W_IN, estimate_text_block_height_in,
)

EMU_PER_IN = 914400
BOUNDARY_TOLERANCE_IN = 0.02
ALIGNMENT_TOLERANCE_IN = 0.03
OVERLAP_TOLERANCE_IN = 0.02
# How much of a contiguous body-zone band can go unused before it's a real finding, vs. normal
# breathing room between rows.
MAX_DEAD_BAND_IN = 1.0  # spacing limits are starting values from a few slides: they warn, never fail
# Trailing space (after the last content, before the body zone's bottom edge) gets a much more
# generous, WARN-only threshold than an internal gap — see check_dead_space's docstring.
MAX_TAIL_GAP_IN = 2.0
# The gap between the last non-banner content and a bottom-anchored closing banner is allowed to
# be bigger than a normal internal gap (MAX_DEAD_BAND_IN) — that's the deliberate "breathing room
# before a closing statement" effect — but it still needs a ceiling. Originally calibrated
# (2026-09-03) from just two data points: 0.65-0.68in read right in review, 1.83in was a real
# defect — 1.0 was a placeholder cap sitting somewhere in the unexamined space between them, not
# itself measured against a real slide. Revised (2026-09-05) after a case-comp-density dogfood
# test bracketed that space further: a 4-content-row execution slide at 1.13in, verified by
# actually rendering and looking (not just trusting the number), read as normal, appropriately
# dense, professional breathing room — not as thin or unfinished. Per a second-opinion review of
# that exact judgment call: chasing the threshold down to under 1.0in at that point would have
# meant distorting real content (padding a sentence hoping it wraps to a second line) purely to
# satisfy the number, which is optimizing for the check instead of the thing the check exists to
# protect. Moved the cap to sit just above this new, more precise data point instead.
MAX_PRE_BANNER_GAP_IN = 1.2
# A container is flagged when its actual content needs less than this fraction of the height
# it was given — generous on purpose (padding is legitimate; a mostly-empty box is not).
MIN_CONTENT_FILL_RATIO = 0.45


@dataclass
class Box:
    tag: str
    left: float
    top: float
    width: float
    height: float
    text: str | None
    font_pt: float | None = None
    # One (text, size_pt, line_height_factor | None, space_before_pt, space_after_pt) per
    # non-empty paragraph, read back from the shape's own XML. None factor = the paragraph has no
    # explicit line spacing (single spacing). Empty list = no text or not a text shape.
    paras: tuple = ()

    @property
    def right(self) -> float:
        return self.left + self.width

    @property
    def bottom(self) -> float:
        return self.top + self.height

    def overlaps(self, other: "Box", tol: float = OVERLAP_TOLERANCE_IN) -> bool:
        return not (
            self.right - tol <= other.left
            or other.right - tol <= self.left
            or self.bottom - tol <= other.top
            or other.bottom - tol <= self.top
        )


def _emu_to_in(v) -> float:
    return v / EMU_PER_IN


def _actual_font_pt(shape) -> float | None:
    """The REAL rendered font size, read back from the run's own XML, instead of guessed from
    the tag via _TAG_FONT_SIZES_PT. Added 2026-09-05 after a density="compact" test deck
    produced several text_overflow findings that turned out to be exactly the documented gap
    (2026-09-05): the tag-lookup always assumes standard-density
    sizes, so it overestimates required height for anything built at a smaller density tier —
    and would equally underestimate it at 'spacious'. Every primitive sets `run.font.size`
    explicitly (dsl/core.py add_textbox/add_bulleted_text), so this is always available for
    DSL-placed text; the tag-lookup stays only as a fallback for shapes where it isn't."""
    if not shape.has_text_frame:
        return None
    for p in shape.text_frame.paragraphs:
        for r in p.runs:
            if r.font.size is not None:
                return r.font.size.pt
    return None


def _read_paras(shape) -> tuple:
    """Per-paragraph (text, size_pt, line_height_factor, space_before_pt, space_after_pt).

    Why per paragraph and not one font size for the whole shape (the old behavior, which took the
    FIRST run's size for ALL text): a stat tile is a 28-30pt number over an 11pt label. Sizing
    the label at 28pt wrapped it to extra lines and the estimate came out ~2.4x too tall, so
    boxes that render fine were flagged (the 4 false WARNs on infographic_kit_demo, 2026-12-06).
    The size used for a paragraph is its LARGEST run (conservative for mixed-size paragraphs).
    The line-height factor is read from the paragraph's own exact (spcPts) or relative (spcPct)
    line spacing; the DSL always writes exact points, the kit writes none (single spacing)."""
    if not shape.has_text_frame:
        return ()
    out = []
    for p in shape.text_frame.paragraphs:
        text = p.text.replace("\v", "\n")
        if not text.strip():
            continue
        sizes = [r.font.size.pt for r in p.runs if r.font.size is not None]
        size = max(sizes) if sizes else None
        factor = None
        ls = p.line_spacing
        if ls is not None and size:
            if isinstance(ls, float):          # relative spacing (spcPct): multiple of single
                factor = ls * _SINGLE_SPACING_FACTOR
            else:                              # exact points (spcPts), a Length
                factor = ls.pt / size
        sb = p.space_before.pt if p.space_before is not None else 0.0
        sa = p.space_after.pt if p.space_after is not None else 0.0
        out.append((text, size, factor, sb, sa))
    return tuple(out)


def extract_boxes(slide) -> list[Box]:
    boxes = []
    for shape in slide.shapes:
        if not shape.name or "::" not in shape.name:
            continue  # not a DSL-placed shape (e.g. a manually-added one) — skip, don't guess
        tag = shape.name.split("::")[0]
        text = None
        if shape.has_text_frame:
            text = shape.text_frame.text
        try:
            boxes.append(Box(tag, _emu_to_in(shape.left), _emu_to_in(shape.top),
                              _emu_to_in(shape.width), _emu_to_in(shape.height), text,
                              _actual_font_pt(shape), _read_paras(shape)))
        except (TypeError, AttributeError):
            continue  # shape without geometry (e.g. a picture placeholder) — skip
    return boxes


def check_boundary(boxes: list[Box]) -> list[dict]:
    findings = []
    for b in boxes:
        if (b.left < -BOUNDARY_TOLERANCE_IN or b.top < -BOUNDARY_TOLERANCE_IN
                or b.right > SLIDE_W_IN + BOUNDARY_TOLERANCE_IN or b.bottom > SLIDE_H_IN + BOUNDARY_TOLERANCE_IN):
            findings.append({
                "level": "FAIL", "check": "boundary", "tag": b.tag,
                "detail": f"runs off-slide: left={b.left:.2f} top={b.top:.2f} right={b.right:.2f} bottom={b.bottom:.2f} (slide is {SLIDE_W_IN}x{SLIDE_H_IN}in)",
            })
    return findings


def check_sibling_overlap(boxes: list[Box]) -> list[dict]:
    findings = []
    by_tag: dict[str, list[Box]] = {}
    for b in boxes:
        by_tag.setdefault(b.tag, []).append(b)
    for tag, group in by_tag.items():
        if tag in _OVERLAP_EXEMPT_TAGS:
            continue
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                if group[i].overlaps(group[j]):
                    findings.append({
                        "level": "FAIL", "check": "sibling_overlap", "tag": tag,
                        "detail": f"two '{tag}' elements overlap — a row-layout math bug (span/left computed wrong)",
                    })
    return findings


# The outer bounding shape of each primitive instance — a card, a callout box, a stat bar,
# a table, a banner. Two DIFFERENT primitive instances should never legitimately overlap
# (unlike a label sitting inside its own container, which is same-primitive-internal and
# intentional). This is what actually caught the real bug in the first demo build: a
# comparison_card and a stat_bar placed by mistake on overlapping columns — same-tag-only
# sibling overlap checking above missed it because they're different tags.
_PRIMITIVE_BOUNDARY_TAGS = (
    "comparison_card", "process_card", "matrix_quadrant", "stat_bar", "callout_box",
    "table", "footer_banner", "chart", "quote_box", "phase_card", "funnel_stage",
    # dsl/dense_primitives.py (2026-09-05): "panel_subbox" is a real bordered container, same
    # as comparison_card/process_card — content_fill/container_overflow should hold it to the
    # same standard. "posmatrix_box" is the positioning matrix's own invisible full-bounds
    # rect (see that module) — a container purely for dead-space/overflow bookkeeping, not a
    # visible card, but it needs the same membership to get that bookkeeping at all.
    "panel_subbox", "posmatrix_box",
    # dsl/infographic_kit.py composites (2026-12-06). Only the two parts that are real bounded
    # containers: a cycle quadrant's card (headline + body sit inside it) and a pyramid tier (the
    # trapezoid's bounding rect; its name label sits inside it). Everything else in those
    # composites is a child, a decorative piece or a text box with no container role.
    "cycle_card", "pyramid_tier",
)


def check_cross_primitive_overlap(boxes: list[Box]) -> list[dict]:
    findings = []
    placed = [b for b in boxes if b.tag in _PRIMITIVE_BOUNDARY_TAGS]
    for i in range(len(placed)):
        for j in range(i + 1, len(placed)):
            a, b = placed[i], placed[j]
            if a.tag != b.tag and a.overlaps(b):
                findings.append({
                    "level": "FAIL", "check": "cross_primitive_overlap", "tag": f"{a.tag}+{b.tag}",
                    "detail": f"a '{a.tag}' and a '{b.tag}' occupy overlapping space — two different primitives were placed on the same columns/rows by mistake",
                })
    return findings


def check_body_zone_boundary(boxes: list[Box]) -> list[dict]:
    """Content placed by the deck-building code must stay above BODY_BOTTOM_IN — that boundary
    exists specifically to reserve room for the page footer below it. check_boundary alone
    doesn't protect this: it only checks against the full slide height, so a body-zone element
    can run well past BODY_BOTTOM_IN and even collide with the actual footer text without ever
    tripping it. Caught for real during the calibration pass (2026-09-03): a bottom-anchored
    closing banner's "anchor or follow content" logic never capped the follow-content case, so
    when content ran longer than expected the banner landed on top of the page footer's source
    line — a real, visible overlap that neither check_boundary nor check_cross_primitive_overlap
    (footer_source isn't a tracked "primitive boundary" tag) would have caught."""
    findings = []
    for b in boxes:
        if b.tag in _PRIMITIVE_BOUNDARY_TAGS and b.bottom > BODY_BOTTOM_IN + BOUNDARY_TOLERANCE_IN:
            findings.append({
                "level": "FAIL", "check": "body_zone_boundary", "tag": b.tag,
                "detail": f"extends to {b.bottom:.2f}in, past the body zone's bottom edge ({BODY_BOTTOM_IN:.2f}in) reserved for the page footer — content ran longer than the layout has room for; shorten it or split across slides",
            })
    return findings


# Standing rule (established on a real deck, restated in review 2026-09-04):
# no em dashes anywhere in slide text — ever, not a style call to leave to the author's memory.
# Checked as an em dash character, its HTML entity form, and a raw "--" (in case any future
# text pipeline auto-converts double hyphens the way smart-typography tools commonly do).
_EM_DASH_PATTERNS = ("—", "&mdash;", "&#8212;", "--")


def check_no_em_dash(boxes: list[Box]) -> list[dict]:
    findings = []
    for b in boxes:
        if not b.text:
            continue
        if any(p in b.text for p in _EM_DASH_PATTERNS):
            findings.append({
                "level": "FAIL", "check": "no_em_dash", "tag": b.tag,
                "detail": f"text contains an em dash (or '--'): {b.text!r} — standing rule is zero em dashes in slide text; rewrite with a period, comma, or parentheses instead",
            })
    return findings


_ROW_CLUSTER_GAP_IN = 0.5  # a top-value jump bigger than this starts a new row (e.g. a 2x2's second row)

# add_gantt's per-row tags are a vertical list where EVERY row legitimately has a different
# `left` (a different start offset) AND a different `top` (a different row) — the same-`left`
# exemption added for add_agenda's vertical list doesn't help here, since gantt rows don't
# share `left` either. There's no positional signal left to distinguish "should align" from
# "shouldn't" for this specific shape, so these tags are exempted from check_alignment by
# name. Caught the same way as the agenda case: by running add_gantt and reading the output,
# not by reasoning about the check in isolation (2026-09-05).
_VERTICAL_LIST_TAGS = {
    # dsl/icons.py: icons are fit to a square box preserving aspect, so tops differ by design
    "icon",
    # dsl/charts_extra.py (2026-12-06): staircase connectors and legend rows are lists/overlays, not misaligned siblings
    "waterfall_connector", "doughnut_label", "doughnut_center_value", "doughnut_center_caption", "doughnut_legend_swatch", "doughnut_legend_name", "doughnut_legend_value",
    "gantt_bar", "gantt_label", "gantt_track",
    # add_funnel's stages are horizontally CENTERED at different widths (each stage narrower
    # than the last), so their `left` values differ slightly from the centering math alone —
    # not by enough to make them a real row, but enough to dodge the same-`left` exemption
    # add_agenda's fix relies on. Same root cause as the gantt case above: a vertical list
    # where no positional signal cleanly distinguishes it from a genuine misalignment bug.
    "funnel_stage", "funnel_label",
    # add_positioning_matrix's points (dsl/dense_primitives.py, 2026-09-05) are placed at real,
    # arbitrary (x, y) coordinates — two points legitimately land close in `top` with very
    # different `left` values all the time (that's the entire point of a scatter), which is
    # exactly the shape check_alignment's row-clustering heuristic mistakes for a misaligned
    # row. Same root cause as the gantt/funnel cases above: no positional signal here cleanly
    # distinguishes "should align" from "shouldn't."
    "posmatrix_point", "posmatrix_point_label",
    # dsl/infographic_kit.py (2026-12-06). Pyramid tiers are stacked at DIFFERENT widths (like
    # funnel_stage) and their names follow them. floating_bars rows are a vertical list whose
    # bars each start at a different `left` by definition (the waterfall steps), as do the value
    # labels that trail each bar; the row labels share one `left` and are exempt anyway.
    "pyramid_tier", "pyramid_name", "fbar_bar", "fbar_label", "fbar_value",
    # cycle_quadrants starts a card's body 0.1in higher when it is a list (more than two lines)
    # than when it is prose, on purpose, so two cards in one row can differ in body `top`.
    "cycle_body",
    # add_panel_columns' sub-panels (dsl/dense_primitives.py) stack independently within EACH
    # column, and different columns hold different panel counts and different body-text
    # lengths on purpose (a real case-comp column legitimately has 2 sub-boxes next to a
    # neighbor with 3) — so a column's 2nd/3rd panel drifts to a different `top` than its
    # neighbor's, with no shared row intended. Caught for real running a combined dense-slide
    # test (2026-09-05): 3 columns with 2/3/2 panels each
    # produced a WARN on every later row, the same false-positive class as the funnel/gantt
    # cases above, for the same underlying reason (no positional signal here distinguishes
    # "should align" from "shouldn't").
    "panel_subbox", "panel_subbox_label", "panel_subbox_body",
}

# Same reasoning as _VERTICAL_LIST_TAGS above, but for check_sibling_overlap instead of
# check_alignment: every OTHER same-tag group in this DSL is a row or list where two siblings
# overlapping always means a real row-math bug. Positioning-matrix points are the one
# exception — they're placed at real, arbitrary coordinates, and two data points landing close
# together (even overlapping) is legitimate content, not a layout defect.
_OVERLAP_EXEMPT_TAGS = {
    # dsl/icons.py: the glyph sits inside its badge circle on purpose
    "badge_glyph", "icon",
    # dsl/charts_extra.py: dashed connectors and the base-case marker sit over the chart on purpose
    "waterfall_connector", "diverging_marker",
    "posmatrix_point", "posmatrix_point_label",
    # dsl/infographic_kit.py (2026-12-06): decorative parts that overlap their neighbours or
    # their own siblings ON PURPOSE. The four cycle ring arcs all share the one full-circle
    # bounding box (an arc's bbox is the whole circle, not the visible stroke), the arrowheads
    # are small rotated triangles (see the rotation note in the module docstring), and the
    # leaders / dashed connectors / axis lines are zero-width or diagonal strokes whose bboxes
    # cross other parts. glyph_part is the pictogram pieces drawn on top of each other (roof over
    # house body over door), process_arc_dashed_arc is a half circle whose box encloses its badge.
    "cycle_ring_arc", "cycle_arrowhead", "cycle_leader",
    "pyramid_leader", "fbar_link", "fbar_break", "fbar_axis",
    "process_arc_dashed_arc", "glyph_part",
}

_CONTENT_FILL_EXEMPT_TAGS = {
    # native chart frames hold their content internally; overlay text boxes are not their 'content'
    "chart",
    "funnel_stage",
    # dsl/infographic_kit.py (2026-12-06): a cycle card's size is set by the symmetric four-card
    # layout around the ring, and a pyramid tier's height by how many detail rows it carries
    # (n * row_h), not by the text in them. Same reasoning as funnel_stage: holding them to a
    # text-fill ratio would push someone to break the symmetry or the row alignment.
    "cycle_card", "pyramid_tier",
    # posmatrix_box (dsl/dense_primitives.py): a scatter's "fill" is defined by point count and
    # spread, not text density — the box is deliberately mostly whitespace by design, the same
    # way a funnel bar's height is a band-thickness choice independent of its short label.
    "posmatrix_box",
}


def check_alignment(boxes: list[Box]) -> list[dict]:
    """Same-tag siblings that are close in `top` (within one row) should match exactly.
    Siblings are first clustered by `top` proximity so a legitimately multi-row layout (a 2x2
    matrix's second row) isn't compared against the first row — that produced a false positive
    during the v1 build (every matrix_quadrant flagged against every other one, including
    across rows that are supposed to differ).

    A `top`-proximity cluster is only actually a ROW if its members also differ in `left` —
    genuine horizontal siblings are spread across x by definition. Without this, a vertical
    LIST of same-tag siblings (e.g. add_agenda's numbered rows, each ~0.4in apart — well under
    _ROW_CLUSTER_GAP_IN) gets clustered as if it were one row and flagged for the differing
    `top` values that are the entire point of a list. Caught by actually running the new
    add_agenda primitive, not by reasoning about the check in isolation (2026-09-05)."""
    findings = []
    by_tag: dict[str, list[Box]] = {}
    for b in boxes:
        by_tag.setdefault(b.tag, []).append(b)
    for tag, group in by_tag.items():
        if len(group) < 2 or tag in _VERTICAL_LIST_TAGS:
            continue
        ordered = sorted(group, key=lambda b: b.top)
        clusters: list[list[Box]] = [[ordered[0]]]
        for b in ordered[1:]:
            if b.top - clusters[-1][-1].top > _ROW_CLUSTER_GAP_IN:
                clusters.append([b])
            else:
                clusters[-1].append(b)
        for cluster in clusters:
            if len(cluster) < 2:
                continue
            lefts = [b.left for b in cluster]
            if max(lefts) - min(lefts) <= ALIGNMENT_TOLERANCE_IN:
                continue  # same x position -> a vertical list, not a row; differing top is correct
            tops = [b.top for b in cluster]
            if max(tops) - min(tops) > ALIGNMENT_TOLERANCE_IN:
                findings.append({
                    "level": "WARN", "check": "alignment", "tag": tag,
                    "detail": f"{len(cluster)} '{tag}' siblings in the same row have inconsistent top values ({min(tops):.2f}..{max(tops):.2f}in) — check vertical anchor/content-length handling",
                })
    return findings


# Exact font sizes as used by dsl/core.py and dsl/primitives.py, keyed by tag. Deliberately a
# maintained lookup rather than a substring guess (e.g. "title" would wrongly match both the
# 26pt action_title AND the 12pt comparison_card_title) — a stale entry here after a DSL font
# size change is a real gotcha to watch for, not a hypothetical one (caught during v1 build).
_TAG_FONT_SIZES_PT = {
    "action_title": 26, "category_badge": 10.5,
    "comparison_card_title": 12, "comparison_card_body": 10,
    "process_title": 11, "process_body": 9.5, "process_badge_num": 13,
    "matrix_quadrant_title": 11.5, "matrix_quadrant_body": 9.5,
    "stat_value": 26, "stat_label": 9.5, "stat_caption": 8.5,
    "callout_label": 10.5, "callout_body": 10.5,
    "footer_banner_text": 11, "footer_source": 8.5, "footer_confidentiality": 7.5, "footer_page_number": 9,
    # Added 2026-09-05 alongside add_agenda / add_timeline / add_gantt / add_funnel /
    # add_quote / add_phase_plan / the title-divider-closing composition slides — same
    # maintained-lookup discipline as the rest of this dict, not a substring guess.
    "agenda_item": 13, "agenda_badge_num": 9.75,
    "timeline_label": 10.5, "timeline_body": 9,
    "gantt_label": 9.5,
    "funnel_label": 11,
    "quote_text": 15, "quote_attribution": 10,
    "phase_badge_text": 11, "phase_body": 9.5,
    "title_slide_title": 40, "title_slide_subtitle": 15,
    "divider_number": 48, "divider_title": 26,
    "closing_headline": 32, "closing_subtext": 14,
}
_DEFAULT_FONT_SIZE_PT = 10.5

# Tags rendered with HEADING_LINE_HEIGHT_FACTOR at render time (dsl/primitives.py,
# dsl/core.py apply_header) — must match here too, or this checker's estimate silently
# disagrees with the real render (the same "two estimators drift apart" bug class already
# hit once between the DSL and an earlier version of this checker; calibration pass, 2026-09-03).
# Membership here was verified against each add_textbox call's actual line_height_factor
# argument (2026-09-05), not assumed from which tags "look like" headings — e.g. agenda_item
# is bold + the display font but was NOT passed HEADING_LINE_HEIGHT_FACTOR at the call site,
# so it correctly stays out of this set.
_HEADING_TAGS = {
    "action_title", "category_badge", "comparison_card_title", "process_title",
    "process_badge_num", "matrix_quadrant_title", "stat_value",
    "agenda_badge_num", "timeline_label", "funnel_label", "quote_text", "phase_badge_text",
    "title_slide_title", "divider_number", "divider_title", "closing_headline",
    # dsl/dense_primitives.py (2026-09-05) — verified against each call's actual
    # line_height_factor argument, same discipline as the rest of this set. Missing this
    # membership on the first pass produced real text_overflow false positives: the checker
    # defaulted these to BODY_LINE_HEIGHT_FACTOR (1.35) while the DSL actually rendered them at
    # HEADING_LINE_HEIGHT_FACTOR (1.2), so the checker expected a taller box than the primitive
    # ever gives them — caught by actually running the checker against a real build, not by
    # reasoning about the two files in isolation.
    "panel_column_title", "panel_subbox_label",
    "posmatrix_point_label", "posmatrix_x_label", "posmatrix_y_label",
}


# Line height of text with NO explicit line spacing (every infographic_kit shape; PowerPoint
# "single"). Arial and similar render ~1.15-1.2x the font size per line. The old fallback was the
# DSL's body factor (1.35), which overestimated every kit text box by ~12%.
_SINGLE_SPACING_FACTOR = 1.2


def _line_height_for(tag: str) -> float:
    """Fallback line-height factor, used only for a paragraph that carries no line spacing of
    its own. DSL shapes always carry exact spacing (read back by _read_paras), so in practice
    this applies to kit and hand-made shapes: single spacing, whatever the tag."""
    return HEADING_LINE_HEIGHT_FACTOR if tag in _HEADING_TAGS else _SINGLE_SPACING_FACTOR


def estimated_text_height_in(b: Box) -> float:
    """Estimated height of all the text in a box: per paragraph, at that paragraph's own size,
    line spacing, summed. Uses dsl.core.estimate_text_block_height_in for the wrapping math, so
    the DSL and this checker still share one estimator. Two things are deliberately NOT added,
    because the DSL's own sizing estimator ignores them too and adding them here would make the
    checker disagree with the code that sized the box (borderline false WARNs on boxes the DSL
    sized itself, measured 2026-12-06 on two dense test decks): paragraph
    space_before/space_after (absorbed by LINE_HEIGHT_SAFETY_MARGIN) and the text insets (a few
    hundredths of an inch of width)."""
    if not b.text:
        return 0.0
    width = b.width
    if not b.paras:  # shape whose paragraphs could not be read: old whole-shape estimate
        size = b.font_pt if b.font_pt is not None else _TAG_FONT_SIZES_PT.get(b.tag, _DEFAULT_FONT_SIZE_PT)
        return estimate_text_block_height_in(b.text, size, width, _line_height_for(b.tag))
    total = 0.0
    for text, size, factor, _sb, _sa in b.paras:
        if size is None:
            size = b.font_pt if b.font_pt is not None else _TAG_FONT_SIZES_PT.get(b.tag, _DEFAULT_FONT_SIZE_PT)
        if factor is None:
            factor = _line_height_for(b.tag)
        total += estimate_text_block_height_in(text, size, width, factor)
    return total


def check_text_overflow(boxes: list[Box]) -> list[dict]:
    """Uses the SAME estimator the DSL itself uses to size things (dsl.core.
    estimate_text_block_height_in) rather than a second, independently-maintained formula —
    two estimators that can silently disagree was a real bug caught during the v1 build."""
    findings = []
    for b in boxes:
        if not b.text:
            continue
        needed_h = estimated_text_height_in(b)
        # No extra tolerance here — estimate_text_block_height_in already bakes in a safety
        # margin (dsl/core.py LINE_HEIGHT_SAFETY_MARGIN), so stacking another one on top would
        # just make this check less sensitive for no reason.
        if needed_h > b.height:
            findings.append({
                "level": "WARN", "check": "text_overflow", "tag": b.tag,
                "detail": f"text needs an estimated {needed_h:.2f}in but the box is only {b.height:.2f}in tall (width {b.width:.2f}in) — likely wraps/clips",
            })
    return findings


_CONTAINER_TAG_HINTS = ("card", "box", "banner", "quadrant", "bar", "rect", "table", "chart",
                        "funnel", "timeline")
# add_agenda's tags (agenda_item, agenda_badge_num, agenda_rule) deliberately DON'T match any
# hint above, so check_dead_space/check_pre_banner_gap never fire on an agenda slide. Decided,
# not an oversight: a short agenda list with blank space below it is normal — unlike a thin
# argument slide, it doesn't signal missing evidence, so policing it the same way would just
# be noise. Caught while validating add_agenda in the real demo (2026-09-05): the omission
# was originally accidental (agenda's tags just didn't happen to match), so recording the
# reasoning here now that it's been noticed, per this file's own repeated lesson about
# narrowing a check on purpose vs. by accident.


def check_dead_space(boxes: list[Box]) -> list[dict]:
    """Finds the largest contiguous unused vertical band inside the body zone. Deliberately a
    DIFFERENT metric from a global ink-area ratio (see module docstring #5) — a slide can have
    a perfectly reasonable total area covered while still having one glaring empty band a
    human eye would flag immediately.

    INTERNAL gaps (between two content elements) and the TRAILING gap (after the last element,
    before the body zone's own bottom edge) are checked separately, at different severities —
    a fix that conflated them (2026-09-04) pushed toward padding content or stretching elements
    just to satisfy the metric, which a user and a second review both correctly called out: a
    void BETWEEN elements is very likely a real layout bug (something floating disconnected
    from its neighbors), but empty space AFTER the last element and before a closing banner is
    often just where a legitimately shorter argument ends — normal, not a defect.

    `footer_banner` is deliberately excluded from the INTERNAL-gap set: it's meant to be
    bottom-anchored at a position consistent across the deck (design-system convention), so the
    gap between it and the content above it varies legitimately with content length — that's
    the same "trailing space" case, not a positioning bug, even though geometrically it sits
    between two elements. Only got this right on the second pass: an earlier version flagged
    that gap as an internal-gap FAIL, which is what pushed the banner's own positioning logic
    to stop bottom-anchoring at all — fixing the wrong side of the problem.
    """
    all_content = [b for b in boxes if any(h in b.tag for h in _CONTAINER_TAG_HINTS) and not b.tag.endswith("_rule")]
    if not all_content:
        return []
    internal_content = [b for b in all_content if "banner" not in b.tag]  # excludes footer_banner
                                                                            # AND footer_banner_text
                                                                            # (its own separate tag,
                                                                            # missed on the first pass)

    def _merge(items):
        spans = sorted((max(BODY_TOP_IN, b.top), min(BODY_BOTTOM_IN, b.bottom)) for b in items if b.bottom > BODY_TOP_IN and b.top < BODY_BOTTOM_IN)
        merged: list[list[float]] = []
        for s, e in spans:
            if merged and s <= merged[-1][1] + 0.05:
                merged[-1][1] = max(merged[-1][1], e)
            else:
                merged.append([s, e])
        return merged

    findings = []

    # Internal gaps: among everything EXCEPT the closing banner, which is allowed to float.
    cursor = BODY_TOP_IN
    biggest_internal_gap = 0.0
    biggest_internal_gap_at = cursor
    for s, e in _merge(internal_content):
        gap = s - cursor
        if gap > biggest_internal_gap:
            biggest_internal_gap, biggest_internal_gap_at = gap, cursor
        cursor = max(cursor, e)
    if biggest_internal_gap > MAX_DEAD_BAND_IN:
        findings.append({
            "level": "WARN", "check": "dead_space", "tag": "-",
            "detail": f"a {biggest_internal_gap:.2f}in unused vertical band starting at {biggest_internal_gap_at:.2f}in ({biggest_internal_gap / BODY_H_IN:.0%} of the body zone), BETWEEN two content elements — likely a positioning bug, not intentional spacing",
        })

    # Trailing gap: after EVERYTHING including the banner, to the body zone's bottom edge —
    # this is what actually catches "the slide stopped early and left dead space at the very
    # bottom," regardless of where the banner itself landed.
    cursor_all = BODY_TOP_IN
    for s, e in _merge(all_content):
        cursor_all = max(cursor_all, e)
    tail_gap = BODY_BOTTOM_IN - cursor_all
    if tail_gap > MAX_TAIL_GAP_IN:
        findings.append({
            "level": "WARN", "check": "trailing_space", "tag": "-",
            "detail": f"{tail_gap:.2f}in of empty space after the last content element ({tail_gap / BODY_H_IN:.0%} of the body zone) — check this is a deliberate stopping point for the argument, not padding-worthy thinness",
        })
    return findings


def check_pre_banner_gap(boxes: list[Box]) -> list[dict]:
    """The gap between the last non-banner content and the closing banner has NO check today,
    at any size — a real blind spot, not a threshold that was merely too loose. Walk through why:
    check_dead_space's internal-gap pass explicitly excludes anything with "banner" in its tag
    (by design — a bottom-anchored banner is meant to float above content of varying length, see
    that function's docstring), so this gap never enters that calculation. And its trailing-gap
    pass measures from the LAST content element's bottom, banner included — which is always
    exactly BODY_BOTTOM_IN once the banner is bottom-anchored, so that gap reads as ~0 no matter
    how much empty space sits above the banner. Two checks, each correctly scoped to the problem
    it was built for, leave exactly this one case uncovered.

    Caught for real on 2026-09-03: a two-column redesign left one slide's content ending at
    4.72in while its sibling slides' content ran to 5.87-5.90in, banner pinned at the same
    6.55in on all three — a 1.83in gap, ~2.7x the 0.65-0.68in that read as intentional breathing
    room on the other two, and geometry check: clean the entire time. Only found by rendering and
    measuring by hand. This check closes that gap (no pun intended): it isolates specifically the
    span between the last non-banner content and the banner's own top, and caps it independently
    of both existing checks — generous enough to allow real breathing room, tight enough to catch
    a slide that's simply thinner on content than its neighbors."""
    banners = [b for b in boxes if b.tag == "footer_banner"]
    if not banners:
        return []
    banner = banners[0]
    internal_content = [b for b in boxes
                         if any(h in b.tag for h in _CONTAINER_TAG_HINTS)
                         and not b.tag.endswith("_rule") and "banner" not in b.tag
                         and b.bottom <= banner.top + BOUNDARY_TOLERANCE_IN]
    if not internal_content:
        return []
    content_bottom = max(b.bottom for b in internal_content)
    gap = banner.top - content_bottom
    if gap > MAX_PRE_BANNER_GAP_IN:
        return [{
            "level": "WARN", "check": "pre_banner_gap", "tag": "footer_banner",
            "detail": f"{gap:.2f}in of empty space between the last content ({content_bottom:.2f}in) and the closing banner ({banner.top:.2f}in) — likely means this slide has less supporting content than its neighbors, not that the spacing is wrong; add scoped content or reconsider what belongs on this slide",
        }]
    return []


def check_container_overflow(boxes: list[Box]) -> list[dict]:
    """A primitive's own internal content (its label/value/caption/body text) must not extend
    past that SAME primitive instance's own outer container bottom edge. Different from
    check_boundary (off-SLIDE-edge) and check_cross_primitive_overlap (two DIFFERENT
    primitives overlapping) — and NOT caught by check_content_fill either, despite that check
    also doing bounding-box containment: check_content_fill's containment test requires the
    inner box to be FULLY inside the container to count it at all, so an element that overflows
    past the bottom is simply excluded from that check's "inside" set rather than flagged as a
    violation — the exact failure mode this check exists to close.

    Caught in the wild, 2026-09-05: `add_stat_callout(..., height_in=X)` was called with X
    taken from a NEIGHBORING primitive's already-computed height, without checking whether the
    stat's own label+caption actually fit in X — they didn't, and the caption rendered past the
    bordered box's visible bottom edge. Exactly the mistake `add_stat_callout`'s own docstring
    warns a caller to avoid when overriding `height_in`, and exactly what `estimate_*_height()`
    exists to prevent — still made, because nothing checked for it after the fact.

    Matching "which internal box belongs to which container instance" without a per-shape ID
    is done by horizontal containment (same left/right span) plus the child STARTING inside
    the container's own vertical span (`top` between the container's top and bottom) — not
    "starting somewhere after it ended," which was this check's first, badly broken version:
    it treated ANY later element sharing a horizontal span with a full-width container (e.g.
    every footer element vs. a full-width callout_box far above it) as if it belonged to that
    container, producing FAILs on completely unrelated, correctly-positioned content. Only
    something that visually begins inside the box and then extends past its bottom is actual
    overflow; something that starts after the box has already ended is just a separate,
    later element — never a symptom of this bug, however close by."""
    containers = [b for b in boxes if b.tag in _PRIMITIVE_BOUNDARY_TAGS]
    findings = []
    for c in containers:
        candidates = [
            b for b in boxes
            if b.text and b is not c and b.tag not in _PRIMITIVE_BOUNDARY_TAGS
            and b.left >= c.left - 0.03 and b.right <= c.right + 0.03
            and c.top - 0.03 <= b.top < c.bottom - BOUNDARY_TOLERANCE_IN
        ]
        for b in candidates:
            if b.bottom > c.bottom + BOUNDARY_TOLERANCE_IN:
                findings.append({
                    "level": "FAIL", "check": "container_overflow", "tag": c.tag,
                    "detail": f"internal content ('{b.tag}') extends to {b.bottom:.2f}in, past this {c.tag}'s own bottom edge ({c.bottom:.2f}in) by {b.bottom - c.bottom:.2f}in — likely a height_in override forced smaller than the primitive's actual content need; use its estimate_*_height() first",
                })
    return findings


def check_content_fill(boxes: list[Box]) -> list[dict]:
    """For each container, sums the estimated content height of text boxes actually inside it
    (by bounding-box containment) and flags containers where that content justifies well under
    half the box's own height — a primitive stamped with more room than its content needs.

    `_CONTENT_FILL_EXEMPT_TAGS` (funnel_stage) is a deliberate exception to that rule, not an
    oversight: a funnel bar's height is a visual-weight/band-thickness choice — like
    footer_banner's or stat_bar's — completely independent of its one short centered label, the
    same way a stat_bar's height is set by the number's font size, not vice versa. Applying a
    text-fit expectation to it would eventually pressure someone into shrinking the bar until
    it reads as a thin sliver, purely to satisfy this check rather than the actual design."""
    containers = [b for b in boxes if b.tag in _PRIMITIVE_BOUNDARY_TAGS and b.tag not in _CONTENT_FILL_EXEMPT_TAGS]
    findings = []
    for c in containers:
        inside_text = [
            b for b in boxes
            if b.text and b is not c
            and b.left >= c.left - 0.03 and b.right <= c.right + 0.03
            and b.top >= c.top - 0.03 and b.bottom <= c.bottom + 0.03
        ]
        if not inside_text:
            continue
        needed = sum(estimated_text_height_in(b) for b in inside_text)
        fill_ratio = needed / c.height if c.height else 1.0
        if fill_ratio < MIN_CONTENT_FILL_RATIO:
            findings.append({
                "level": "WARN", "check": "content_fill", "tag": c.tag,
                "detail": f"content only justifies ~{fill_ratio:.0%} of this {c.height:.2f}in box's height — likely stamped with a fixed/leftover size rather than sized to what it holds",
            })
    return findings


def _is_standard_content_slide(boxes: list[Box]) -> bool:
    """The BODY_TOP_IN..BODY_BOTTOM_IN band, and every check built on top of it (dead space,
    the pre-banner gap), is a convention of the standard content-slide header/footer
    (SlideCraftDeck.add_slide) — it doesn't apply to the deck-level composition slides
    (add_title_slide/add_section_divider/add_closing_slide, added 2026-09-05) that skip that
    header/footer on purpose and compose their content around the whole slide instead. Detect
    a standard content slide by the one tag only apply_header() ever produces, rather than
    hardcoding a list of "bare slide" tags here that would silently drift out of sync with
    core.py's own set of bare-slide types."""
    return any(b.tag == "action_title" for b in boxes)


# Tags that are DELIBERATELY not in any set above: the default checks (boundary, text overflow,
# em dash, same-tag overlap, alignment) are the right ones for them. Listed so that
# --unregistered-tags can tell "decided, default handling" apart from "never looked at".
_PASSIVE_TAGS = {
    # dsl/infographic_kit.py composite parts (2026-12-06)
    "process_arc_badge", "process_arc_icon", "process_arc_label", "process_arc_chevron",
    "pyramid_icon", "pyramid_accent", "pyramid_metric", "pyramid_desc",
    "cycle_card_accent", "cycle_badge", "cycle_icon", "cycle_heading", "cycle_body", "cycle_center",
    "glyph_badge",
    # Standard DSL tags (dsl/core.py, primitives.py, dense_primitives.py) that are plain rules,
    # lines, gridlines or short text with nothing container-like about them (2026-12-06).
    "header_divider", "footer_rule", "agenda_rule", "title_slide_rule", "section_intro", "phase_badge",
    "posmatrix_plot_border", "posmatrix_gridline_v", "posmatrix_gridline_h",
}


def _is_registered(tag: str) -> bool:
    return (
        tag in _PRIMITIVE_BOUNDARY_TAGS or tag in _OVERLAP_EXEMPT_TAGS or tag in _VERTICAL_LIST_TAGS
        or tag in _HEADING_TAGS or tag in _CONTENT_FILL_EXEMPT_TAGS or tag in _TAG_FONT_SIZES_PT
        or tag in _PASSIVE_TAGS or any(h in tag for h in _CONTAINER_TAG_HINTS)
    )


def find_unregistered_tags(prs) -> dict[str, list[int]]:
    """tag -> slide numbers, for every `tag::index` shape whose tag matches no known set (and no
    container hint). Such a tag still gets the generic checks but is invisible to the container,
    dead-space and font-size logic until someone registers it (or adds it to _PASSIVE_TAGS)."""
    found: dict[str, list[int]] = {}
    for i, slide in enumerate(prs.slides, start=1):
        for b in extract_boxes(slide):
            if not _is_registered(b.tag):
                found.setdefault(b.tag, [])
                if i not in found[b.tag]:
                    found[b.tag].append(i)
    return found


_LEFTOVER_RE = re.compile(r"click to (add|edit)|lorem ipsum|\bxxx+\b|\[(insert|your|add)[^\]]*\]|\bTODO\b", re.IGNORECASE)


def check_hygiene(slide) -> list[dict]:
    """Leftover template text, empty placeholders and repeated shape ids: all pass a render but
    look unfinished or make PowerPoint report the file as damaged (idea from a review of
    Anthropic's public pptx skill, 2026-12-09, rewritten here). WARN level."""
    out, seen = [], set()
    for sh in slide.shapes:
        sid = sh.shape_id
        if sid in seen:
            out.append({"level": "WARN", "check": "duplicate_shape_id", "tag": sh.name,
                        "detail": f"shape id {sid} is used twice on this slide; PowerPoint may flag the file as damaged (run make_powerpoint_safe)"})
        seen.add(sid)
        if not sh.has_text_frame:
            continue
        text = sh.text_frame.text.strip()
        if sh.is_placeholder and not text:
            out.append({"level": "WARN", "check": "empty_placeholder", "tag": sh.name,
                        "detail": "empty placeholder: shows 'Click to add text' in edit view; fill or delete it"})
        elif _LEFTOVER_RE.search(text):
            out.append({"level": "WARN", "check": "leftover_text", "tag": sh.name,
                        "detail": f"looks like leftover template or filler text: {text[:50]!r}"})
    return out


def check_slide(slide, slide_num: int) -> list[dict]:
    boxes = extract_boxes(slide)
    findings = (
        check_boundary(boxes)
        + check_sibling_overlap(boxes)
        + check_cross_primitive_overlap(boxes)
        + check_no_em_dash(boxes)
        + check_alignment(boxes)
        + check_text_overflow(boxes)
        + check_content_fill(boxes)
        + check_container_overflow(boxes)
        + check_hygiene(slide)
    )
    if _is_standard_content_slide(boxes):
        findings += check_body_zone_boundary(boxes) + check_dead_space(boxes) + check_pre_banner_gap(boxes)
    for f in findings:
        f["slide"] = slide_num
    return findings


def main():
    # Findings contain non-ASCII characters; a Windows console/pipe defaults to cp1252 or worse.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("pptx_path")
    ap.add_argument("--slide", type=int, default=None, help="1-indexed slide to check (default: all)")
    ap.add_argument("--json", action="store_true", help="emit JSON instead of text")
    ap.add_argument("--unregistered-tags", action="store_true",
                    help="list tag prefixes in the deck that match no known tag set, then exit 0 (no checks run)")
    args = ap.parse_args()

    prs = Presentation(args.pptx_path)
    if args.unregistered_tags:
        found = find_unregistered_tags(prs)
        if args.json:
            print(json.dumps(found, indent=2))
        elif not found:
            print("all tags registered")
        else:
            for tag, slides in sorted(found.items()):
                print(f"{tag}  (slides {', '.join(map(str, slides))})")
        sys.exit(0)
    all_findings = []
    for i, slide in enumerate(prs.slides, start=1):
        if args.slide is not None and i != args.slide:
            continue
        all_findings.extend(check_slide(slide, i))

    if args.json:
        print(json.dumps(all_findings, indent=2))
    else:
        if not all_findings:
            print("geometry check: clean")
        for f in all_findings:
            print(f"[{f['level']}] slide {f['slide']} {f['check']} ({f['tag']}): {f['detail']}")

    sys.exit(1 if any(f["level"] == "FAIL" for f in all_findings) else 0)


if __name__ == "__main__":
    main()
