"""Extra native chart archetypes: waterfall, doughnut, diverging bars, labelled scatter.

Same contract as add_chart in dsl/primitives.py: real PowerPoint chart XML (editable data, not a
picture), placed on the 12-column grid via col_start/col_span, sized from the theme, and each
archetype is a `_X_geometry` / `estimate_X_height` / `add_X` triple that returns the height used.
No chart title (the caller owns the heading, as with add_chart/add_table). All colours come from
the Theme object; text uses the theme body font; labels are never below 10pt (density scales the
base 11pt, floored at 10pt).

House style shared by all four: transparent chart background, no gridlines, light axis lines, data
labels instead of a value axis wherever the numbers can sit on the marks, muted greys for context
and one strong colour for the point of the chart.

Overlays. Three things cannot be expressed as native chart elements and are drawn as thin shapes
ON TOP of the chart, positioned from a pinned inner plot area and explicit axis scales (so the
maths is exact): waterfall connector lines, the diverging-bars base-case marker, and the doughnut
centre text and outside labels. They are tagged (waterfall_connector, diverging_marker,
doughnut_center_value, ...) so qa/geometry_check.py can be told about them. They do NOT follow the
chart if someone edits the data in PowerPoint; the chart itself does.

PowerPoint rules respected here: no c:dLblPos on a doughnut (never set, and stripped defensively),
no OUTSIDE_END on a stacked column (labels ride a transparent top series instead), axis ids left as
python-pptx writes them (run dsl.infographic_kit.make_powerpoint_safe(prs) once before saving, as
for any deck with charts).
"""

from __future__ import annotations

import math
import re

from pptx.chart.data import CategoryChartData, XyChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import (
    XL_CHART_TYPE, XL_LABEL_POSITION, XL_MARKER_STYLE, XL_TICK_LABEL_POSITION, XL_TICK_MARK,
)
from pptx.enum.dml import MSO_LINE
from pptx.enum.shapes import MSO_CONNECTOR
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

from .core import (
    DEFAULT_DENSITY, GRID_COLS, HEADING_LINE_HEIGHT_FACTOR, SPACE_1_IN, SPACE_2_IN, SPACE_3_IN,
    SlideBuilder, col_x, density_factors, estimate_text_block_height_in,
)
from .infographic_kit import clear_chart_background, set_plot_layout

DEFAULT_WATERFALL_HEIGHT_IN = 3.4
DEFAULT_DOUGHNUT_HEIGHT_IN = 3.2
DEFAULT_SCATTER_HEIGHT_IN = 3.6
DIVERGING_ROW_PITCH_IN = 0.40  # standard density; scaled by the density "font" factor
MAX_DOUGHNUT_SLICES = 6

_CHAR_W = 0.52  # average glyph width as a fraction of the font size (same figure core.py uses)


# ------------------------------------------------------------------ shared helpers

def _label_pt(density: str) -> float:
    """Chart label size: 11pt base scaled by density, never below 10pt (the readability floor)."""
    return max(10.0, round(11 * density_factors(density)["font"]))


def _muted(sb: SlideBuilder) -> RGBColor:
    return sb.theme.neutral[0] if sb.theme.neutral else sb.theme.text_primary


def _axis_line_color(sb: SlideBuilder) -> RGBColor:
    return sb.theme.neutral[1] if len(sb.theme.neutral) > 1 else sb.theme.text_primary


def _text_w(text: str, pt: float, bold: bool = False) -> float:
    return len(text) * pt * (_CHAR_W + (0.04 if bold else 0.0)) / 72.0


def _fmt_value(v: float, fmt: str = "#,##0", signed: bool = False) -> str:
    """Format a number the way a simple Excel number format would ('#,##0', '0.0', '0%', '$#,##0.0',
    '#,##0"m"'). For the first section of `fmt` only, plus the second section for negatives when
    present. Used wherever text is placed by us (custom labels, legends); native axis and value
    labels get the raw format string and are formatted by PowerPoint itself."""
    sections = fmt.split(";")
    section = sections[0]
    if v < 0 and len(sections) > 1:
        section, v, signed = sections[1], abs(v), False
        neg_sign = ""
    else:
        neg_sign = "-"
    m = re.search(r"[#0,]+(?:\.[0#]+)?%?", section)
    if not m:
        return str(v)
    core = m.group(0)
    clean = lambda s: s.replace('"', "").replace("\\", "")
    prefix, suffix = clean(section[:m.start()]), clean(section[m.end():])
    pct = core.endswith("%")
    x = v * 100 if pct else v
    decimals = len(core.split(".")[1].rstrip("%")) if "." in core else 0
    thousands = "," in core.split(".")[0]
    body = f"{abs(x):,.{decimals}f}" if thousands else f"{abs(x):.{decimals}f}"
    sign = neg_sign if x < 0 and float(body.replace(",", "")) != 0 else ("+" if signed and x > 0 else "")
    return f"{sign}{prefix}{body}{'%' if pct else ''}{suffix}"


def _nice_scale(lo: float, hi: float, target_ticks: int = 5) -> tuple[float, float, float]:
    """(axis_min, axis_max, major_unit) on round numbers enclosing [lo, hi]."""
    if hi <= lo:
        hi = lo + 1.0
    raw = (hi - lo) / target_ticks
    mag = 10 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 5, 10) if raw <= m * mag + 1e-12)
    return math.floor(lo / step + 1e-9) * step, math.ceil(hi / step - 1e-9) * step, step


def _frame(col_start: int, col_span: int):
    return col_x(col_start, col_span)


def _register_chart(sb: SlideBuilder, gfx, left: float, top: float, width: float, height: float):
    gfx.name = f"chart::{len(sb._elements)}"
    sb._elements.append({"tag": "chart", "left": left, "top": top, "width": width, "height": height})


def _base_chart_style(sb: SlideBuilder, chart, pt: float):
    chart.has_title = False
    chart.has_legend = False
    chart.font.name = sb.theme.font_body
    chart.font.size = Pt(pt)
    chart.font.color.rgb = sb.theme.text_primary
    clear_chart_background(chart)


def _style_axis(sb: SlideBuilder, ax, pt: float, fmt: str | None = None, line: bool = True,
                visible: bool = True):
    ax.has_major_gridlines = False
    ax.has_minor_gridlines = False
    ax.major_tick_mark = XL_TICK_MARK.NONE
    ax.minor_tick_mark = XL_TICK_MARK.NONE
    ax.tick_labels.font.size = Pt(pt)
    ax.tick_labels.font.name = sb.theme.font_body
    ax.tick_labels.font.color.rgb = _muted(sb) if ax is not None else None
    if fmt:
        ax.tick_labels.number_format = fmt
        ax.tick_labels.number_format_is_linked = False
    if line:
        ax.format.line.color.rgb = _axis_line_color(sb)
        ax.format.line.width = Pt(1)
    else:
        ax.format.line.fill.background()
    ax.visible = visible


def _custom_label(sb: SlideBuilder, point, text: str, pos, color: RGBColor, pt: float,
                  bold: bool = False):
    """Custom text on one point's data label. `pos=None` leaves the position unset (mandatory for
    doughnut charts)."""
    dl = point.data_label
    tf = dl.text_frame
    tf.text = text
    for r in tf.paragraphs[0].runs:
        r.font.size = Pt(pt)
        r.font.bold = bold
        r.font.name = sb.theme.font_body
        r.font.color.rgb = color
    if pos is not None:
        dl.position = pos


def _no_fill(fmt):
    fmt.fill.background()
    fmt.line.fill.background()


def _solid(fmt, color: RGBColor):
    fmt.fill.solid()
    fmt.fill.fore_color.rgb = color


def _overlay_line(sb: SlideBuilder, x1: float, y1: float, x2: float, y2: float, color: RGBColor,
                  width_pt: float, tag: str, dash: bool = False):
    ln = sb.slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    ln.line.color.rgb = color
    ln.line.width = Pt(width_pt)
    if dash:
        ln.line.dash_style = MSO_LINE.DASH
    st = ln._element.find(qn("p:style"))
    if st is not None:
        ln._element.remove(st)
    ln.name = f"{tag}::{len(sb._elements)}"
    sb._elements.append({"tag": tag, "left": min(x1, x2), "top": min(y1, y2),
                         "width": abs(x2 - x1), "height": abs(y2 - y1)})
    return ln


def _lum(c: RGBColor) -> float:
    r, g, b = c[0], c[1], c[2]
    return 0.299 * r + 0.587 * g + 0.114 * b


def _cat_label_height(labels: list[str], cell_w: float, pt: float, max_lines: int = 3) -> float:
    """Height needed under a category axis for the longest label, wrapped to one cell's width."""
    cpl = max(1, int(cell_w * 0.92 / (pt * _CHAR_W / 72.0)))
    lines = min(max_lines, max(max(1, -(-len(s) // cpl)) for s in labels))
    return lines * pt * 1.25 / 72.0 + 0.14


# ------------------------------------------------------------------ 1. waterfall

_WF_KINDS = {"start": "total", "end": "total", "subtotal": "total", "total": "total", "delta": "delta"}


def _norm_steps(steps) -> list[dict]:
    out = []
    n = len(steps)
    if not n:
        raise ValueError("waterfall needs at least one step")
    for i, s in enumerate(steps):
        if isinstance(s, dict):
            label, value, kind = s["label"], s.get("value"), s.get("kind")
        else:
            label, value, *rest = s
            kind = rest[0] if rest else None
        if kind is None:
            kind = "total" if i in (0, n - 1) else "delta"
        if kind not in _WF_KINDS:
            raise ValueError(f"Unknown waterfall step kind '{kind}'. Available: {', '.join(_WF_KINDS)}")
        out.append({"label": label, "value": value, "kind": _WF_KINDS[kind]})
    return out


def estimate_waterfall_height(height_in: float | None = None, density: str = DEFAULT_DENSITY) -> float:
    """Like add_chart, a chart's space need does not scale with its data: a constant or the override."""
    return height_in if height_in is not None else DEFAULT_WATERFALL_HEIGHT_IN


def _waterfall_geometry(sb, steps, col_start, col_span, density, height_in, number_format):
    left, width = _frame(col_start, col_span)
    height = estimate_waterfall_height(height_in, density)
    pt = _label_pt(density)
    st = _norm_steps(steps)
    n = len(st)
    run, bars = 0.0, []
    for s in st:
        if s["kind"] == "total":
            v = run if s["value"] is None else float(s["value"])
            lo, hi, cls, run, text = min(0.0, v), max(0.0, v), "total", v, _fmt_value(v, number_format)
        else:
            d = float(s["value"])
            lo, hi = min(run, run + d), max(run, run + d)
            cls, text = ("up" if d >= 0 else "down"), _fmt_value(d, number_format, signed=True)
            run += d
        bars.append({"label": s["label"], "lo": lo, "hi": hi, "cls": cls, "after": run, "text": text})
    lm = rm = SPACE_2_IN
    cell_w = (width - lm - rm) / n
    bottom = _cat_label_height([b["label"] for b in bars], cell_w, pt)
    top_m = SPACE_1_IN
    plot_h = height - top_m - bottom
    top0 = max(0.0, max(b["hi"] for b in bars))
    bot0 = min(0.0, min(b["lo"] for b in bars))
    core = max(top0 - bot0, 1e-9)
    want_up = any(b["hi"] > 0 for b in bars)
    want_dn = any(b["hi"] <= 0 for b in bars)
    label_in = pt * 1.45 / 72.0 + SPACE_1_IN
    u = core / max(plot_h - (want_up + want_dn) * label_in, 0.5)  # data units per inch
    pad = label_in * u
    axis_hi = top0 + (pad if want_up else 0.04 * u * 10)
    axis_lo = bot0 - (pad if want_dn else 0.0)
    return {"left": left, "width": width, "height": height, "pt": pt, "bars": bars, "n": n,
            "lm": lm, "rm": rm, "top_m": top_m, "bottom": bottom, "plot_h": plot_h,
            "cell_w": cell_w, "pad": pad, "axis_lo": axis_lo, "axis_hi": axis_hi}


def add_waterfall(sb: SlideBuilder, top_in: float, steps: list, height_in: float | None = None,
                  col_start: int = 1, col_span: int = GRID_COLS, number_format: str = "#,##0",
                  connectors: bool = True, density: str = DEFAULT_DENSITY,
                  positive_color: RGBColor | None = None, negative_color: RGBColor | None = None,
                  total_color: RGBColor | None = None) -> float:
    """Native stacked-column waterfall: an invisible base series lifts each floating bar. `steps` is a
    list of (label, value) / (label, value, kind) tuples or {"label","value","kind"} dicts. `kind` is
    "total" (a bar from zero; value may be None to use the running total, aliases start/end/subtotal)
    or "delta" (a change). Default: first and last steps are totals, the rest are deltas.
    Increases use theme.semantic_positive, decreases theme.semantic_negative, totals
    theme.heading_navy (override with the *_color arguments). Labels sit above each bar (below bars
    that end at or under zero); the value axis is hidden because the labels carry the numbers.
    Bars that cross zero are split across the axis automatically. `connectors=True` draws thin dashed
    lines between consecutive bars as overlay shapes (they do not follow later data edits)."""
    g = _waterfall_geometry(sb, steps, col_start, col_span, density, height_in, number_format)
    left, width, height, pt, bars, n = g["left"], g["width"], g["height"], g["pt"], g["bars"], g["n"]
    th = sb.theme
    colors = {"up": positive_color or th.semantic_positive, "down": negative_color or th.semantic_negative,
              "total": total_color or th.heading_navy}
    names = {"total": "Total", "up": "Increase", "down": "Decrease"}

    # Split each bar into (invisible base, visible positive part, visible negative part). A bar fully
    # above zero stacks up from its low edge, fully below zero stacks down from its high edge, and a
    # bar straddling zero is split at the axis, so the base trick survives negative running totals.
    base, parts = [], {(c, s): [None] * n for c in names for s in ("pos", "neg")}
    for i, b in enumerate(bars):
        lo, hi = b["lo"], b["hi"]
        if lo >= 0:
            base.append(lo)
            parts[(b["cls"], "pos")][i] = hi - lo
        elif hi <= 0:
            base.append(hi)
            parts[(b["cls"], "neg")][i] = lo - hi
        else:
            base.append(0.0)
            parts[(b["cls"], "pos")][i] = hi
            parts[(b["cls"], "neg")][i] = lo
    pad_vals = [g["pad"] if b["hi"] > 0 else -g["pad"] for b in bars]

    cd = CategoryChartData()
    cd.categories = [b["label"] for b in bars]
    cd.add_series("Base (hidden)", base)
    series_meta = [("base", None)]
    for c in ("total", "up", "down"):
        for s in ("pos", "neg"):
            vals = parts[(c, s)]
            if any(v for v in vals):
                cd.add_series(names[c] + (" (below zero)" if s == "neg" else ""), vals)
                series_meta.append(("bar", c))
    cd.add_series("Label position (hidden)", pad_vals)
    series_meta.append(("pad", None))

    gfx = sb.slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_STACKED, Inches(left), Inches(top_in),
                                    Inches(width), Inches(height), cd)
    chart = gfx.chart
    _base_chart_style(sb, chart, pt)
    plot = chart.plots[0]
    plot.gap_width = 45
    plot.overlap = 100
    for ser, (kind, cls) in zip(plot.series, series_meta):
        if kind == "bar":
            _solid(ser.format, colors[cls])
            ser.format.line.fill.background()
        else:
            _no_fill(ser.format)
        ser.invert_if_negative = False
    pad_ser = plot.series[len(series_meta) - 1]
    for i, b in enumerate(bars):
        _custom_label(sb, pad_ser.points[i], b["text"], XL_LABEL_POSITION.INSIDE_BASE,
                      th.text_primary, pt, bold=(b["cls"] == "total"))

    va, ca = chart.value_axis, chart.category_axis
    _style_axis(sb, va, pt, visible=False)
    va.minimum_scale, va.maximum_scale = g["axis_lo"], g["axis_hi"]
    _style_axis(sb, ca, pt)
    ca.tick_label_position = XL_TICK_LABEL_POSITION.LOW
    ca.tick_labels.font.color.rgb = th.text_primary
    set_plot_layout(chart, g["lm"] / width, g["top_m"] / height, (width - g["lm"] - g["rm"]) / width,
                    g["plot_h"] / height)
    _register_chart(sb, gfx, left, top_in, width, height)

    if connectors and n > 1:
        span = g["axis_hi"] - g["axis_lo"]
        bar_w = g["cell_w"] / 1.45
        plot_left, plot_top = left + g["lm"], top_in + g["top_m"]
        for i in range(n - 1):
            y = plot_top + (g["axis_hi"] - bars[i]["after"]) / span * g["plot_h"]
            x1 = plot_left + (i + 0.5) * g["cell_w"] + bar_w / 2
            x2 = plot_left + (i + 1.5) * g["cell_w"] - bar_w / 2
            _overlay_line(sb, x1, y, x2, y, _axis_line_color(sb), 0.75, "waterfall_connector", dash=True)
    return height


# ------------------------------------------------------------------ 2. doughnut

def estimate_doughnut_height(height_in: float | None = None, density: str = DEFAULT_DENSITY) -> float:
    return height_in if height_in is not None else DEFAULT_DOUGHNUT_HEIGHT_IN


def _norm_slices(slices) -> list[tuple[str, float]]:
    items = list(slices.items()) if isinstance(slices, dict) else [tuple(s) for s in slices]
    if not 1 <= len(items) <= MAX_DOUGHNUT_SLICES:
        raise ValueError(f"A doughnut takes 1 to {MAX_DOUGHNUT_SLICES} slices, got {len(items)}. "
                         "Group the tail into 'Other' or use a bar chart.")
    if any(v < 0 for _, v in items) or sum(v for _, v in items) <= 0:
        raise ValueError("Doughnut slice values must be non-negative and sum to more than zero.")
    return [(str(k), float(v)) for k, v in items]


def _doughnut_geometry(sb, slices, col_start, col_span, density, height_in, labels, ring_thickness):
    if labels not in ("legend", "outside", "inside"):
        raise ValueError("labels must be 'legend', 'outside' or 'inside'")
    if not 0.15 <= ring_thickness <= 0.7:
        raise ValueError("ring_thickness is the ring width as a fraction of the radius, 0.15 to 0.7")
    left, width = _frame(col_start, col_span)
    height = estimate_doughnut_height(height_in, density)
    pt = _label_pt(density)
    items = _norm_slices(slices)
    side_label_w = min(2.1, width * 0.28)
    if labels == "legend":
        side = min(height, width * 0.5)
        chart_left = left
    elif labels == "outside":
        side = max(1.2, min(height, width - 2 * side_label_w))
        chart_left = left + (width - side) / 2
    else:
        side = min(height, width)
        chart_left = left + (width - side) / 2
    return {"left": left, "width": width, "height": height, "pt": pt, "items": items, "side": side,
            "chart_left": chart_left, "label_w": side_label_w}


def add_doughnut(sb: SlideBuilder, top_in: float, slices, center_value: str | None = None,
                 center_caption: str | None = None, height_in: float | None = None,
                 col_start: int = 1, col_span: int = GRID_COLS, labels: str = "legend",
                 ring_thickness: float = 0.35, number_format: str = "#,##0", show: str = "pct",
                 density: str = DEFAULT_DENSITY) -> float:
    """Native doughnut (1 to 6 slices, theme.categorical palette, first slice at 12 o'clock) with a
    centre label drawn as text boxes. `slices` is {name: value} or [(name, value), ...].
    `ring_thickness` is the ring width as a fraction of the radius (0.35 default; the hole is the
    rest). `labels`: "legend" (side legend to the right of the ring, rows of name + value),
    "outside" (name + value text placed around the ring by angle) or "inside" (percentage labels
    on the ring, for thick rings only). `show` picks what the legend/outside text states:
    "pct", "value" or "both" (value formatted with `number_format`). A native doughnut cannot place
    data labels outside the ring (c:dLblPos is illegal there, PowerPoint calls the file damaged),
    so the legend and outside modes are text boxes: they do not follow later data edits."""
    if show not in ("pct", "value", "both"):
        raise ValueError("show must be 'pct', 'value' or 'both'")
    g = _doughnut_geometry(sb, slices, col_start, col_span, density, height_in, labels, ring_thickness)
    left, width, height, pt, items, side = g["left"], g["width"], g["height"], g["pt"], g["items"], g["side"]
    th = sb.theme
    pal = th.categorical
    colors = [pal[i % len(pal)] for i in range(len(items))]
    total = sum(v for _, v in items)
    chart_top = top_in + (height - side) / 2
    chart_left = g["chart_left"]

    cd = CategoryChartData()
    cd.categories = [k for k, _ in items]
    cd.add_series("Share", [v for _, v in items])
    gfx = sb.slide.shapes.add_chart(XL_CHART_TYPE.DOUGHNUT, Inches(chart_left), Inches(chart_top),
                                    Inches(side), Inches(side), cd)
    chart = gfx.chart
    _base_chart_style(sb, chart, pt)
    ser = chart.plots[0].series[0]
    for i, c in enumerate(colors):
        pf = ser.points[i].format
        _solid(pf, c)
        pf.line.color.rgb = th.background
        pf.line.width = Pt(1.5)
    root = chart._chartSpace
    root.find(".//" + qn("c:holeSize")).set("val", str(int(round((1 - ring_thickness) * 100))))
    margin = 0.02
    set_plot_layout(chart, margin, margin, 1 - 2 * margin, 1 - 2 * margin)
    if labels == "inside":
        for i, (k, v) in enumerate(items):
            fg = th.text_primary if _lum(colors[i]) > 160 else th.background
            _custom_label(sb, ser.points[i], _fmt_value(v / total, "0%"), None, fg, pt, bold=True)
    for e in list(root.iter(qn("c:dLblPos"))):  # defensive: never allowed inside a doughnut
        e.getparent().remove(e)
    _register_chart(sb, gfx, chart_left, chart_top, side, side)

    cx, cy = chart_left + side / 2, chart_top + side / 2
    outer_r = side * (1 - 2 * margin) / 2
    # LibreOffice ignores c:holeSize and draws a ~50% hole; size the centre text for the smaller of
    # the two so it fits in both renderers.
    hole_d = min(2 * outer_r * (1 - ring_thickness), 2 * outer_r * 0.52)

    if center_value:
        vsize = max(14.0, min(28 * density_factors(density)["font"], hole_d * 0.84 * 72 / (len(center_value) * 0.58)))
        vw = hole_d * 0.86
        vh = vsize * HEADING_LINE_HEIGHT_FACTOR / 72 + 0.04
        cap_pt = max(10.0, pt - 1) if center_caption else 0
        cw = hole_d * 0.78
        ch = estimate_text_block_height_in(center_caption, cap_pt, cw) if center_caption else 0.0
        block = vh + (SPACE_1_IN + ch if center_caption else 0.0)
        y0 = cy - block / 2
        sb.add_textbox(col_start, col_span, y0, vh, center_value, size_pt=vsize, color=th.heading_navy, bold=True,
                       align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, font=th.font_display,
                       line_height_factor=HEADING_LINE_HEIGHT_FACTOR, tag="doughnut_center_value",
                       left_in=cx - vw / 2, width_in=vw)
        if center_caption:
            sb.add_textbox(col_start, col_span, y0 + vh + SPACE_1_IN, ch, center_caption, size_pt=cap_pt,
                           color=_muted(sb), align=PP_ALIGN.CENTER, tag="doughnut_center_caption",
                           left_in=cx - cw / 2, width_in=cw)

    def _text(v: float) -> str:
        pct = _fmt_value(v / total, "0%")
        val = _fmt_value(v, number_format)
        return {"pct": pct, "value": val, "both": f"{val} ({pct})"}[show]

    if labels == "legend":
        row_h = max(0.36, pt * 1.9 / 72)
        x0 = chart_left + side + SPACE_3_IN * 2
        val_w = min(1.5, max(0.8, max(_text_w(_text(v), pt, True) for _, v in items) + 0.15))
        name_w = max(_text_w(k, pt) for k, _ in items) + 0.35
        block_top = top_in + (height - row_h * len(items)) / 2
        for i, (k, v) in enumerate(items):
            y = block_top + i * row_h
            sw = 0.16
            sb.add_rect(col_start, col_span, y + (row_h - sw) / 2, sw, fill=colors[i], tag="doughnut_legend_swatch",
                        left_in=x0, width_in=sw)
            sb.add_textbox(col_start, col_span, y, row_h, k, size_pt=pt, color=th.text_primary,
                           anchor=MSO_ANCHOR.MIDDLE, tag="doughnut_legend_name",
                           left_in=x0 + sw + SPACE_2_IN, width_in=name_w)
            sb.add_textbox(col_start, col_span, y, row_h, _text(v), size_pt=pt, color=th.text_primary, bold=True,
                           align=PP_ALIGN.RIGHT, anchor=MSO_ANCHOR.MIDDLE, tag="doughnut_legend_value",
                           left_in=x0 + sw + SPACE_2_IN + name_w, width_in=val_w)
    elif labels == "outside":
        lab_h = pt * 1.35 * 2 / 72 + 0.06
        placed = []  # (side, angle_y, item index)
        cum = 0.0
        for i, (k, v) in enumerate(items):
            mid = (cum + v / 2) / total * 2 * math.pi
            cum += v
            rr = outer_r + 0.14
            placed.append({"i": i, "right": math.sin(mid) >= 0,
                           "x": cx + rr * math.sin(mid),
                           "y": cy - rr * math.cos(mid) - math.cos(mid) * lab_h / 2})
        for right in (True, False):
            col = sorted((p for p in placed if p["right"] == right), key=lambda p: p["y"])
            for j, p in enumerate(col):  # push down any label that would touch the one above
                if j and p["y"] - col[j - 1]["y"] < lab_h + 0.04:
                    p["y"] = col[j - 1]["y"] + lab_h + 0.04
            over = (col[-1]["y"] + lab_h / 2) - (top_in + height) if col else 0
            if over > 0:  # ran off the bottom: shift the whole column up
                for p in col:
                    p["y"] -= over
        for p in placed:
            k, v = items[p["i"]]
            w = g["label_w"]
            x = p["x"] if p["right"] else p["x"] - w
            sb.add_textbox(col_start, col_span, p["y"] - lab_h / 2, lab_h, f"**{k}**\n{_text(v)}", size_pt=pt,
                           color=th.text_primary, align=PP_ALIGN.LEFT if p["right"] else PP_ALIGN.RIGHT,
                           anchor=MSO_ANCHOR.MIDDLE, tag="doughnut_label", left_in=x, width_in=w)
    return height


# ------------------------------------------------------------------ 3. diverging bars

def _norm_items(items) -> list[tuple[str, float]]:
    out = list(items.items()) if isinstance(items, dict) else [tuple(i) for i in items]
    if not out:
        raise ValueError("diverging bars need at least one item")
    return [(str(k), float(v)) for k, v in out]


def estimate_diverging_bars_height(n_items: int, density: str = DEFAULT_DENSITY, has_marker: bool = False,
                                   height_in: float | None = None) -> float:
    """Content-sized: one row per item (row pitch scales with density) plus a little air, and a header
    strip when a base-case marker label is shown."""
    if height_in is not None:
        return height_in
    f = density_factors(density)["font"]
    return n_items * DIVERGING_ROW_PITCH_IN * f + 0.2 + (0.32 if has_marker else 0.0)


def _diverging_geometry(sb, items, col_start, col_span, density, height_in, marker_value, marker_label,
                        number_format, sort):
    left, width = _frame(col_start, col_span)
    pt = _label_pt(density)
    its = _norm_items(items)
    if sort == "abs":
        its = sorted(its, key=lambda kv: -abs(kv[1]))
    elif sort not in (None, "none"):
        raise ValueError("sort must be None or 'abs'")
    has_marker = marker_value is not None
    height = estimate_diverging_bars_height(len(its), density, has_marker and bool(marker_label), height_in)
    cat_w = min(width * 0.38, max(_text_w(k, pt) for k, _ in its) + 0.2)
    header = 0.32 if (has_marker and marker_label) else SPACE_2_IN
    plot_left_m, right_m, bottom_m = cat_w, SPACE_2_IN, SPACE_2_IN
    plot_w, plot_h = width - plot_left_m - right_m, height - header - bottom_m
    vals = [v for _, v in its] + [0.0] + ([marker_value] if has_marker else [])
    vmin, vmax = min(vals), max(vals)
    core = max(vmax - vmin, 1e-9)
    sample = [_fmt_value(v, number_format.split(";")[0] if ";" not in number_format else number_format, signed=True)
              for _, v in its]
    lab_in = max(_text_w(s, pt, True) for s in sample) + 0.16
    pad_lo = lab_in if any(v < 0 for _, v in its) else 0.05
    pad_hi = lab_in if any(v >= 0 for _, v in its) else 0.05
    u = core / max(plot_w - pad_lo - pad_hi, 1.0)
    return {"left": left, "width": width, "height": height, "pt": pt, "items": its,
            "plot_left_m": plot_left_m, "right_m": right_m, "header": header, "bottom_m": bottom_m,
            "plot_w": plot_w, "plot_h": plot_h, "axis_lo": vmin - pad_lo * u, "axis_hi": vmax + pad_hi * u}


def add_diverging_bars(sb: SlideBuilder, top_in: float, items, height_in: float | None = None,
                       col_start: int = 1, col_span: int = GRID_COLS, number_format: str = "+#,##0;-#,##0;0",
                       marker_value: float | None = None, marker_label: str | None = None,
                       sort: str | None = None, positive_color: RGBColor | None = None,
                       negative_color: RGBColor | None = None, density: str = DEFAULT_DENSITY) -> float:
    """Native horizontal bar chart around a zero axis (two series, "Positive" and "Negative", overlap
    100 so they share one row). `items` is {label: value} or [(label, value), ...], drawn top to
    bottom in the given order (`sort="abs"` orders by size, the tornado look). Category labels sit at
    the left edge; value labels sit at the bar ends, formatted by `number_format` (an Excel format
    with optional +/-/zero sections). Positive bars use theme.semantic_positive, negative bars
    theme.semantic_negative (override with the *_color arguments). `marker_value` draws a dashed
    vertical base-case line with an optional `marker_label` above it (an overlay shape: it does not
    follow later data edits). Height is content-sized unless `height_in` is given."""
    g = _diverging_geometry(sb, items, col_start, col_span, density, height_in, marker_value, marker_label,
                            number_format, sort)
    left, width, height, pt, its = g["left"], g["width"], g["height"], g["pt"], g["items"]
    th = sb.theme
    pos_c, neg_c = positive_color or th.semantic_positive, negative_color or th.semantic_negative

    cd = CategoryChartData()
    cd.categories = [k for k, _ in its]
    cd.add_series("Positive", [v if v >= 0 else None for _, v in its])
    cd.add_series("Negative", [v if v < 0 else None for _, v in its])
    gfx = sb.slide.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(left), Inches(top_in),
                                    Inches(width), Inches(height), cd)
    chart = gfx.chart
    _base_chart_style(sb, chart, pt)
    plot = chart.plots[0]
    plot.overlap = 100
    plot.gap_width = 40
    plot.vary_by_categories = False
    for ser, c in zip(plot.series, (pos_c, neg_c)):
        _solid(ser.format, c)
        ser.format.line.fill.background()
        ser.invert_if_negative = False
        dl = ser.data_labels
        dl.show_value = True
        dl.number_format = number_format
        dl.number_format_is_linked = False
        dl.position = XL_LABEL_POSITION.OUTSIDE_END
        dl.font.size = Pt(pt)
        dl.font.bold = True
        dl.font.name = th.font_body
        dl.font.color.rgb = th.text_primary
    ca, va = chart.category_axis, chart.value_axis
    _style_axis(sb, ca, pt)
    ca.reverse_order = True            # first item at the top
    ca.tick_label_position = XL_TICK_LABEL_POSITION.LOW   # labels at the left edge, not on the zero line
    ca.tick_labels.font.color.rgb = th.text_primary
    _style_axis(sb, va, pt, visible=False)
    va.minimum_scale, va.maximum_scale = g["axis_lo"], g["axis_hi"]
    set_plot_layout(chart, g["plot_left_m"] / width, g["header"] / height, g["plot_w"] / width,
                    g["plot_h"] / height)
    _register_chart(sb, gfx, left, top_in, width, height)

    if marker_value is not None:
        span = g["axis_hi"] - g["axis_lo"]
        x = left + g["plot_left_m"] + (marker_value - g["axis_lo"]) / span * g["plot_w"]
        y0, y1 = top_in + g["header"], top_in + g["header"] + g["plot_h"]
        _overlay_line(sb, x, y0, x, y1, th.heading_navy, 1.25, "diverging_marker", dash=True)
        if marker_label:
            w = max(1.2, _text_w(marker_label, pt, True) + 0.2)
            sb.add_textbox(col_start, col_span, top_in, g["header"] - 0.02, marker_label, size_pt=pt,
                           color=th.heading_navy, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.BOTTOM,
                           tag="diverging_marker_label", left_in=x - w / 2, width_in=w)
    return height


# ------------------------------------------------------------------ 4. labelled scatter

def estimate_scatter_height(height_in: float | None = None, density: str = DEFAULT_DENSITY) -> float:
    return height_in if height_in is not None else DEFAULT_SCATTER_HEIGHT_IN


def _norm_points(points) -> list[tuple[str, float, float]]:
    out = []
    for p in points:
        if isinstance(p, dict):
            out.append((str(p["label"]), float(p["x"]), float(p["y"])))
        else:
            label, x, y = p
            out.append((str(label), float(x), float(y)))
    if not out:
        raise ValueError("scatter needs at least one point")
    return out


def _rect_overlap(a, b) -> float:
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    return w * h if w > 0 and h > 0 else 0.0


def _place_labels(pts_in, texts, highlight_idx, pt, plot_rect, line_in, radii, fixed=()):
    """Greedy label nudging: for each point (busiest and highlighted first) try RIGHT, LEFT, ABOVE,
    BELOW and keep the first candidate whose estimated text box clears every marker, every already
    placed label, the line series and the plot edge; otherwise keep the least-overlapping one.
    `radii` is each marker's radius, `fixed` are pre-placed label rects (e.g. the line's own label).
    Inches throughout. Returns {point index: XL_LABEL_POSITION}."""
    n = len(pts_in)
    gap = 0.05
    tw = [_text_w(t, pt, True) + 0.04 for t in texts]
    th_ = pt * 1.3 / 72.0

    def rect(i, pos):
        x, y = pts_in[i]
        marker_r = radii[i]
        if pos == XL_LABEL_POSITION.RIGHT:
            return (x + marker_r + gap, y - th_ / 2, x + marker_r + gap + tw[i], y + th_ / 2)
        if pos == XL_LABEL_POSITION.LEFT:
            return (x - marker_r - gap - tw[i], y - th_ / 2, x - marker_r - gap, y + th_ / 2)
        if pos == XL_LABEL_POSITION.ABOVE:
            return (x - tw[i] / 2, y - marker_r - gap - th_, x + tw[i] / 2, y - marker_r - gap)
        return (x - tw[i] / 2, y + marker_r + gap, x + tw[i] / 2, y + marker_r + gap + th_)

    order = sorted(range(n), key=lambda i: (i != highlight_idx,
                   -sum(1 for j in range(n) if j != i and math.dist(pts_in[i], pts_in[j]) < 1.2)))
    obstacles = [(x - r, y - r, x + r, y + r) for (x, y), r in zip(pts_in, radii)]
    obstacles += [(x - 0.03, y - 0.03, x + 0.03, y + 0.03) for x, y in line_in]
    placed, choice = list(fixed), {}
    cands = (XL_LABEL_POSITION.RIGHT, XL_LABEL_POSITION.LEFT, XL_LABEL_POSITION.ABOVE, XL_LABEL_POSITION.BELOW)
    for i in order:
        best, best_cost = None, None
        for pos in cands:
            r = rect(i, pos)
            cost = sum(_rect_overlap(r, o) for k, o in enumerate(obstacles) if k != i) \
                + sum(_rect_overlap(r, o) for o in placed)
            out = max(0, plot_rect[0] - r[0]) + max(0, r[2] - plot_rect[2]) \
                + max(0, plot_rect[1] - r[1]) + max(0, r[3] - plot_rect[3])
            cost += out * 5
            if best_cost is None or cost < best_cost - 1e-9:
                best, best_cost = pos, cost
            if cost == 0:
                break
        choice[i] = best
        placed.append(rect(i, best))
    return choice


def add_scatter_labeled(sb: SlideBuilder, top_in: float, points: list, x_title: str | None = None,
                        y_title: str | None = None, highlight: str | int | None = None,
                        line: list | None = None, line_label: str | None = None,
                        line_smooth: bool = False, x_format: str = "General", y_format: str = "General",
                        height_in: float | None = None, col_start: int = 1, col_span: int = GRID_COLS,
                        density: str = DEFAULT_DENSITY) -> float:
    """Native XY scatter with a text label on every point. `points` is [(label, x, y), ...] or
    [{"label","x","y"}, ...]. `highlight` (a label or an index) draws that point larger in
    theme.accent with a bold label; the others are muted grey-blue. `line` is an optional second
    series of (x, y) pairs, sorted by x, drawn as a smooth-or-straight theme.heading_navy curve (for
    example an efficient frontier) with `line_label` as a native label on its last point. Axis titles
    and number formats are optional. Labels are nudged to RIGHT / LEFT / ABOVE / BELOW of their marker
    so that they avoid markers, each other and the line; they are native data labels, so they move
    with their points when the chart is edited (the nudge choice does not re-run)."""
    left, width = _frame(col_start, col_span)
    height = estimate_scatter_height(height_in, density)
    pt = _label_pt(density)
    th = sb.theme
    pts = _norm_points(points)
    hi_idx = None
    if isinstance(highlight, int):
        hi_idx = highlight
    elif isinstance(highlight, str):
        hi_idx = next((i for i, p in enumerate(pts) if p[0] == highlight), None)
        if hi_idx is None:
            raise ValueError(f"highlight '{highlight}' is not a point label")
    line_pts = [(float(a), float(b)) for a, b in line] if line else []

    xs = [p[1] for p in pts] + [a for a, _ in line_pts]
    ys = [p[2] for p in pts] + [b for _, b in line_pts]
    xr, yr = max(xs) - min(xs) or 1.0, max(ys) - min(ys) or 1.0
    xlo, xhi, xstep = _nice_scale(min(xs) - 0.06 * xr, max(xs) + 0.06 * xr)
    ylo, yhi, ystep = _nice_scale(min(ys) - 0.08 * yr, max(ys) + 0.10 * yr)

    lm = (0.62 if not y_title else 0.62 + pt * 1.5 / 72)
    bm = (0.34 if not x_title else 0.34 + pt * 1.5 / 72) + 0.04
    tm, rm = SPACE_2_IN, 0.3
    pw, ph = width - lm - rm, height - tm - bm
    px0, py0 = left + lm, top_in + tm
    to_in = lambda x, y: (px0 + (x - xlo) / (xhi - xlo) * pw, py0 + (yhi - y) / (yhi - ylo) * ph)

    cd = XyChartData()
    s1 = cd.add_series("Points")
    for _, x, y in pts:
        s1.add_data_point(x, y)
    if line_pts:
        s2 = cd.add_series(line_label or "Line")
        for x, y in line_pts:
            s2.add_data_point(x, y)
    gfx = sb.slide.shapes.add_chart(XL_CHART_TYPE.XY_SCATTER, Inches(left), Inches(top_in),
                                    Inches(width), Inches(height), cd)
    chart = gfx.chart
    _base_chart_style(sb, chart, pt)
    plot = chart.plots[0]
    muted_pt = th.neutral[1] if len(th.neutral) > 1 else _muted(sb)
    base_color = muted_pt if hi_idx is not None else th.accent
    ser = plot.series[0]
    ser.format.line.fill.background()
    ser.marker.style = XL_MARKER_STYLE.CIRCLE
    ser.marker.size = 10
    _solid(ser.marker.format, base_color)
    ser.marker.format.line.color.rgb = th.background
    if hi_idx is not None:
        pm = ser.points[hi_idx].marker
        pm.style = XL_MARKER_STYLE.CIRCLE
        pm.size = 14
        _solid(pm.format, th.accent)
        pm.format.line.color.rgb = th.background
    if line_pts:
        s = plot.series[1]
        s.format.line.color.rgb = th.heading_navy
        s.format.line.width = Pt(2.25)
        s.marker.style = XL_MARKER_STYLE.NONE
        s.smooth = bool(line_smooth)
        if line_label:
            _custom_label(sb, s.points[len(line_pts) - 1], line_label, XL_LABEL_POSITION.ABOVE,
                          th.heading_navy, pt, bold=True)

    # Labels, nudged. Dense line polyline sampled so labels avoid the curve too.
    line_in = []
    for (a, b), (c, d) in zip(line_pts, line_pts[1:]):
        for t in (0, 0.25, 0.5, 0.75):
            line_in.append(to_in(a + (c - a) * t, b + (d - b) * t))
    if line_pts:
        line_in.append(to_in(*line_pts[-1]))
    pts_in = [to_in(x, y) for _, x, y in pts]
    plot_rect = (px0, py0, px0 + pw, py0 + ph)
    fixed = []
    if line_pts and line_label:  # reserve the line's own label (above its last point)
        lx, ly = to_in(*line_pts[-1])
        lw = _text_w(line_label, pt, True) + 0.06
        fixed.append((lx - lw / 2, ly - 0.05 - pt * 1.3 / 72, lx + lw / 2, ly - 0.05))
    radii = [0.10 if i == hi_idx else 0.07 for i in range(len(pts))]
    choice = _place_labels(pts_in, [p[0] for p in pts], hi_idx, pt, plot_rect, line_in, radii, fixed)
    for i, (label, _, _) in enumerate(pts):
        is_hi = i == hi_idx
        _custom_label(sb, ser.points[i], label, choice[i],
                      th.accent if is_hi else th.text_primary, pt, bold=is_hi)

    ca, va = chart.category_axis, chart.value_axis   # python-pptx: category_axis is the X value axis
    for ax, lo, hi, step, fmt, title in ((ca, xlo, xhi, xstep, x_format, x_title),
                                         (va, ylo, yhi, ystep, y_format, y_title)):
        _style_axis(sb, ax, pt, fmt=None if fmt == "General" else fmt)
        ax.minimum_scale, ax.maximum_scale, ax.major_unit = lo, hi, step
        if title:
            ax.has_title = True
            tf = ax.axis_title.text_frame
            tf.text = title
            r = tf.paragraphs[0].runs[0]
            r.font.size = Pt(pt)
            r.font.bold = False
            r.font.name = th.font_body
            r.font.color.rgb = _muted(sb)
    ca.tick_label_position = XL_TICK_LABEL_POSITION.LOW
    va.tick_label_position = XL_TICK_LABEL_POSITION.LOW
    set_plot_layout(chart, lm / width, tm / height, pw / width, ph / height)
    _register_chart(sb, gfx, left, top_in, width, height)
    return height
