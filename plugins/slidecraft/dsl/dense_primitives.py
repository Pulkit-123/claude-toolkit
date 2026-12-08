"""Second primitive family: the register a dense competition slide uses that
dsl/primitives.py's original set structurally cannot produce — nested, multi-color sub-panels
within a column, and a custom coordinate-placed positioning/scatter chart. Built 2026-09-05
after an honest side-by-side with a real competition deck found
the gap between slidecraft's own test deck and the real thing was NOT a density-tuning
problem: no amount of `density="compact"` turns a flat one-box-per-idea card into a nested,
categorically-colored panel, or a fixed four-quadrant grid into a dozen hand-placed labeled
points. Those are different SHAPES, not the same shape drawn smaller.

Deliberately a separate module from primitives.py rather than more functions bolted onto an
already-847-line file — but it reuses primitives.py's private helpers (`_inset`, `_body_height`,
`_render_body`) rather than re-implementing them, so the two families can't silently drift on
how inset padding or list-vs-string bodies are handled (the exact "two estimators disagree"
bug class this project has hit more than once elsewhere).

Both primitives here pull from `theme.categorical` (dsl/theme.py) — a palette for SORTING
content by kind, the opposite instinct from every other primitive's "one accent, gray out the
rest" rule. That's a deliberate, scoped exception, not a reversal of that rule: real case-comp
decks use several saturated colors on one slide as a categorization mechanism (this box is a
risk, this one a partner), not as decoration.
"""

from __future__ import annotations

from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

from .core import (
    DEFAULT_DENSITY, GRID_COLS, HEADING_LINE_HEIGHT_FACTOR, SPACE_1_IN, SPACE_2_IN,
    SlideBuilder, _strip_style, col_x, density_factors, estimate_text_block_height_in,
    weighted_positions,
)
from .primitives import CARD_INNER_PAD_IN, _body_height, _inset, _render_body


# A single-line heading-style label's estimated height and its actually-rendered box height
# otherwise come out EXACTLY equal (both computed by the same estimate_text_block_height_in
# call) — a real tie that check_text_overflow (qa/geometry_check.py) correctly flags, since
# EMU quantization on the actual shape can round either side of a zero-margin estimate. Every
# other tight spot in this DSL carries an explicit small margin for exactly this reason (e.g.
# dsl/primitives.py's _quote_geometry); this is that margin for this module's single-line
# labels, applied via ONE function so the geometry pass and the render pass can never disagree
# about it independently.
_LABEL_SAFETY_MARGIN_IN = 0.02


def _label_height(text: str, size_pt: float, width_in: float) -> float:
    return estimate_text_block_height_in(text, size_pt, width_in, HEADING_LINE_HEIGHT_FACTOR) + _LABEL_SAFETY_MARGIN_IN


def _tint(color: RGBColor, amount: float) -> RGBColor:
    """Mix `color` toward white by `amount` (0 = unchanged, 1 = white) — a pastel FILL for a
    sub-panel, with the full-saturation color reserved for its border and label instead. The
    real reference deck's colored sub-boxes are pastel tints, not solid saturated fills — a
    solid fill at full saturation sitting behind body text reads as a warning banner, not a
    category tag, and fails contrast for dark body text on the darker categorical hues."""
    return RGBColor(*(int(round(c + (255 - c) * amount)) for c in color))


# ---------------------------------------------------------------------------
# Nested panel columns: N columns, each a title over a STACK of independently
# colored sub-panels — vs. add_comparison_cards' one card / one body / one color per column.
# ---------------------------------------------------------------------------

def _panel_columns_geometry(sb: SlideBuilder, columns: list[dict], weights: list[float] | None,
                             col_start: int, col_span: int, density: str, height_in: float | None):
    f = density_factors(density)
    n = len(columns)
    positions = weighted_positions(col_start, col_span, n, weights)
    title_pt = 12 * f["font"]
    title_gap = SPACE_2_IN * f["gap"]
    # Tighter than a top-level card's own CARD_INNER_PAD_IN: these pads nest INSIDE a column
    # that already has its own grid gutter — full card padding here compounds with that outer
    # margin and reads as excessive air around a small box.
    sub_pad = CARD_INNER_PAD_IN * f["pad"] * 0.85
    label_pt = 10 * f["font"]
    body_pt = 9 * f["font"]
    label_gap = SPACE_1_IN * f["gap"] * 0.6
    sub_gap = SPACE_2_IN * f["gap"]

    def _panel_h(panel, inner_w):
        label_h = _label_height(panel["label"], label_pt, inner_w) if panel.get("label") else 0.0
        body_h = _body_height(sb, panel.get("body"), inner_w, body_pt)
        gap = label_gap if panel.get("label") and panel.get("body") else 0.0
        return sub_pad + label_h + gap + body_h + sub_pad + SPACE_1_IN  # +SPACE_1_IN: float-
        # rounding safety margin, same reasoning as every other content-sized primitive in
        # dsl/primitives.py (comparison_cards, process_steps, matrix_2x2, timeline, phase_plan)

    title_heights = []
    panel_heights = []   # one list per column
    column_naturals = []
    for i, col in enumerate(columns):
        _, col_w = positions[i]
        th = max(0.3 * f["font"], _label_height(col["title"], title_pt, col_w))
        title_heights.append(th)
        inner_w = max(0.3, col_w - 2 * sub_pad)
        heights = [_panel_h(p, inner_w) for p in col.get("panels", [])]
        panel_heights.append(heights)
        natural = th + title_gap + sum(heights) + sub_gap * max(0, len(heights) - 1)
        column_naturals.append(natural)

    if height_in is None:
        height_in = max(column_naturals) if column_naturals else 1.0
    return (positions, title_pt, title_heights, title_gap, sub_pad, label_pt, body_pt, label_gap,
            sub_gap, panel_heights, height_in)


def estimate_panel_columns_height(sb: SlideBuilder, columns: list[dict], weights: list[float] | None = None,
                                   col_start: int = 1, col_span: int = GRID_COLS,
                                   density: str = DEFAULT_DENSITY) -> float:
    *_, height_in = _panel_columns_geometry(sb, columns, weights, col_start, col_span, density, None)
    return height_in


def add_panel_columns(sb: SlideBuilder, top_in: float, columns: list[dict], weights: list[float] | None = None,
                       col_start: int = 1, col_span: int = GRID_COLS, height_in: float | None = None,
                       density: str = DEFAULT_DENSITY):
    """N columns (like add_comparison_cards), but each column is a title over a vertical STACK
    of independently colored sub-panels rather than one flat body — the nested, multi-color
    structure a real case-comp column uses (a "Recruitment" column holding a Partnerships box,
    a Compensation box, a Referral-program box, each its own color) that add_comparison_cards
    cannot represent, since that primitive is one card, one body, one color per column.

    `columns` is [{"title": str, "panels": [{"label": str|None, "body": str|list,
    "color_index": int|None}, ...]}, ...]. `body` follows the same string-or-list convention as
    every other body-holding primitive here. `color_index` picks a color from
    `theme.categorical` explicitly (e.g. keep every "risk" panel on the same color across
    columns); left unset, panels are colored in CALL ORDER across the WHOLE primitive, not
    reset per column — so a column's second panel and the next column's first panel get
    different colors by default, matching how a real deck varies color panel-by-panel rather
    than column-by-column.

    Each sub-panel is a pastel TINT of its categorical color (see _tint) with a full-saturation
    border and bold label — never a solid saturated fill behind body text. Height auto-sizes to
    the tallest column's actual stacked content, same convention as every other primitive here."""
    (positions, title_pt, title_heights, title_gap, sub_pad, label_pt, body_pt, label_gap, sub_gap,
     panel_heights, height_in) = _panel_columns_geometry(sb, columns, weights, col_start, col_span, density, height_in)
    palette = sb.theme.categorical
    color_i = 0
    for i, col in enumerate(columns):
        left, width = positions[i]
        th = title_heights[i]
        sb.add_textbox(1, 1, top_in, th, col["title"], size_pt=title_pt, bold=True,
                       color=sb.theme.heading_navy, font=sb.theme.font_display, tag="panel_column_title",
                       left_in=left, width_in=width, line_height_factor=HEADING_LINE_HEIGHT_FACTOR)
        y = top_in + th + title_gap
        inner_left, inner_w = _inset(left, width, pad=sub_pad)
        panels = col.get("panels", [])
        for j, panel in enumerate(panels):
            panel_h = panel_heights[i][j]
            color_idx = panel.get("color_index")
            if color_idx is None:
                color_idx = color_i
                color_i += 1
            color = palette[color_idx % len(palette)]
            sb.add_rect(1, 1, y, panel_h, fill=_tint(color, 0.82), line=color, line_width_pt=1.0,
                        rounded=True, tag="panel_subbox", left_in=left, width_in=width)
            ty = y + sub_pad
            if panel.get("label"):
                label_h = _label_height(panel["label"], label_pt, inner_w)
                sb.add_textbox(1, 1, ty, label_h, panel["label"], size_pt=label_pt, bold=True,
                               color=color, font=sb.theme.font_display, tag="panel_subbox_label",
                               left_in=inner_left, width_in=inner_w, line_height_factor=HEADING_LINE_HEIGHT_FACTOR)
                ty += label_h + label_gap
            body_height = (y + panel_h) - sub_pad - ty
            _render_body(sb, panel.get("body"), inner_left, inner_w, ty, body_height, body_pt,
                        sb.theme.text_primary, "panel_subbox_body")
            y += panel_h + sub_gap
    return height_in


# ---------------------------------------------------------------------------
# Positioning matrix: arbitrary (x, y) labeled points on a plotted square — vs.
# add_matrix_2x2's fixed four quadrants.
# ---------------------------------------------------------------------------

DEFAULT_POSITIONING_MATRIX_HEIGHT_IN = 3.3  # like DEFAULT_CHART_HEIGHT_IN (dsl/primitives.py):
                                              # a scatter's real space need doesn't scale with
                                              # point COUNT the way text does — more points just
                                              # sit more densely in the same square — so this is
                                              # a sensible constant target, not a content estimate.


def estimate_positioning_matrix_height(height_in: float | None = None) -> float:
    return height_in if height_in is not None else DEFAULT_POSITIONING_MATRIX_HEIGHT_IN


def add_positioning_matrix(sb: SlideBuilder, top_in: float, points: list[dict],
                            x_label: str | None = None, y_label: str | None = None,
                            height_in: float | None = None, col_start: int = 1, col_span: int = GRID_COLS,
                            density: str = DEFAULT_DENSITY):
    """A 2-axis positioning/scatter chart with individually, arbitrarily placed labeled
    points — the structural alternative to add_matrix_2x2's fixed four quadrants (a real
    reference deck's Employee Retention slide placed a dozen labeled data points at genuine
    (x, y) coordinates, something no fixed-quadrant primitive can represent).

    `points` is [{"label": str, "x": 0..1, "y": 0..1, "color_index": int|None,
    "label_dx": float|None, "label_dy": float|None}, ...] — x/y are normalized fractions of the
    plotted square (0,0 = bottom-left, 1,1 = top-right). `label_dx`/`label_dy` nudge that
    point's own label away from its dot, in inches (default: a small up-right offset). Exposed
    per-point rather than solved automatically, because that is genuinely how these are built
    in real decks — by hand, dodging whichever neighbor happens to be close, not by a general
    collision-avoidance algorithm (deliberately out of scope, same negative-scope discipline
    applied elsewhere). Labels are clamped to stay inside the plotted square itself,
    so a bad manual offset degrades to a slightly crowded label, never an off-chart overflow.

    Height doesn't auto-size to point count (see DEFAULT_POSITIONING_MATRIX_HEIGHT_IN) — pass
    `height_in` for anything other than the default, same convention as add_chart."""
    f = density_factors(density)
    height_in = estimate_positioning_matrix_height(height_in)
    left, width = col_x(col_start, col_span)
    label_font_pt = 9.5 * f["font"]
    gap_below_label = 0.04

    # Reserved space for the axis captions uses the SAME estimator the checker itself reads
    # back against — sizing these by a bare fixed constant is exactly the class of drift this
    # project has already been burned by once (see dsl/core.py's estimate_text_block_height_in
    # docstring).
    y_label_h = _label_height(y_label, label_font_pt, width) if y_label else 0.0
    x_label_h = _label_height(x_label, label_font_pt, width) if x_label else 0.0
    y_top_margin = (y_label_h + gap_below_label) if y_label else 0.06
    x_bottom_margin = (x_label_h + gap_below_label) if x_label else 0.06
    x_side_margin = 0.06

    plot_left = left + x_side_margin
    plot_top = top_in + y_top_margin
    plot_width = width - 2 * x_side_margin
    plot_height = height_in - y_top_margin - x_bottom_margin

    # An invisible, full-bounds rect purely so the QA checker (qa/geometry_check.py) has a
    # container to measure dead-space/overflow against for this WHOLE primitive, axis captions
    # included — not just the smaller plotted square. Zero visible ink (fill=None, line=None).
    sb.add_rect(1, 1, top_in, height_in, fill=None, line=None, tag="posmatrix_box",
                left_in=left, width_in=width)
    sb.add_rect(1, 1, plot_top, plot_height, fill=sb.theme.neutral[3] if len(sb.theme.neutral) > 3 else None,
                line=sb.theme.neutral[1] if len(sb.theme.neutral) > 1 else sb.theme.text_primary,
                line_width_pt=1.0, tag="posmatrix_plot_border", left_in=plot_left, width_in=plot_width)

    # Center cross gridlines dividing the square into quadrants — thin filled rects, the same
    # "draw a line as a slim rect" technique add_gantt/add_timeline/add_agenda already use, not
    # a real line shape. Two DISTINCT tags (not one shared "gridline" tag): the vertical and
    # horizontal dividers necessarily cross at the center, and check_sibling_overlap FAILs any
    # two same-tag siblings that overlap — that check exists to catch a real row-math bug, and
    # a deliberately crossing pair of perpendicular gridlines is the wrong thing to test it
    # against.
    grid_color = sb.theme.neutral[1] if len(sb.theme.neutral) > 1 else sb.theme.text_primary
    mid_x = plot_left + plot_width / 2
    mid_y = plot_top + plot_height / 2
    sb.add_rect(1, 1, plot_top, plot_height, fill=grid_color, line=None, tag="posmatrix_gridline_v",
                left_in=mid_x - 0.004, width_in=0.008)
    sb.add_rect(1, 1, mid_y - 0.004, 0.008, fill=grid_color, line=None, tag="posmatrix_gridline_h",
                left_in=plot_left, width_in=plot_width)

    dot_d = 0.13 * f["font"]
    label_w = 1.5
    palette = sb.theme.categorical
    color_i = 0
    for pt in points:
        color_idx = pt.get("color_index")
        if color_idx is None:
            color_idx = color_i
            color_i += 1
        color = palette[color_idx % len(palette)]
        x_frac = max(0.0, min(1.0, pt["x"]))
        y_frac = max(0.0, min(1.0, pt["y"]))
        px = plot_left + x_frac * plot_width
        py = plot_top + (1 - y_frac) * plot_height

        dot = sb.slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(px - dot_d / 2), Inches(py - dot_d / 2),
                                         Inches(dot_d), Inches(dot_d))
        dot.fill.solid(); dot.fill.fore_color.rgb = color
        dot.line.fill.solid(); dot.line.color.rgb = sb.theme.background; dot.line.width = Pt(1.0)
        dot.shadow.inherit = False
        _strip_style(dot)
        dot.name = f"posmatrix_point::{len(sb._elements)}"
        sb._elements.append({"tag": "posmatrix_point", "left": px - dot_d / 2, "top": py - dot_d / 2,
                              "width": dot_d, "height": dot_d})

        label_h = _label_height(pt["label"], label_font_pt, label_w) + 0.02  # a little extra over
        # the shared single-line margin: unlike the other labels in this module, a point label
        # can genuinely wrap to 2 lines (a fixed 1.5in box, caller-supplied text), so this one
        # keeps some additional headroom on top of _LABEL_SAFETY_MARGIN_IN
        dx = pt.get("label_dx", 0.09)
        dy = pt.get("label_dy", -0.06)
        label_left = px + dx
        label_top = py + dy
        # Clamp to the PLOT rectangle itself (not the wider outer bounds) — real decks nudge
        # labels by hand for exactly this reason (dodging a neighbor); this is the automatic
        # floor under that manual control, not a replacement for it.
        label_left = max(plot_left + 0.02, min(label_left, plot_left + plot_width - label_w - 0.02))
        label_top = max(plot_top + 0.02, min(label_top, plot_top + plot_height - label_h - 0.02))
        sb.add_textbox(1, 1, label_top, label_h, pt["label"], size_pt=label_font_pt, bold=True, color=color,
                       tag="posmatrix_point_label", left_in=label_left, width_in=label_w,
                       line_height_factor=HEADING_LINE_HEIGHT_FACTOR)

    if x_label:
        sb.add_textbox(1, 1, plot_top + plot_height + gap_below_label, x_label_h, x_label,
                       size_pt=label_font_pt, bold=True,
                       color=sb.theme.neutral[0] if sb.theme.neutral else sb.theme.text_primary,
                       align=PP_ALIGN.CENTER, tag="posmatrix_x_label", left_in=plot_left, width_in=plot_width)
    if y_label:
        sb.add_textbox(1, 1, top_in, y_label_h, y_label, size_pt=label_font_pt, bold=True,
                       color=sb.theme.neutral[0] if sb.theme.neutral else sb.theme.text_primary,
                       align=PP_ALIGN.LEFT, tag="posmatrix_y_label", left_in=plot_left, width_in=plot_width)
    return height_in
