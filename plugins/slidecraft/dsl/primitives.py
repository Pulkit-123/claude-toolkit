"""Layout primitives. These are the ~8-10 hardcoded archetypes the slides need most:
the deliberate alternative to cloning shapes out of a reference deck.
Each one only ever positions things via col_x() grid coordinates and theme tokens, never a
bare Inches()/RGBColor() literal — that's what keeps a theme swap (e.g. classic-navy -> bain-red)
free instead of a per-slide hand-edit.

Card variant convention, used across several primitives:
  "highlight" -> theme.accent fill/border, white/contrasting text (the ONE thing that matters)
  "muted"     -> theme.neutral fill, theme.text_primary text (everything else, per the
                 "highlight one thing, gray out the rest" rule in the design system)
  "negative"  -> theme.semantic_negative accent (reserved specifically for negative/exclusion
                 framing, so never reuse for anything else)

SIZING PRINCIPLE (added 2026-09-03, after a critical review caught the first version stamping
every card with an arbitrary fixed height regardless of what it actually held — half-empty
cards, a 68%-blank slide, that still passed QA because the whitespace check measured the wrong
thing): every primitive here sizes itself from its actual content by default via
estimate_text_block_height_in(). A row of siblings (comparison cards, process steps) computes
each one's own required height, then uses the MAX across the row so the row still shares a
clean bottom edge — content-driven, not a guess, and not "everyone forced to one arbitrary
number" either. `height_in` stays available as an explicit override for the rare case a
caller genuinely wants to force a specific size (e.g. to match a neighboring primitive's own
computed height in the same visual row) — but auto is the default, not the exception.
"""

from __future__ import annotations

import inspect

from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_TICK_LABEL_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

from . import core
from .core import (
    DEFAULT_DENSITY, GRID_COLS, HEADING_LINE_HEIGHT_FACTOR, SPACE_1_IN, SPACE_2_IN, SPACE_3_IN,
    SPACE_4_IN, SPACE_6_IN, SlideBuilder, _strip_style, col_x, density_factors,
    estimate_text_block_height_in, weighted_positions,
)

# Calibrated 2026-09-03 against measured output + design-system research. Was a
# bare 0.14 literal; now the same named scale unit core.py's layout constants use, and — the
# actual bug this calibration pass caught — now genuinely APPLIED as a horizontal text inset
# everywhere a title/body sits inside a card, not just used for vertical position and width-
# estimation math while the real textbox silently spanned the full card width. A card's text
# used to sit only ~0.05in from its left edge (the textbox's bare internal margin) regardless
# of this constant — see `_inset()` below, which is the actual fix.
CARD_INNER_PAD_IN = SPACE_2_IN


def _inset(left: float, width: float, pad: float = CARD_INNER_PAD_IN) -> tuple[float, float]:
    """The real fix for the horizontal-padding bug: every title/body textbox placed inside a
    card must call this for its left_in/width_in rather than relying on the card's own bounds
    directly, or on the textbox's bare ~0.05in default internal margin."""
    return left + pad, max(0.3, width - 2 * pad)


def _variant_colors(sb: SlideBuilder, variant: str):
    t = sb.theme
    if variant == "highlight":
        return {"fill": t.accent, "border": t.accent, "text": t.background, "label": t.background}
    if variant == "negative":
        return {"fill": t.neutral[2] if len(t.neutral) > 2 else t.background, "border": t.semantic_negative, "text": t.text_primary, "label": t.semantic_negative}
    if variant == "positive":
        return {"fill": t.neutral[2] if len(t.neutral) > 2 else t.background, "border": t.semantic_positive, "text": t.text_primary, "label": t.semantic_positive}
    return {"fill": t.neutral[2] if len(t.neutral) > 2 else t.background, "border": t.neutral[1] if len(t.neutral) > 1 else t.text_primary, "text": t.text_primary, "label": t.heading_navy}


def _body_height(sb: SlideBuilder, body, width_in: float, size_pt: float) -> float:
    if not body:
        return 0.0
    if isinstance(body, list):
        return sum(estimate_text_block_height_in(item, size_pt, width_in) for item in body) + 0.06 * (len(body) - 1)
    return estimate_text_block_height_in(body, size_pt, width_in)


def _render_body(sb: SlideBuilder, body, left_in, width_in, top, height, size_pt, color, tag):
    """left_in/width_in must already be the INSET position (see _inset()) — this never derives
    its own position from a col/span, which is exactly how the body-text-touches-the-card-edge
    bug happened (the title textbox had the same bug independently; both are fixed the same
    way now: every text placement inside a card is explicit about its inset bounds)."""
    if isinstance(body, list):
        sb.add_bulleted_text(1, 1, top, height, body, size_pt=size_pt, color=color,
                              bullet_color=color, tag=tag, left_in=left_in, width_in=width_in)
    else:
        sb.add_textbox(1, 1, top, height, body or "", size_pt=size_pt, color=color, tag=tag,
                       left_in=left_in, width_in=width_in)


def _callout_box_geometry(col_start: int, col_span: int, text: str, density: str, height_in: float | None):
    """Shared by add_callout_box and its height estimator — kept as one function so the two
    can never silently drift apart (a bug class already hit once for
    the DSL-vs-QA-checker estimators)."""
    f = density_factors(density)
    box_left, box_width = col_x(col_start, col_span)
    pad = SPACE_2_IN * f["pad"]
    label_w = 1.55
    label_body_gap = SPACE_1_IN * f["gap"]
    body_left = box_left + pad + label_w + label_body_gap
    body_width = max(0.5, box_width - pad * 2 - label_w - label_body_gap)
    font_pt = 10.5 * f["font"]
    if height_in is None:
        height_in = max(0.4, estimate_text_block_height_in(text, font_pt, body_width) + 0.22)
    return box_left, box_width, pad, label_w, body_left, body_width, font_pt, height_in


def estimate_callout_box_height(text: str, col_start: int = 1, col_span: int = GRID_COLS, density: str = DEFAULT_DENSITY) -> float:
    """Height-only, no shapes placed — for suggest_layout() to evaluate fit before committing."""
    *_, height_in = _callout_box_geometry(col_start, col_span, text, density, None)
    return height_in


def add_callout_box(sb: SlideBuilder, col_start: int, col_span: int, top_in: float, label: str, text: str,
                     height_in: float | None = None, density: str = DEFAULT_DENSITY):
    """The 'THE PROBLEM: ...' framing box — a single-sentence so-what right under the title.
    Label and body sit side by side (never overlapping) — label gets a fixed inset width,
    body takes the remainder. Height auto-sizes to the body text unless overridden.
    `density` scales padding/gap/font only (see core.DENSITY_TIERS) — it never changes which
    primitive this is or how many fields the content has; that's a different, deliberately
    separate dimension (structure/content), not this one (micro-typography)."""
    box_left, box_width, pad, label_w, body_left, body_width, font_pt, height_in = _callout_box_geometry(
        col_start, col_span, text, density, height_in)
    sb.add_rect(col_start, col_span, top_in, height_in, fill=sb.theme.neutral[2] if len(sb.theme.neutral) > 2 else None,
                line=sb.theme.neutral[1] if len(sb.theme.neutral) > 1 else sb.theme.text_primary, line_width_pt=0.75, tag="callout_box")
    sb.add_textbox(col_start, col_span, top_in, height_in, label.upper() + ":", size_pt=font_pt,
                    color=sb.theme.neutral[0] if sb.theme.neutral else sb.theme.text_primary, bold=True,
                    anchor=MSO_ANCHOR.MIDDLE, tag="callout_label", left_in=box_left + pad, width_in=label_w)
    sb.add_textbox(col_start, col_span, top_in, height_in, text, size_pt=font_pt, color=sb.theme.text_primary,
                    anchor=MSO_ANCHOR.MIDDLE, tag="callout_body", left_in=body_left, width_in=body_width)
    return height_in


def _stat_callout_geometry(col_start: int, col_span: int, label: str, caption: str | None,
                            bordered: bool, density: str, height_in: float | None):
    f = density_factors(density)
    pad = CARD_INNER_PAD_IN * f["pad"]
    col_w = col_x(col_start, col_span)[1]
    bar_h = 0.58 * f["font"]
    label_pt = 9.5 * f["font"]
    caption_pt = 8.5 * f["font"]
    label_h = estimate_text_block_height_in(label, label_pt, col_w - 2 * pad) + 0.06
    caption_h = estimate_text_block_height_in(caption, caption_pt, col_w - 2 * pad) + 0.06 if caption else 0.0
    content_h = bar_h + 0.06 + label_h + (caption_h if caption else 0.0)
    if height_in is None:
        height_in = content_h + (2 * pad if bordered else 0.04)
    return pad, bar_h, label_pt, caption_pt, label_h, caption_h, height_in


def estimate_stat_callout_height(label: str, caption: str | None = None, col_start: int = 1,
                                  col_span: int = GRID_COLS, bordered: bool = False,
                                  density: str = DEFAULT_DENSITY) -> float:
    *_, height_in = _stat_callout_geometry(col_start, col_span, label, caption, bordered, density, None)
    return height_in


def add_stat_callout(sb: SlideBuilder, col_start: int, col_span: int, top_in: float,
                      value: str, label: str, caption: str | None = None, emphasis: bool = True,
                      bordered: bool = False, height_in: float | None = None, density: str = DEFAULT_DENSITY):
    """Big number + label (+ optional small caption) — the 'number is the point' pattern.
    Pass `bordered=True` to wrap it in a card matching add_comparison_cards' treatment, so it
    reads as a peer of neighboring cards in the same row instead of a floating, orphaned bar
    (the review finding that prompted this option). Height auto-sizes to its content."""
    variant = "highlight" if emphasis else "muted"
    colors = _variant_colors(sb, variant)
    pad, bar_h, label_pt, caption_pt, label_h, caption_h, height_in = _stat_callout_geometry(
        col_start, col_span, label, caption, bordered, density, height_in)

    y = top_in
    bar_left, bar_width = col_x(col_start, col_span)
    if bordered:
        sb.add_rect(col_start, col_span, top_in, height_in, fill=sb.theme.neutral[2] if len(sb.theme.neutral) > 2 else None,
                    line=colors["border"], rounded=True, tag="stat_card")
        y += pad
        bar_left += pad
        bar_width -= 2 * pad

    bar = sb.slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(bar_left), Inches(y), Inches(bar_width), Inches(bar_h))
    bar.fill.solid(); bar.fill.fore_color.rgb = colors["fill"]
    bar.line.fill.background(); bar.shadow.inherit = False
    _strip_style(bar)
    bar.name = f"stat_bar::{len(sb._elements)}"
    sb._elements.append({"tag": "stat_bar", "left": bar_left, "top": y, "width": bar_width, "height": bar_h})

    sb.add_textbox(col_start, col_span, y, bar_h, value, size_pt=26 * density_factors(density)["font"], color=colors["text"], bold=True,
                   anchor=MSO_ANCHOR.MIDDLE, align=PP_ALIGN.CENTER, font=sb.theme.font_display, tag="stat_value",
                   left_in=bar_left, width_in=bar_width, line_height_factor=HEADING_LINE_HEIGHT_FACTOR)
    y += bar_h + 0.06
    sb.add_textbox(col_start, col_span, y, label_h, label, size_pt=label_pt,
                   color=sb.theme.neutral[0] if sb.theme.neutral else sb.theme.text_primary, anchor=MSO_ANCHOR.TOP,
                   tag="stat_label", left_in=bar_left, width_in=bar_width)
    y += label_h
    if caption:
        sb.add_textbox(col_start, col_span, y, caption_h, caption, size_pt=caption_pt,
                       color=sb.theme.neutral[0] if sb.theme.neutral else sb.theme.text_primary, tag="stat_caption",
                       left_in=bar_left, width_in=bar_width)
    return height_in


def _comparison_cards_geometry(sb: SlideBuilder, cards: list[dict], weights: list[float] | None,
                                col_start: int, col_span: int, density: str, height_in: float | None):
    f = density_factors(density)
    n = len(cards)
    # Continuous division, NOT integer grid columns: 12 columns doesn't divide evenly by most
    # N (e.g. 5 -> 2.4/card), and the old integer-span approach dumped the rounding leftover
    # onto the first cards, producing visibly unequal widths a user caught immediately just by
    # looking (2026-09-04). weighted_positions() gives every card its exact
    # proportional share of the real available width with zero rounding artifact.
    positions = weighted_positions(col_start, col_span, n, weights)
    pad = CARD_INNER_PAD_IN * f["pad"]
    title_pt = 12 * f["font"]
    title_h = 0.32 * f["font"]
    body_pt = 10 * f["font"]
    title_gap = SPACE_1_IN * f["gap"]
    if height_in is None:
        required = []
        for i, card in enumerate(cards):
            _, inner_w = _inset(*positions[i], pad=pad)
            th = max(title_h, estimate_text_block_height_in(card["title"], title_pt, inner_w, HEADING_LINE_HEIGHT_FACTOR))
            bh = _body_height(sb, card.get("body"), inner_w, body_pt)
            required.append(pad + th + title_gap + bh + pad + SPACE_1_IN)  # +SPACE_1_IN:
            # float-rounding safety margin — this primitive never had one (unlike
            # add_process_steps/add_matrix_2x2, which do), and it took a density="compact"
            # deck to actually shrink the box enough to expose the gap as a real
            # check_text_overflow tie (2026-09-05).
        height_in = max(required) if required else 1.0
    return positions, pad, title_pt, title_h, body_pt, title_gap, height_in


def estimate_comparison_cards_height(sb: SlideBuilder, cards: list[dict], weights: list[float] | None = None,
                                      col_start: int = 1, col_span: int = GRID_COLS,
                                      density: str = DEFAULT_DENSITY) -> float:
    *_, height_in = _comparison_cards_geometry(sb, cards, weights, col_start, col_span, density, None)
    return height_in


def add_comparison_cards(sb: SlideBuilder, top_in: float, cards: list[dict],
                          weights: list[float] | None = None, col_start: int = 1, col_span: int = GRID_COLS,
                          height_in: float | None = None, density: str = DEFAULT_DENSITY):
    """A row of N cards, equal-width by default, spanning `col_span` grid columns starting at
    `col_start` (defaults to the full 12-col width). Each card: {title, body, variant}. `body`
    can be a string (wrapped prose) or a list of strings (rendered as real bullet points —
    prefer this for 2+ parallel items; see the review finding that paragraph-spacing alone
    reads as one flowing paragraph, not distinct items). 2-5 cards recommended. Pass `weights`
    to make one card visually dominant. Height auto-sizes to the tallest card's actual content
    (all cards then share that height, for a clean row) unless `height_in` overrides it —
    e.g. to force this row to match another primitive's height in the same visual row.
    Returns the height actually used."""
    positions, pad, title_pt, title_h, body_pt, title_gap, height_in = _comparison_cards_geometry(
        sb, cards, weights, col_start, col_span, density, height_in)

    for i, card in enumerate(cards):
        left, width = positions[i]
        colors = _variant_colors(sb, card.get("variant", "muted"))
        sb.add_rect(1, 1, top_in, height_in, fill=colors["fill"], line=colors["border"], rounded=True,
                    tag="comparison_card", left_in=left, width_in=width)
        inset_left, inner_w = _inset(left, width, pad=pad)
        th = max(title_h, estimate_text_block_height_in(card["title"], title_pt, inner_w, HEADING_LINE_HEIGHT_FACTOR))
        sb.add_textbox(1, 1, top_in + pad, th, card["title"], size_pt=title_pt, bold=True,
                       color=colors["label"], font=sb.theme.font_display, tag="comparison_card_title",
                       left_in=inset_left, width_in=inner_w, line_height_factor=HEADING_LINE_HEIGHT_FACTOR)
        body_top = top_in + pad + th + title_gap
        body_height = height_in - (body_top - top_in) - pad
        _render_body(sb, card.get("body"), inset_left, inner_w, body_top, body_height, body_pt, colors["text"], "comparison_card_body")
    return height_in


def _process_steps_geometry(sb: SlideBuilder, steps: list[dict], weights: list[float] | None,
                             density: str, height_in: float | None):
    f = density_factors(density)
    n = len(steps)
    # Continuous division — see add_comparison_cards' matching note; a 5-step row across the
    # 12-column grid is exactly the case that produced visibly unequal card widths before.
    positions = weighted_positions(1, GRID_COLS, n, weights)
    pad = CARD_INNER_PAD_IN * f["pad"]
    badge_d = 0.4 * f["font"]
    title_pt = 11 * f["font"]
    title_h = 0.28 * f["font"]
    body_pt = 9.5 * f["font"]
    gap = SPACE_1_IN * f["gap"]
    if height_in is None:
        required = []
        for i, step in enumerate(steps):
            _, inner_w = _inset(*positions[i], pad=pad)
            bh = _body_height(sb, step.get("body"), inner_w, body_pt)
            required.append(pad + badge_d + gap + title_h + gap + bh + pad + SPACE_1_IN)  # +SPACE_1_IN: float-rounding safety margin
        height_in = max(required) if required else 1.0
    return positions, pad, badge_d, title_pt, title_h, body_pt, gap, height_in


def estimate_process_steps_height(sb: SlideBuilder, steps: list[dict], weights: list[float] | None = None,
                                   density: str = DEFAULT_DENSITY) -> float:
    *_, height_in = _process_steps_geometry(sb, steps, weights, density, None)
    return height_in


def add_process_steps(sb: SlideBuilder, top_in: float, steps: list[dict], weights: list[float] | None = None,
                       height_in: float | None = None, density: str = DEFAULT_DENSITY):
    """Numbered rounded-rect cards in sequence (deliberately not a chevron autoshape — see
    module docstring: chevrons overflow badly with multi-word labels). Height auto-sizes to
    the tallest step's actual content unless overridden."""
    positions, pad, badge_d, title_pt, title_h, body_pt, gap, height_in = _process_steps_geometry(
        sb, steps, weights, density, height_in)

    for i, step in enumerate(steps):
        left, width = positions[i]
        sb.add_rect(1, 1, top_in, height_in, fill=sb.theme.neutral[2] if len(sb.theme.neutral) > 2 else None,
                   line=sb.theme.neutral[1] if len(sb.theme.neutral) > 1 else None, rounded=True, tag="process_card",
                   left_in=left, width_in=width)
        inset_left, inner_w = _inset(left, width, pad=pad)
        circ = sb.slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(left + pad), Inches(top_in + pad), Inches(badge_d), Inches(badge_d))
        circ.fill.solid(); circ.fill.fore_color.rgb = sb.theme.accent
        circ.line.fill.background(); circ.shadow.inherit = False
        _strip_style(circ)
        sb.add_textbox(1, 1, top_in + pad, badge_d, str(step.get("number", i + 1)), size_pt=13 * density_factors(density)["font"], bold=True,
                       color=sb.theme.background, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, tag="process_badge_num",
                       left_in=left + pad, width_in=badge_d, line_height_factor=HEADING_LINE_HEIGHT_FACTOR)
        title_top = top_in + pad + badge_d + gap
        sb.add_textbox(1, 1, title_top, title_h, step["title"], size_pt=title_pt, bold=True,
                       color=sb.theme.heading_navy, font=sb.theme.font_display, tag="process_title",
                       left_in=inset_left, width_in=inner_w, line_height_factor=HEADING_LINE_HEIGHT_FACTOR)
        body_top = title_top + title_h + gap
        body_height = height_in - (body_top - top_in) - pad
        _render_body(sb, step.get("body"), inset_left, inner_w, body_top, body_height, body_pt, sb.theme.text_primary, "process_body")
    return height_in


def add_footer_banner(sb: SlideBuilder, top_in: float, height_in: float, label: str, text: str):
    """The full-width dark 'SUCCESS MEASURE:' bar — a pattern validated on a real deck."""
    sb.add_rect(1, GRID_COLS, top_in, height_in, fill=sb.theme.heading_navy, line=None, tag="footer_banner")
    sb.add_textbox(1, GRID_COLS, top_in, height_in, f"{label.upper()}:  {text}", size_pt=11,
                   color=sb.theme.background, bold=False, anchor=MSO_ANCHOR.MIDDLE, align=PP_ALIGN.LEFT, tag="footer_banner_text")
    return height_in


def _matrix_2x2_geometry(sb: SlideBuilder, quadrants: list[dict], density: str, height_in: float | None):
    f = density_factors(density)
    pad = CARD_INNER_PAD_IN * f["pad"]
    title_pt = 11.5 * f["font"]
    title_h = 0.3 * f["font"]
    body_pt = 9.5 * f["font"]
    title_gap = SPACE_1_IN * f["gap"]
    row_gap = SPACE_3_IN * f["gap"]  # between the matrix's own two rows — same "local gutter"
                                      # weight as the grid's own column gutter, since both rows
                                      # belong to one figure
    inner_w = _inset(*col_x(1, 6), pad=pad)[1]

    def _row_height(pair):
        req = []
        for q in pair:
            th = max(title_h, estimate_text_block_height_in(q["title"], title_pt, inner_w, HEADING_LINE_HEIGHT_FACTOR))
            bh = _body_height(sb, q.get("body"), inner_w, body_pt)
            req.append(pad + th + title_gap + bh + pad + SPACE_1_IN)  # +SPACE_1_IN: float-rounding safety margin
        return max(req)

    if height_in is not None:
        row1_h = row2_h = (height_in - row_gap) / 2
    else:
        row1_h = _row_height(quadrants[0:2])
        row2_h = _row_height(quadrants[2:4])
    return pad, title_pt, title_h, body_pt, title_gap, row_gap, row1_h, row2_h


def estimate_matrix_2x2_height(sb: SlideBuilder, quadrants: list[dict], density: str = DEFAULT_DENSITY) -> float:
    *_, row_gap, row1_h, row2_h = _matrix_2x2_geometry(sb, quadrants, density, None)
    return row1_h + row_gap + row2_h


def add_matrix_2x2(sb: SlideBuilder, top_in: float, quadrants: list[dict], height_in: float | None = None,
                    density: str = DEFAULT_DENSITY):
    """quadrants: exactly 4 dicts {title, body}, order = top-left, top-right, bottom-left,
    bottom-right. Each row's height auto-sizes to its own tallest quadrant's content (top row
    and bottom row can differ — they're separate rows, not one shared height) unless
    `height_in` overrides the total."""
    assert len(quadrants) == 4, "2x2 matrix needs exactly 4 quadrants"
    pad, title_pt, title_h, body_pt, title_gap, row_gap, row1_h, row2_h = _matrix_2x2_geometry(
        sb, quadrants, density, height_in)

    positions = [(1, 6, top_in, row1_h), (7, 6, top_in, row1_h),
                 (1, 6, top_in + row1_h + row_gap, row2_h), (7, 6, top_in + row1_h + row_gap, row2_h)]
    for (col, span, y, h), q in zip(positions, quadrants):
        sb.add_rect(col, span, y, h, fill=sb.theme.neutral[2] if len(sb.theme.neutral) > 2 else None,
                   line=sb.theme.neutral[1] if len(sb.theme.neutral) > 1 else None, tag="matrix_quadrant")
        q_inset_left, q_inner_w = _inset(*col_x(col, span), pad=pad)
        th = max(title_h, estimate_text_block_height_in(q["title"], title_pt, q_inner_w, HEADING_LINE_HEIGHT_FACTOR))
        sb.add_textbox(col, span, y + pad, th, q["title"], size_pt=title_pt, bold=True,
                       color=sb.theme.heading_navy, font=sb.theme.font_display, tag="matrix_quadrant_title",
                       left_in=q_inset_left, width_in=q_inner_w, line_height_factor=HEADING_LINE_HEIGHT_FACTOR)
        body_top = y + pad + th + title_gap
        _render_body(sb, q.get("body"), q_inset_left, q_inner_w, body_top, h - (body_top - y) - pad, body_pt, sb.theme.text_primary, "matrix_quadrant_body")
    return row1_h + row_gap + row2_h


def _table_col_widths_in(total_w: float, n_cols: int, col_widths: list[float] | None) -> list[float]:
    if col_widths is None:
        return [total_w / max(1, n_cols)] * max(1, n_cols)
    if len(col_widths) != n_cols:
        raise ValueError(f"col_widths length ({len(col_widths)}) must match column count ({n_cols})")
    if any(w <= 0 for w in col_widths):
        raise ValueError("col_widths must all be positive")
    total = sum(col_widths)
    return [total_w * (w / total) for w in col_widths]


def _table_row_heights_in(headers: list[str] | None, rows: list[list[str]], col_w_in: list[float],
                          header_pt: float, body_pt: float) -> list[float]:
    min_row_h = 0.34 * (body_pt / 10.0)
    heights: list[float] = []
    all_rows = ([(headers, header_pt)] if headers is not None else []) + [(r, body_pt) for r in rows]
    for row, pt in all_rows:
        cell_est = [
            estimate_text_block_height_in(str(val), pt, max(0.01, cw - 0.15)) + 0.10
            for val, cw in zip(row, col_w_in)
        ]
        heights.append(max([min_row_h, *cell_est]))
    if headers is None:
        heights.insert(0, min_row_h)
    return heights


def _distribute_emu(items, attr: str, total_in: float, weights: list[float]) -> None:
    total_emu = Inches(total_in)
    total_w = sum(weights)
    assigned = 0
    last = len(weights) - 1
    for i, w in enumerate(weights):
        emu = (total_emu - assigned) if i == last else round(total_emu * (w / total_w))
        setattr(items[i], attr, emu)
        assigned += emu


def _table_font_sizes(f: dict, font_size_pt: float | None) -> tuple[float, float]:
    if font_size_pt is not None and font_size_pt <= 0:
        raise ValueError("font_size_pt must be positive")
    body_pt = (font_size_pt if font_size_pt is not None else 10.0) * f["font"]
    header_pt = (font_size_pt * 1.05 if font_size_pt is not None else 10.5) * f["font"]
    return header_pt, body_pt


def _style_table_cell(cell, text: str, fill_rgb, font_pt: float, text_rgb, font_name: str, bold: bool = False) -> None:
    cell.text = text
    cell.fill.solid()
    cell.fill.fore_color.rgb = fill_rgb
    for p in cell.text_frame.paragraphs:
        for r in p.runs:
            r.font.bold = bold
            r.font.size = Pt(font_pt)
            r.font.color.rgb = text_rgb
            r.font.name = font_name


def _populate_table_cells(table, sb: SlideBuilder, headers: list[str], rows: list[list[str]],
                          header_pt: float, body_pt: float) -> None:
    alt_bg = sb.theme.neutral[3] if len(sb.theme.neutral) > 3 else sb.theme.background
    for j, h in enumerate(headers):
        _style_table_cell(table.cell(0, j), h, sb.theme.heading_navy, header_pt, sb.theme.background, sb.theme.font_body, bold=True)
    for i, row in enumerate(rows, start=1):
        fill = sb.theme.background if i % 2 else alt_bg
        for j, val in enumerate(row):
            _style_table_cell(table.cell(i, j), str(val), fill, body_pt, sb.theme.text_primary, sb.theme.font_body)


def estimate_table_height(
    rows: list[list[str]],
    density: str = DEFAULT_DENSITY,
    *,
    headers: list[str] | None = None,
    col_start: int = 1,
    col_span: int = GRID_COLS,
    col_widths: list[float] | None = None,
    font_size_pt: float | None = None,
) -> float:
    f = density_factors(density)
    header_pt, body_pt = _table_font_sizes(f, font_size_pt)
    if col_widths is None and font_size_pt is None:
        return (len(rows) + 1) * 0.34 * f["font"]
    _, total_w = col_x(col_start, col_span)
    n_cols = len(headers) if headers is not None else (len(col_widths) if col_widths is not None else (len(rows[0]) if rows else 1))
    col_w_in = _table_col_widths_in(total_w, n_cols, col_widths)
    return sum(_table_row_heights_in(headers, rows, col_w_in, header_pt, body_pt))


def add_table(sb: SlideBuilder, top_in: float, headers: list[str], rows: list[list[str]], height_in: float | None = None,
              col_start: int = 1, col_span: int = GRID_COLS, density: str = DEFAULT_DENSITY,
              col_widths: list[float] | None = None, font_size_pt: float | None = None):
    """Row height defaults to a fixed, content-appropriate slot for single-line cells
    (~0.34in at the table's 10-10.5pt font) rather than an arbitrary total height divided
    evenly — a caller-guessed total was the same "stamped, not adapted" bug as the card
    primitives had. Pass `height_in` to override when cells are known to need more than one
    line. `col_start`/`col_span` let this sit in a partial-width column (e.g. paired
    underneath one card in a two-column layout) instead of always spanning the full row.
    Optional `col_widths` gives relative column weights (always normalized to sum exactly
    to the table's width); optional `font_size_pt` overrides the body font size (header
    scales by 1.05x). Both feed into the auto height estimate when provided.
    See references/design-principles.md on structure."""
    f = density_factors(density)
    header_pt, body_pt = _table_font_sizes(f, font_size_pt)
    left, width = col_x(col_start, col_span)
    row_heights: list[float] | None = None
    if col_widths is not None or font_size_pt is not None:
        col_w_in = _table_col_widths_in(width, len(headers), col_widths)
        row_heights = _table_row_heights_in(headers, rows, col_w_in, header_pt, body_pt)
        if height_in is None:
            height_in = sum(row_heights)
    elif height_in is None:
        height_in = (len(rows) + 1) * 0.34 * f["font"]
    gfx = sb.slide.shapes.add_table(len(rows) + 1, len(headers), Inches(left), Inches(top_in), Inches(width), Inches(height_in))
    if col_widths is not None:
        _distribute_emu(gfx.table.columns, "width", width, col_widths)
    if row_heights is not None:
        _distribute_emu(gfx.table.rows, "height", height_in, row_heights)
    _populate_table_cells(gfx.table, sb, headers, rows, header_pt, body_pt)
    gfx.name = f"table::{len(sb._elements)}"
    sb._elements.append({"tag": "table", "left": left, "top": top_in, "width": width, "height": height_in})
    return height_in


# Deliberately only these three — the exact set the v1 scope agreed
# to (2026-09-02): "bar/column, line, 100%-stacked-bar only. No waterfall, radar, scatter,
# bubble, dual-axis, or embedded Excel/OLE objects." A data point that needs a fancier chart
# becomes a stat-callout or a table row instead — that boundary was set deliberately to avoid
# scope creep, not an oversight to fix here.
_CHART_TYPES = {
    "bar": XL_CHART_TYPE.COLUMN_CLUSTERED,
    "line": XL_CHART_TYPE.LINE_MARKERS,
    "stacked_100": XL_CHART_TYPE.COLUMN_STACKED_100,
}

DEFAULT_CHART_HEIGHT_IN = 2.6  # unlike text-based primitives, a chart's real space need
                                # doesn't scale with its data (3 categories and 12 categories
                                # both fit a chart of the same height, just thinner bars/more
                                # crowded axis labels) — so this is a sensible constant, not a
                                # content estimate. estimate_chart_height() is honest about
                                # that: it returns this or the caller's override, nothing more.


def estimate_chart_height(height_in: float | None = None) -> float:
    return height_in if height_in is not None else DEFAULT_CHART_HEIGHT_IN


def add_chart(sb: SlideBuilder, top_in: float, chart_type: str, categories: list[str],
              series: dict[str, list[float]], height_in: float | None = None,
              col_start: int = 1, col_span: int = GRID_COLS, value_number_format: str | None = None):
    """A native PowerPoint chart (real chart XML, editable data — not a picture), themed to
    match the deck: series colors cycle through the theme's accent + neutrals rather than
    Office's default blue/orange palette, gridlines are removed (the design system's
    chart rule: "remove gridlines unless precise reading of intermediate values matters"),
    and all chart text uses the theme's body font. `chart_type` is one of "bar" (vertical
    clustered columns), "line" (line with markers), "stacked_100" (100%-stacked columns) —
    see _CHART_TYPES for why nothing else is offered. `series` is {series_name: [values...]},
    one entry for a single-series chart or several for a grouped/stacked one. Height doesn't
    auto-size to content the way text primitives do (see DEFAULT_CHART_HEIGHT_IN) — pass
    `height_in` explicitly for anything other than the default."""
    if chart_type not in _CHART_TYPES:
        raise ValueError(f"Unknown chart_type '{chart_type}'. Available: {', '.join(_CHART_TYPES)}")
    height_in = estimate_chart_height(height_in)
    left, width = col_x(col_start, col_span)

    chart_data = CategoryChartData()
    chart_data.categories = categories
    for name, values in series.items():
        chart_data.add_series(name, values)

    gfx = sb.slide.shapes.add_chart(_CHART_TYPES[chart_type], Inches(left), Inches(top_in),
                                     Inches(width), Inches(height_in), chart_data)
    chart = gfx.chart
    # PowerPoint/python-pptx auto-displays the series name as a native chart title when
    # there's exactly one series — redundant with the caption a caller places above the
    # chart via add_textbox (this primitive doesn't take its own title, matching add_table
    # and add_matrix_2x2's convention of the caller owning any heading). Caught by actually
    # rendering: the series name appeared as a second, unstyled heading nobody asked for.
    chart.has_title = False
    chart.font.name = sb.theme.font_body
    chart.font.size = Pt(9.5)
    chart.font.color.rgb = sb.theme.text_primary

    multi_series = len(series) > 1
    chart.has_legend = multi_series
    if multi_series:
        chart.legend.position = XL_LEGEND_POSITION.BOTTOM
        chart.legend.include_in_layout = False
        chart.legend.font.size = Pt(9)
        chart.legend.font.name = sb.theme.font_body
        chart.legend.font.color.rgb = sb.theme.text_primary

    # Theme-cycled series colors instead of Office's default palette — accent first (the "one
    # thing that matters" per the design system), then the theme's own neutral/secondary
    # tones, never an arbitrary rainbow.
    palette = [sb.theme.accent, sb.theme.heading_navy]
    if sb.theme.neutral:
        palette.append(sb.theme.neutral[0])
    palette.append(sb.theme.accent_secondary)
    plot = chart.plots[0]
    for i, plot_series in enumerate(plot.series):
        color = palette[i % len(palette)]
        plot_series.format.fill.solid()
        plot_series.format.fill.fore_color.rgb = color
        plot_series.format.line.fill.background()
        if chart_type == "line":
            plot_series.format.line.color.rgb = color
            plot_series.format.line.width = Pt(2)
            plot_series.marker.format.fill.solid()
            plot_series.marker.format.fill.fore_color.rgb = color

    for axis in (chart.category_axis, chart.value_axis):
        axis.has_major_gridlines = False
        axis.has_minor_gridlines = False
        axis.tick_labels.font.size = Pt(9)
        axis.tick_labels.font.name = sb.theme.font_body
        axis.tick_labels.font.color.rgb = sb.theme.neutral[0] if sb.theme.neutral else sb.theme.text_primary
        axis.format.line.color.rgb = sb.theme.neutral[1] if len(sb.theme.neutral) > 1 else sb.theme.text_primary
    if value_number_format:
        chart.value_axis.tick_labels.number_format = value_number_format
        chart.value_axis.tick_labels.number_format_is_linked = False

    gfx.name = f"chart::{len(sb._elements)}"
    sb._elements.append({"tag": "chart", "left": left, "top": top_in, "width": width, "height": height_in})
    return height_in


def _agenda_geometry(items: list[str], density: str, height_in: float | None):
    f = density_factors(density)
    row_h = 0.42 * f["gap"]
    badge_d = 0.34 * f["font"]
    n = len(items)
    if height_in is None:
        height_in = n * row_h
    return row_h, badge_d, height_in


def estimate_agenda_height(items: list[str], density: str = DEFAULT_DENSITY) -> float:
    *_, height_in = _agenda_geometry(items, density, None)
    return height_in


def add_agenda(sb: SlideBuilder, top_in: float, items: list[str], height_in: float | None = None,
               col_start: int = 1, col_span: int = GRID_COLS, density: str = DEFAULT_DENSITY):
    """A numbered agenda/section-overview list — one accent-numbered row per item, a fixed
    row height per item (agenda items are short section names, not variable-length prose;
    see the Strategy Template's own Agenda section, which uses the same fixed-row pattern
    throughout its 4 layout variants). `items` is a flat list of section-name strings."""
    row_h, badge_d, height_in = _agenda_geometry(items, density, height_in)
    left, width = col_x(col_start, col_span)
    font_pt = 13 * density_factors(density)["font"]
    for i, item in enumerate(items):
        row_top = top_in + i * row_h
        badge_top = row_top + (row_h - badge_d) / 2
        circ = sb.slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(left), Inches(badge_top), Inches(badge_d), Inches(badge_d))
        circ.fill.solid(); circ.fill.fore_color.rgb = sb.theme.accent
        circ.line.fill.background(); circ.shadow.inherit = False
        _strip_style(circ)
        sb.add_textbox(1, 1, badge_top, badge_d, str(i + 1), size_pt=font_pt * 0.75, bold=True,
                       color=sb.theme.background, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE,
                       tag="agenda_badge_num", left_in=left, width_in=badge_d, line_height_factor=HEADING_LINE_HEIGHT_FACTOR)
        text_left = left + badge_d + SPACE_2_IN
        sb.add_textbox(1, 1, row_top, row_h, item, size_pt=font_pt, bold=True,
                       color=sb.theme.heading_navy, font=sb.theme.font_display, anchor=MSO_ANCHOR.MIDDLE,
                       tag="agenda_item", left_in=text_left, width_in=width - badge_d - SPACE_2_IN)
        if i < len(items) - 1:
            sb.add_rect(1, 1, row_top + row_h - 0.005, 0.01, fill=sb.theme.neutral[2] if len(sb.theme.neutral) > 2 else None,
                        line=None, tag="agenda_rule", left_in=left, width_in=width)
    return height_in


def _timeline_geometry(sb, milestones, density, height_in):
    f = density_factors(density)
    n = len(milestones)
    positions = weighted_positions(1, GRID_COLS, n)
    marker_d = 0.2 * f["font"]
    label_pt = 10.5 * f["font"]
    label_h = 0.26 * f["font"]
    body_pt = 9 * f["font"]
    gap = SPACE_1_IN * f["gap"]
    if height_in is None:
        required = []
        for i, m in enumerate(milestones):
            _, inner_w = _inset(*positions[i], pad=SPACE_2_IN)
            bh = _body_height(sb, m.get("body"), inner_w, body_pt)
            required.append(label_h + gap + marker_d + gap + bh + SPACE_1_IN)  # +SPACE_1_IN:
            # float-rounding safety margin, same reasoning as add_process_steps/add_matrix_2x2
            # — a body box sized to EXACTLY its estimated text height has zero slack against
            # EMU-rounding noise between the float estimate and the shape's quantized actual
            # height, and trips check_text_overflow on a false-positive tie (caught by
            # actually running the checker against a real render, 2026-09-05).
        height_in = max(required) if required else 1.0
    return positions, marker_d, label_pt, label_h, body_pt, gap, height_in


def estimate_timeline_height(sb: SlideBuilder, milestones: list[dict], density: str = DEFAULT_DENSITY) -> float:
    *_, height_in = _timeline_geometry(sb, milestones, density, None)
    return height_in


def add_timeline(sb: SlideBuilder, top_in: float, milestones: list[dict], height_in: float | None = None,
                  density: str = DEFAULT_DENSITY):
    """A horizontal sequence: each milestone gets an equal-width slot with a label above a
    connecting line, a marker dot ON the line, and a short body below. `milestones` is
    [{"label": "2021", "body": "..."}, ...] — `body` a string or list of strings, same
    convention as every other body-holding primitive. The connecting line is drawn once, full
    width, UNDER the markers (added first so markers layer on top of it, not the other way
    round)."""
    positions, marker_d, label_pt, label_h, body_pt, gap, height_in = _timeline_geometry(
        sb, milestones, density, height_in)
    n = len(milestones)
    line_y = top_in + label_h + gap + marker_d / 2
    line_left, line_width = col_x(1, GRID_COLS)
    slot_w = positions[0][1] if positions else line_width
    inset = slot_w / 2
    sb.add_rect(1, GRID_COLS, line_y - 0.005, 0.01, fill=sb.theme.neutral[1] if len(sb.theme.neutral) > 1 else sb.theme.text_primary,
                line=None, tag="timeline_line", left_in=line_left + inset, width_in=max(0.1, line_width - 2 * inset))
    for i, m in enumerate(milestones):
        left, width = positions[i]
        center = left + width / 2
        sb.add_textbox(1, 1, top_in, label_h, m["label"], size_pt=label_pt, bold=True,
                        color=sb.theme.heading_navy, font=sb.theme.font_display, align=PP_ALIGN.CENTER,
                        anchor=MSO_ANCHOR.MIDDLE, tag="timeline_label", left_in=left, width_in=width,
                        line_height_factor=HEADING_LINE_HEIGHT_FACTOR)
        marker = sb.slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(center - marker_d / 2), Inches(line_y - marker_d / 2),
                                            Inches(marker_d), Inches(marker_d))
        marker.fill.solid(); marker.fill.fore_color.rgb = sb.theme.accent
        marker.line.fill.solid(); marker.line.color.rgb = sb.theme.background; marker.line.width = Pt(1.5)
        marker.shadow.inherit = False
        _strip_style(marker)
        marker.name = f"timeline_marker::{len(sb._elements)}"
        sb._elements.append({"tag": "timeline_marker", "left": center - marker_d / 2, "top": line_y - marker_d / 2, "width": marker_d, "height": marker_d})
        if m.get("body"):
            inset_left, inner_w = _inset(left, width, pad=SPACE_2_IN)
            body_top = line_y + marker_d / 2 + gap
            _render_body(sb, m["body"], inset_left, inner_w, body_top, height_in - (body_top - top_in),
                         body_pt, sb.theme.text_primary, "timeline_body")
    return height_in


def _gantt_geometry(rows: list[dict], density: str, height_in: float | None):
    f = density_factors(density)
    row_h = 0.36 * f["gap"]
    n = len(rows)
    if height_in is None:
        height_in = n * row_h
    return row_h, height_in


def estimate_gantt_height(rows: list[dict], density: str = DEFAULT_DENSITY) -> float:
    _, height_in = _gantt_geometry(rows, density, None)
    return height_in


def add_gantt(sb: SlideBuilder, top_in: float, rows: list[dict], total_periods: int, height_in: float | None = None,
              col_start: int = 1, col_span: int = GRID_COLS, label_width_in: float = 2.2, density: str = DEFAULT_DENSITY):
    """A minimal Gantt: a fixed-width label column, then a track per row with a colored bar
    positioned/sized proportionally to `total_periods`. `rows` is
    [{"label": "Discovery", "start": 0, "span": 2}, ...] — `start`/`span` in the same period
    units as `total_periods` (weeks, sprints, months — caller's choice, not this primitive's).
    Row height is fixed (a Gantt row holds a label and a bar, not variable prose), matching
    add_table's own reasoning for a fixed per-row slot rather than a guessed total."""
    row_h, height_in = _gantt_geometry(rows, density, height_in)
    f = density_factors(density)
    left, width = col_x(col_start, col_span)
    track_left = left + label_width_in + SPACE_2_IN
    track_width = width - label_width_in - SPACE_2_IN
    label_pt = 9.5 * f["font"]
    bar_pad = 0.05
    for i, row in enumerate(rows):
        y = top_in + i * row_h
        sb.add_textbox(1, 1, y, row_h, row["label"], size_pt=label_pt, color=sb.theme.text_primary,
                       anchor=MSO_ANCHOR.MIDDLE, tag="gantt_label", left_in=left, width_in=label_width_in)
        sb.add_rect(1, 1, y + row_h / 2 - 0.005, 0.01, fill=sb.theme.neutral[2] if len(sb.theme.neutral) > 2 else None,
                    line=None, tag="gantt_track", left_in=track_left, width_in=track_width)
        bar_left = track_left + (row["start"] / total_periods) * track_width
        bar_w = max(0.05, (row["span"] / total_periods) * track_width)
        sb.add_rect(1, 1, y + bar_pad, row_h - 2 * bar_pad, fill=sb.theme.accent, line=None, rounded=True,
                    corner_radius_in=0.04, tag="gantt_bar", left_in=bar_left, width_in=bar_w)
    return height_in


_FUNNEL_MIN_WIDTH_FRAC = 0.4  # the narrowest (last) stage never drops below 40% of full width
                               # — a funnel narrowing to a sliver reads as a chart error, not a
                               # design choice; real funnel decks keep the bottom stage legible


def _funnel_geometry(stages: list[dict], density: str, height_in: float | None):
    f = density_factors(density)
    row_h = 0.5 * f["gap"]
    gap = SPACE_1_IN * f["gap"]
    n = len(stages)
    if height_in is None:
        height_in = n * row_h + max(0, n - 1) * gap
    return row_h, gap, height_in


def estimate_funnel_height(stages: list[dict], density: str = DEFAULT_DENSITY) -> float:
    row_h, gap, height_in = _funnel_geometry(stages, density, None)
    return height_in


def add_funnel(sb: SlideBuilder, top_in: float, stages: list[dict], height_in: float | None = None,
               col_start: int = 1, col_span: int = GRID_COLS, density: str = DEFAULT_DENSITY):
    """A vertically-stacked, horizontally-centered funnel: each stage is a full-width-scaled
    bar narrowing toward the bottom (never below `_FUNNEL_MIN_WIDTH_FRAC`), labeled with its
    name and an optional value. `stages` is [{"label": "Awareness", "value": "100K"}, ...],
    ordered widest-first."""
    row_h, gap, height_in = _funnel_geometry(stages, density, height_in)
    f = density_factors(density)
    left, width = col_x(col_start, col_span)
    n = len(stages)
    palette = [sb.theme.accent, sb.theme.heading_navy, sb.theme.neutral[0] if sb.theme.neutral else sb.theme.accent,
               sb.theme.neutral[1] if len(sb.theme.neutral) > 1 else sb.theme.heading_navy]
    label_pt = 11 * f["font"]
    for i, stage in enumerate(stages):
        frac = 1.0 if n <= 1 else 1 - i * (1 - _FUNNEL_MIN_WIDTH_FRAC) / (n - 1)
        w = width * frac
        x = left + (width - w) / 2
        y = top_in + i * (row_h + gap)
        sb.add_rect(1, 1, y, row_h, fill=palette[i % len(palette)], line=None, tag="funnel_stage",
                    left_in=x, width_in=w)
        text = stage["label"] + (f"   {stage['value']}" if stage.get("value") else "")
        sb.add_textbox(1, 1, y, row_h, text, size_pt=label_pt, bold=True, color=sb.theme.background,
                       align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, tag="funnel_label",
                       left_in=x, width_in=w, line_height_factor=HEADING_LINE_HEIGHT_FACTOR)
    return height_in


def _quote_geometry(col_start: int, col_span: int, quote: str, attribution: str | None, density: str, height_in: float | None):
    f = density_factors(density)
    pad = CARD_INNER_PAD_IN * f["pad"] * 1.4  # quotes read better with more air than a
                                                # standard card — deliberately more generous
                                                # than CARD_INNER_PAD_IN, not a copy of it
    quote_pt = 15 * f["font"]
    attr_pt = 10 * f["font"]
    left, width = col_x(col_start, col_span)
    inner_left, inner_w = _inset(left, width, pad=pad)
    # +SPACE_1_IN directly on quote_h, not just tacked onto the overall height_in below: this
    # value is also passed as the quote_text textbox's own height at render time (see
    # add_quote), so padding only the outer total left the actual text box just as tight as
    # before — caught by re-checking after the first attempt at this exact fix, 2026-09-05.
    quote_h = estimate_text_block_height_in(quote, quote_pt, inner_w, HEADING_LINE_HEIGHT_FACTOR) + SPACE_1_IN
    attr_gap = SPACE_2_IN * f["gap"]
    attr_h = 0.28 * f["font"] if attribution else 0.0
    if height_in is None:
        height_in = pad + quote_h + (attr_gap + attr_h if attribution else 0.0) + pad
    return pad, quote_pt, attr_pt, inner_left, inner_w, quote_h, attr_gap, attr_h, height_in


def estimate_quote_height(quote: str, attribution: str | None = None, col_start: int = 1,
                           col_span: int = GRID_COLS, density: str = DEFAULT_DENSITY) -> float:
    *_, height_in = _quote_geometry(col_start, col_span, quote, attribution, density, None)
    return height_in


def add_quote(sb: SlideBuilder, col_start: int, col_span: int, top_in: float, quote: str,
              attribution: str | None = None, height_in: float | None = None, density: str = DEFAULT_DENSITY):
    """A bordered quote callout: a left accent-colored bar (the quote marker — deliberately
    not a literal quotation-mark glyph rendered huge, which reads as a template placeholder
    rather than a design choice), the quote text in curly quotes, and an optional attribution
    line below, right-aligned. NEVER uses an em dash to introduce the attribution — this
    project's standing no-em-dash rule applies to primitive-generated text too, not just
    author-supplied content, so the attribution is plain text with no leading punctuation."""
    pad, quote_pt, attr_pt, inner_left, inner_w, quote_h, attr_gap, attr_h, height_in = _quote_geometry(
        col_start, col_span, quote, attribution, density, height_in)
    left, width = col_x(col_start, col_span)
    sb.add_rect(col_start, col_span, top_in, height_in, fill=sb.theme.neutral[2] if len(sb.theme.neutral) > 2 else None,
                line=None, tag="quote_box")
    sb.add_rect(1, 1, top_in, height_in, fill=sb.theme.accent, line=None, tag="quote_accent_bar",
                left_in=left, width_in=0.06)
    sb.add_textbox(1, 1, top_in + pad, quote_h, f"“{quote}”", size_pt=quote_pt,
                   color=sb.theme.heading_navy, font=sb.theme.font_display, tag="quote_text",
                   left_in=inner_left, width_in=inner_w, line_height_factor=HEADING_LINE_HEIGHT_FACTOR)
    if attribution:
        sb.add_textbox(1, 1, top_in + pad + quote_h + attr_gap, attr_h, attribution, size_pt=attr_pt,
                       color=sb.theme.neutral[0] if sb.theme.neutral else sb.theme.text_primary,
                       align=PP_ALIGN.RIGHT, tag="quote_attribution", left_in=inner_left, width_in=inner_w)
    return height_in


def _phase_plan_geometry(sb: SlideBuilder, phases: list[dict], density: str, height_in: float | None):
    f = density_factors(density)
    n = len(phases)
    positions = weighted_positions(1, GRID_COLS, n)
    pad = CARD_INNER_PAD_IN * f["pad"]
    badge_h = 0.34 * f["font"]
    badge_pt = 11 * f["font"]
    body_pt = 9.5 * f["font"]
    gap = SPACE_1_IN * f["gap"]
    if height_in is None:
        required = []
        for i, p in enumerate(phases):
            _, inner_w = _inset(*positions[i], pad=pad)
            bh = _body_height(sb, p.get("body"), inner_w, body_pt)
            required.append(pad + badge_h + gap + bh + pad + SPACE_1_IN)  # +SPACE_1_IN: float-rounding safety margin
        height_in = max(required) if required else 1.0
    return positions, pad, badge_h, badge_pt, body_pt, gap, height_in


def estimate_phase_plan_height(sb: SlideBuilder, phases: list[dict], density: str = DEFAULT_DENSITY) -> float:
    *_, height_in = _phase_plan_geometry(sb, phases, density, None)
    return height_in


def add_phase_plan(sb: SlideBuilder, top_in: float, phases: list[dict], height_in: float | None = None,
                    density: str = DEFAULT_DENSITY):
    """The "30-60-90 plan" pattern: N equal-width cards, each headed by a solid accent-colored
    PILL badge holding the phase name (e.g. "30 Day") — visually distinct from
    add_process_steps' numbered-circle badge, matching the Strategy Template's own convention
    for this specific pattern rather than reusing process_steps' sequence-of-steps framing for
    what's actually a set of parallel time horizons. `phases` is
    [{"period": "30 Day", "body": [...]}, ...]."""
    positions, pad, badge_h, badge_pt, body_pt, gap, height_in = _phase_plan_geometry(
        sb, phases, density, height_in)
    for i, phase in enumerate(phases):
        left, width = positions[i]
        sb.add_rect(1, 1, top_in, height_in, fill=sb.theme.neutral[2] if len(sb.theme.neutral) > 2 else None,
                   line=sb.theme.neutral[1] if len(sb.theme.neutral) > 1 else None, rounded=True, tag="phase_card",
                   left_in=left, width_in=width)
        inset_left, inner_w = _inset(left, width, pad=pad)
        sb.add_rect(1, 1, top_in + pad, badge_h, fill=sb.theme.accent, line=None, rounded=True, tag="phase_badge",
                    left_in=inset_left, width_in=inner_w)
        sb.add_textbox(1, 1, top_in + pad, badge_h, phase["period"], size_pt=badge_pt, bold=True,
                       color=sb.theme.background, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE,
                       tag="phase_badge_text", left_in=inset_left, width_in=inner_w, line_height_factor=HEADING_LINE_HEIGHT_FACTOR)
        body_top = top_in + pad + badge_h + gap
        body_height = height_in - (body_top - top_in) - pad
        _render_body(sb, phase.get("body"), inset_left, inner_w, body_top, body_height, body_pt, sb.theme.text_primary, "phase_body")
    return height_in


class VStack:
    """Vertical stack cursor: places each child at previous bottom + gap, starting at
    core.BODY_TOP_IN and raising ValueError if a child passes core.BODY_BOTTOM_IN.
    Reads core.BODY_TOP_IN / core.BODY_BOTTOM_IN at init time so template geometry
    (set_geometry) is respected. Works with any primitive that takes top_in and returns
    height_in, either via stack.add(fn, *args, **kwargs) or stack.place(height_in)."""

    def __init__(
        self,
        sb: SlideBuilder,
        gap_in: float = SPACE_4_IN,
        top_in: float | None = None,
        bottom_in: float | None = None,
    ):
        self.sb = sb
        self.gap_in = gap_in
        self.top = core.BODY_TOP_IN if top_in is None else top_in
        self.bottom = core.BODY_BOTTOM_IN if bottom_in is None else bottom_in

    @property
    def remaining(self) -> float:
        return self.bottom - self.top

    def place(self, height_in: float, gap_in: float | None = None) -> float:
        """Record a placed element of `height_in`, checking body-bottom overflow and advancing `top`."""
        new_bottom = self.top + height_in
        if new_bottom > self.bottom + 1e-6:
            raise ValueError(
                f"Vertical stack overflow: element bottom {new_bottom:.2f}in "
                f"exceeds body bottom {self.bottom:.2f}in"
            )
        self.top = new_bottom + (self.gap_in if gap_in is None else gap_in)
        return height_in

    def add(self, fn, *args, gap_in: float | None = None, **kwargs) -> float:
        """Call primitive `fn` at current `top` (injecting `top_in`) and advance the stack."""
        sig_params = inspect.signature(fn).parameters
        top_param = sig_params.get("top_in")
        n_shapes = len(self.sb.slide.shapes)
        n_elements = len(self.sb._elements)
        try:
            if (
                top_param is not None
                and top_param.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
                and args
            ):
                idx = list(sig_params).index("top_in") - 1
                if 0 <= idx <= len(args) and "top_in" not in kwargs:
                    args = args[:idx] + (self.top,) + args[idx:]
                    return self.place(fn(self.sb, *args, **kwargs), gap_in=gap_in)
            return self.place(fn(self.sb, *args, top_in=self.top, **kwargs), gap_in=gap_in)
        except Exception:
            sp_tree = self.sb.slide.shapes._spTree
            for shape in list(self.sb.slide.shapes)[n_shapes:]:
                sp_tree.remove(shape._element)
            del self.sb._elements[n_elements:]
            raise
