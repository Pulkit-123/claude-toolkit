"""Infographic kit: reusable native-shape helpers promoted from a proven python-pptx deck.

These are thin, free functions over python-pptx (they do NOT use the SlideBuilder/theme grid in
core.py). Use them for hand-placed infographic slides: dotted-arc process, pyramid, four-quadrant
cycle, floating (waterfall) bars, KPI tiles, flat tables, native chart styling, fade-in
animations, and a PowerPoint-compatibility pass.

Conventions
-----------
* All positions and sizes are in INCHES on a 13.333 x 7.5 in slide. (x, y) is the top-left of a
  shape unless a function says (cx, cy) = centre.
* Angles are in degrees, measured CLOCKWISE from 3 o'clock (so 90 = 6 o'clock, 270 = 12 o'clock).
* Text is given as `paras`: a list whose items are either a plain str (one paragraph) or a list
  of (text, opts) runs. opts keys: "s" size pt, "b" bold, "i" italic, "c" RGBColor.
* Colours come from a `Palette` (default navy / blue / teal / coral / mint). Pass `pal=Palette(...)`
  to restyle everything, or pass explicit colours per call.
* Shape names: pass `tag="something"` to name a shape `something::<index>`, which is the naming
  qa/geometry_check.py reads. Untagged shapes keep python-pptx's default names and are ignored by
  that checker (see its docstring for what it assumes about the DSL's layout zones).
  The composite functions (process_arc, pyramid, cycle_quadrants, floating_bars, glyph) take a
  tag PREFIX instead and name each part `<prefix>_<part>::<index>`. The checker has the parts
  registered for these conventional prefixes, so use exactly these (any other prefix is simply
  not checked; `geometry_check.py --unregistered-tags` will list it):
      process_arc(..., tag="process_arc")   pyramid(..., tag="pyramid")
      cycle_quadrants(..., tag="cycle")     floating_bars(..., tag="fbar")
      glyph(..., tag="glyph")
  Rotated shapes (the cycle arrowheads) are measured by their unrotated frame in the checker.

Ordering when finishing a deck: call make_powerpoint_safe(prs) FIRST (it may renumber shape ids),
then FadeInAnimator.apply(prs) (it targets final ids), then prs.save(). finalize_deck() does both.
"""

from __future__ import annotations

import io
import math
from dataclasses import dataclass

from PIL import Image
from pptx.chart.data import XyChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION, XL_MARKER_STYLE, XL_TICK_LABEL_POSITION
from pptx.enum.dml import MSO_LINE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml import parse_xml
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

from .userdata import ICON_PNG_DIR, missing_icon

ICON_DIR = ICON_PNG_DIR


@dataclass(frozen=True)
class Palette:
    """Colour and font tokens. Defaults are a navy / blue / teal / coral / mint scheme."""
    navy: RGBColor = RGBColor(0x19, 0x28, 0x90)
    blue: RGBColor = RGBColor(0x24, 0x5F, 0xFF)
    mint: RGBColor = RGBColor(0x80, 0xED, 0xD9)
    teal: RGBColor = RGBColor(0x0F, 0x8F, 0x7E)
    coral: RGBColor = RGBColor(0xC8, 0x4B, 0x31)
    dark: RGBColor = RGBColor(0x2E, 0x3B, 0x42)    # body text
    grey: RGBColor = RGBColor(0x5D, 0x6F, 0x7A)    # secondary text
    mid: RGBColor = RGBColor(0x95, 0xA9, 0xB4)     # rules, connectors, axes
    light: RGBColor = RGBColor(0xE6, 0xEB, 0xEE)   # light tile / gridline
    pale: RGBColor = RGBColor(0xF4, 0xF8, 0xFA)    # card background
    white: RGBColor = RGBColor(0xFF, 0xFF, 0xFF)
    font: str = "Arial"


DEFAULT_PALETTE = Palette()


# ---------------------------------------------------------------- internals

def _no_style(sh):
    """Drop p:style so theme line/fill/effect refs cannot add outlines or shadows."""
    st = sh._element.find(qn("p:style"))
    if st is not None:
        sh._element.remove(st)


def _tag(prefix, part):
    """`prefix_part` when a composite was given a tag prefix, else None (shape stays untagged)."""
    return f"{prefix}_{part}" if prefix else None


def _name(s, sh, tag):
    """Name a shape `tag::index` (the geometry_check convention) when a tag is given."""
    if tag:
        sh.name = f"{tag}::{len(s.shapes) - 1}"
    return sh


# ---------------------------------------------------------------- text and basic shapes

def fill_text(tf, paras, size=12, color=None, bold=False, align=None, space=2, pal=DEFAULT_PALETTE):
    """Fill a text frame. paras: list of str, or list of [(text, opts)] runs (see module docstring)."""
    color = pal.dark if color is None else color
    tf.word_wrap = True
    for i, item in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        for text, o in ([(item, {})] if isinstance(item, str) else item):
            r = p.add_run()
            r.text = text
            f = r.font
            f.name = pal.font
            f.size = Pt(o.get("s", size))
            f.bold = o.get("b", bold)
            f.italic = o.get("i", False)
            f.color.rgb = o.get("c", color)
        p.alignment = align if align is not None else PP_ALIGN.LEFT
        p.space_after = Pt(space)


def box(s, x, y, w, h, paras=None, size=12, color=None, bold=False, fill=None, line=None, align=None,
        anchor=MSO_ANCHOR.TOP, margin=0.08, space=2, shape=MSO_SHAPE.RECTANGLE, lw=0.75,
        pal=DEFAULT_PALETTE, tag=None):
    """Flat shape (default rectangle) with optional fill, outline and text. No theme style or shadow.

    x, y, w, h in inches. fill/line None means none. margin = left/right text inset in inches.
    """
    sh = s.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    _no_style(sh)
    if fill is None:
        sh.fill.background()
    else:
        sh.fill.solid()
        sh.fill.fore_color.rgb = fill
    if line is None:
        sh.line.fill.background()
    else:
        sh.line.color.rgb = line
        sh.line.width = Pt(lw)
    tf = sh.text_frame
    tf.margin_left = tf.margin_right = Inches(margin)
    tf.margin_top = tf.margin_bottom = Inches(0.03)
    tf.vertical_anchor = anchor
    tf.word_wrap = True
    if paras:
        fill_text(tf, paras, size, color, bold, align, space, pal)
    return _name(s, sh, tag)


def line(s, x1, y1, x2, y2, color=None, width=1.0, dash=False, arrow=False, pal=DEFAULT_PALETTE, tag=None):
    """Straight connector from (x1, y1) to (x2, y2) in inches; optional dash and triangle arrowhead at the END."""
    color = pal.mid if color is None else color
    ln = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    _no_style(ln)
    ln.line.color.rgb = color
    ln.line.width = Pt(width)
    if dash:
        ln.line.dash_style = MSO_LINE.DASH
    if arrow:
        lnx = ln.line._get_or_add_ln()
        tail = lnx.makeelement(qn("a:tailEnd"), {"type": "triangle", "w": "med", "len": "med"})
        lnx.append(tail)
    return _name(s, ln, tag)


def icon_names() -> list[str]:
    """Names usable with icon(): your own PNG masks in <user folder>/icons (none are shipped)."""
    return sorted(p.stem for p in ICON_DIR.glob("*.png"))


def icon(s, name, x, y, size, color=None, pal=DEFAULT_PALETTE, tag=None):
    """Place a square icon (your own alpha-mask PNG, <user folder>/icons/<name>.png) recoloured to `color`.

    A name that is not installed draws a plain dot of the same colour and prints a message.

    (x, y) top-left, size = side in inches. See icon_names() for available names.
    """
    color = pal.navy if color is None else color
    path = ICON_DIR / f"{name}.png"
    if not path.exists():
        missing_icon(name)
        d = size * 0.45
        dot = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x + (size - d) / 2), Inches(y + (size - d) / 2),
                                 Inches(d), Inches(d))
        _no_style(dot)
        dot.fill.solid()
        dot.fill.fore_color.rgb = color
        dot.line.fill.background()
        return _name(s, dot, tag)
    with Image.open(path) as src:
        mask = src.convert("RGBA").getchannel("A")
    im = Image.new("RGBA", mask.size, tuple(color) + (0,))
    im.putalpha(mask)
    buf = io.BytesIO()
    im.save(buf, "PNG")
    buf.seek(0)
    return _name(s, s.shapes.add_picture(buf, Inches(x), Inches(y), Inches(size), Inches(size)), tag)


def poly(s, pts, fill, line_col=None, tag=None):
    """Closed freeform polygon. pts = [(x, y), ...] in inches, at least 3 points. Solid fill."""
    fb = s.shapes.build_freeform(Inches(pts[0][0]), Inches(pts[0][1]), scale=1.0)
    fb.add_line_segments([(Inches(a), Inches(b)) for a, b in pts[1:]], close=True)
    sh = fb.convert_to_shape()
    _no_style(sh)
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill
    if line_col is None:
        sh.line.fill.background()
    else:
        sh.line.color.rgb = line_col
    return _name(s, sh, tag)


def arc(s, cx, cy, d, start, end, color, width=1.75, dash=True, tag=None):
    """Open arc of a circle centred (cx, cy) with diameter d (inches).

    start/end are degrees CLOCKWISE from 3 o'clock; the arc is drawn clockwise from start to end.
    width in points; dash=True gives a dashed stroke.
    """
    sh = s.shapes.add_shape(MSO_SHAPE.ARC, Inches(cx - d / 2), Inches(cy - d / 2), Inches(d), Inches(d))
    _no_style(sh)
    sh.adjustments[0] = start * 0.6   # python-pptx normalises ARC adjustments so that 1.0 = 60000 = 1 degree
    sh.adjustments[1] = end * 0.6
    sh.fill.background()
    sh.line.color.rgb = color
    sh.line.width = Pt(width)
    if dash:
        sh.line.dash_style = MSO_LINE.DASH
    return _name(s, sh, tag)


def glyph(s, kind, cx, cy, d, fill=None, ink=None, pal=DEFAULT_PALETTE, tag=None):
    """Round badge (centre cx, cy; diameter d) with a pictogram.

    kind: "house", "car", "rings", "cup" (drawn from native shapes) or any icon name from icon_names().
    tag: prefix (use "glyph"); the badge is `<tag>_badge`, the overlapping pictogram pieces `<tag>_part`.
    """
    tb, tp = _tag(tag, "badge"), _tag(tag, "part")
    fill = pal.navy if fill is None else fill
    ink = pal.white if ink is None else ink
    box(s, cx - d / 2, cy - d / 2, d, d, fill=fill, shape=MSO_SHAPE.OVAL, tag=tb)
    u = d / 10.0
    if kind == "house":
        poly(s, [(cx - 3.4 * u, cy - 0.5 * u), (cx, cy - 3.6 * u), (cx + 3.4 * u, cy - 0.5 * u)], ink, tag=tp)
        box(s, cx - 2.4 * u, cy - 0.5 * u, 4.8 * u, 3.4 * u, fill=ink, tag=tp)
        box(s, cx - 0.65 * u, cy + 1.0 * u, 1.3 * u, 1.9 * u, fill=fill, tag=tp)
    elif kind == "car":
        poly(s, [(cx - 2.2 * u, cy - 0.5 * u), (cx - 1.3 * u, cy - 2.4 * u), (cx + 1.3 * u, cy - 2.4 * u), (cx + 2.2 * u, cy - 0.5 * u)], ink, tag=tp)
        box(s, cx - 3.6 * u, cy - 0.7 * u, 7.2 * u, 2.2 * u, fill=ink, shape=MSO_SHAPE.ROUNDED_RECTANGLE, tag=tp)
        for dx in (-2.0, 2.0):
            box(s, cx + (dx - 0.9) * u, cy + 0.7 * u, 1.8 * u, 1.8 * u, fill=ink, line=fill, shape=MSO_SHAPE.OVAL, lw=1.5, tag=tp)
    elif kind == "rings":
        for dx in (-1.35, 1.35):
            box(s, cx + (dx - 2.0) * u, cy - 2.0 * u, 4.0 * u, 4.0 * u, line=ink, shape=MSO_SHAPE.OVAL, lw=2.25, tag=tp)
    elif kind == "cup":
        poly(s, [(cx - 2.6 * u, cy - 1.8 * u), (cx + 2.2 * u, cy - 1.8 * u), (cx + 1.6 * u, cy + 2.4 * u), (cx - 2.0 * u, cy + 2.4 * u)], ink, tag=tp)
        box(s, cx + 1.7 * u, cy - 1.2 * u, 1.9 * u, 2.0 * u, line=ink, shape=MSO_SHAPE.OVAL, lw=2.0, tag=tp)
    else:
        icon(s, kind, cx - 0.32 * d, cy - 0.32 * d, 0.64 * d, ink, pal, tag=tp)


# ---------------------------------------------------------------- tiles and tables

def stat_tile(s, x, y, w, h, big, label, fill=None, bcol=None, lcol=None, bs=30, ls=11, pal=DEFAULT_PALETTE, tag=None):
    """KPI tile: a big number (size bs) over a small label (size ls), centred on a filled rectangle."""
    fill = pal.navy if fill is None else fill
    bcol = pal.mint if bcol is None else bcol
    lcol = pal.white if lcol is None else lcol
    return box(s, x, y, w, h, [[(big, {"b": True, "s": bs, "c": bcol})], [(label, {"s": ls, "c": lcol})]],
               fill=fill, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, space=0, pal=pal, tag=tag)


def flat_table(s, x, y, w, col_w, rows, row_h=0.34, size=11, header=True, hl=(), bold_rows=(), left_cols=(0,),
               hl_fill=None, pal=DEFAULT_PALETTE, tag=None):
    """Flat styled table: coloured header row, zebra body, optional highlighted rows.

    rows = list of lists of cell values (str() applied); col_w = column widths in inches (should sum to w);
    hl = row indexes to highlight (filled with hl_fill, bold); bold_rows = row indexes to bold;
    left_cols = columns left-aligned (others centred). Returns the pptx table.
    """
    hl_fill = pal.mint if hl_fill is None else hl_fill
    gs = s.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(w), Inches(row_h * len(rows)))
    _name(s, gs, tag)
    tbl = gs.table
    pr = tbl._tbl.tblPr
    for a in ("firstRow", "bandRow"):
        pr.set(a, "0")
    sid = pr.find(qn("a:tableStyleId"))
    if sid is not None:
        sid.text = "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"  # "No Style, No Grid"
    for j, cw in enumerate(col_w):
        tbl.columns[j].width = Inches(cw)
    for i, row in enumerate(rows):
        tbl.rows[i].height = Inches(row_h)
        for j, val in enumerate(row):
            c = tbl.cell(i, j)
            c.margin_left = c.margin_right = Inches(0.07)
            c.margin_top = c.margin_bottom = Inches(0.02)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            hdr = header and i == 0
            c.fill.solid()
            c.fill.fore_color.rgb = pal.navy if hdr else (hl_fill if i in hl else (pal.pale if i % 2 == 0 else pal.white))
            fill_text(c.text_frame, [str(val)], size=size, color=pal.white if hdr else pal.dark,
                      bold=hdr or i in hl or i in bold_rows,
                      align=PP_ALIGN.LEFT if j in left_cols else PP_ALIGN.CENTER, space=0, pal=pal)
    return tbl


# ---------------------------------------------------------------- native chart styling

def style_chart(ch, size=11, pal=DEFAULT_PALETTE):
    """Base chart text: font, size, colour; no chart title."""
    ch.font.size = Pt(size)
    ch.font.name = pal.font
    ch.font.color.rgb = pal.dark
    ch.has_title = False


def style_axis(ax, lo=None, hi=None, fmt=None, grid=False, step=None, visible=True, pal=DEFAULT_PALETTE):
    """Axis scale (lo, hi, step), tick-label number format, optional light gridlines, axis line colour."""
    if lo is not None:
        ax.minimum_scale = lo
    if hi is not None:
        ax.maximum_scale = hi
    if step:
        ax.major_unit = step
    if fmt:
        ax.tick_labels.number_format = fmt
        ax.tick_labels.number_format_is_linked = False
    ax.has_major_gridlines = grid
    if grid:
        ax.major_gridlines.format.line.color.rgb = pal.light
    ax.format.line.color.rgb = pal.mid
    ax.visible = visible


def solid_fill(fmt, color):
    """Solid-fill any python-pptx format object (a series, a point, a marker)."""
    fmt.fill.solid()
    fmt.fill.fore_color.rgb = color


def label_point(pt, text, pos=XL_LABEL_POSITION.OUTSIDE_END, color=None, size=11, bold=True, pal=DEFAULT_PALETTE):
    """Custom text data label on one chart point (e.g. series.points[3])."""
    color = pal.dark if color is None else color
    dl = pt.data_label
    dl.has_text_frame = True
    dl.text_frame.text = text
    dl.position = pos
    for r in dl.text_frame.paragraphs[0].runs:
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.color.rgb = color
        r.font.name = pal.font


def style_line_series(ser, color, width=2.0, dash=False, marker=None, msize=9):
    """Straight (unsmoothed) line series. marker=None hides markers, else an XL_MARKER_STYLE value."""
    ser.smooth = False
    f = ser.format.line
    f.color.rgb = color
    f.width = Pt(width)
    if dash:
        f.dash_style = MSO_LINE.DASH
    if marker is None:
        ser.marker.style = XL_MARKER_STYLE.NONE
    else:
        ser.marker.style = marker
        ser.marker.size = msize
        solid_fill(ser.marker.format, color)
        ser.marker.format.line.color.rgb = color


def xy_line_chart(s, x, y, w, h, series, xmin, xmax, xstep, ylo, yhi, ystep, pal=DEFAULT_PALETTE, tag=None):
    """Native line chart on a true numeric x axis (e.g. decimal years). Box (x, y, w, h) in inches.

    series: [(name, [(x_value, y_value), ...], RGBColor, line_width_pt)]. Legend on top. Returns the chart.
    """
    data = XyChartData()
    for name, pts, _, _ in series:
        se = data.add_series(name)
        for a, b in pts:
            se.add_data_point(a, b)
    gf = s.shapes.add_chart(XL_CHART_TYPE.XY_SCATTER_LINES_NO_MARKERS, Inches(x), Inches(y), Inches(w), Inches(h), data)
    _name(s, gf, tag)
    ch = gf.chart
    style_chart(ch, 10, pal)
    ch.has_legend = True
    ch.legend.position = XL_LEGEND_POSITION.TOP
    ch.legend.include_in_layout = False
    for i, (_, _, col, wd) in enumerate(series):
        style_line_series(ch.plots[0].series[i], col, wd)
    style_axis(ch.value_axis, ylo, yhi, "0", grid=True, step=ystep, pal=pal)
    style_axis(ch.category_axis, xmin, xmax, "0", step=xstep, pal=pal)
    ch.category_axis.tick_label_position = XL_TICK_LABEL_POSITION.LOW
    return ch


def set_plot_layout(ch, fx, fy, fw, fh):
    """Pin the INNER plot area to fractions (0 to 1) of the chart frame: left, top, width, height.

    Lets you line up shapes drawn behind or over the chart with data coordinates:
    plot_left_in = frame_x + fx * frame_w, and so on.
    """
    pa = ch._chartSpace.find(".//" + qn("c:plotArea"))
    lay = pa.find(qn("c:layout"))
    if lay is None:
        lay = pa.makeelement(qn("c:layout"), {})
        pa.insert(0, lay)
    ml = lay.makeelement(qn("c:manualLayout"), {})
    lay.append(ml)
    for tag, val in [("layoutTarget", "inner"), ("xMode", "edge"), ("yMode", "edge"), ("x", fx), ("y", fy), ("w", fw), ("h", fh)]:
        ml.append(ml.makeelement(qn("c:" + tag), {"val": str(val)}))


def clear_chart_background(ch):
    """Transparent chart and plot area, so shapes placed behind the chart (reference bands) show through."""
    cs = ch._chartSpace
    A = "http://schemas.openxmlformats.org/drawingml/2006/main"
    C = "http://schemas.openxmlformats.org/drawingml/2006/chart"
    sp = parse_xml(f'<c:spPr xmlns:c="{C}" xmlns:a="{A}"><a:noFill/><a:ln><a:noFill/></a:ln></c:spPr>')
    cs.find(qn("c:chart")).addnext(sp)
    pa = cs.find(".//" + qn("c:plotArea"))
    pa.append(parse_xml(f'<c:spPr xmlns:c="{C}" xmlns:a="{A}"><a:noFill/></c:spPr>'))


# ---------------------------------------------------------------- composite infographics

def process_arc(s, items, x0, dx, cy=3.3, up_y=1.45, down_y=4.0, label_w=2.24, pal=DEFAULT_PALETTE, tag=None):
    """Dotted-arc process: numbered-style steps along a horizontal spine, labels alternating above/below.

    items = [(heading, body, icon_name, RGBColor), ...]. Step i is centred at x = x0 + i * dx on the
    horizontal line y = cy (the spine). Even steps put the dashed arc and the label ABOVE (label box
    bottom-anchored, top at up_y, height 1.2); odd steps put them BELOW (label top at down_y).
    Chevrons between steps. Returns the list of step centre x values.
    tag: prefix (use "process_arc") giving parts `<tag>_dashed_arc`, `_badge`, `_icon`, `_label`, `_chevron`.
    """
    xc = [x0 + i * dx for i in range(len(items))]
    for i, (h, b, ic, col) in enumerate(items):
        x = xc[i]
        up = i % 2 == 0
        arc(s, x, cy, 1.18, 180 if up else 0, 0 if up else 180, col, tag=_tag(tag, "dashed_arc"))
        box(s, x - 0.43, cy - 0.43, 0.86, 0.86, fill=col, shape=MSO_SHAPE.OVAL, tag=_tag(tag, "badge"))
        icon(s, ic, x - 0.23, cy - 0.23, 0.46, pal.white, pal, tag=_tag(tag, "icon"))
        box(s, x - label_w / 2, up_y if up else down_y, label_w, 1.2, [[(h, {"b": True, "s": 13, "c": col})], [(b, {"s": 10.5})]],
            align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.BOTTOM if up else MSO_ANCHOR.TOP, space=2, margin=0.02, pal=pal,
            tag=_tag(tag, "label"))
        if i < len(items) - 1:
            box(s, x + dx / 2 - 0.1, cy - 0.08, 0.2, 0.16, fill=pal.mid, shape=MSO_SHAPE.CHEVRON, tag=_tag(tag, "chevron"))
    return xc


def pyramid(s, tiers, x=0.96, y=1.55, base_w=4.4, apex_w=0.12, detail_x=5.55, metric_w=2.55, text_w=4.21,
            row_h=0.62, row_gap=0.06, tier_gap=0.08, pal=DEFAULT_PALETTE, tag=None):
    """Stacked trapezoid pyramid (narrow top, wide bottom) with a detail table to the right.

    tiers = [(name, RGBColor, icon_name, [(metric, description), ...]), ...] listed TOP to BOTTOM.
    Each tier's height follows its own row count: n * row_h + (n - 1) * row_gap, tiers separated by
    tier_gap. The pyramid spans x .. x + base_w (apex_w wide at the very top of the first tier);
    detail rows start at detail_x: a colour bar, a metric box (metric_w) and a description box
    (text_w), joined to the pyramid edge by a dashed leader. Returns the bottom y in inches.
    tag: prefix (use "pyramid") giving parts `<tag>_tier`, `_icon`, `_name`, `_leader`, `_accent`,
    `_metric`, `_desc`.
    """
    heights = [len(t[3]) * row_h + (len(t[3]) - 1) * row_gap for t in tiers]
    top = y
    bottom = y + sum(heights) + tier_gap * (len(tiers) - 1)
    pcx = x + base_w / 2

    def half(yy):
        return (apex_w + (base_w - apex_w) * (yy - top) / (bottom - top)) / 2

    ty = top
    for (name, col, ic, ms), h in zip(tiers, heights):
        k = len(ms)
        poly(s, [(pcx - half(ty), ty), (pcx + half(ty), ty), (pcx + half(ty + h), ty + h), (pcx - half(ty + h), ty + h)], col,
             tag=_tag(tag, "tier"))
        icon(s, ic, pcx - 0.2, ty + h - 0.82, 0.4, pal.white, pal, tag=_tag(tag, "icon"))
        box(s, pcx - 0.95, ty + h - 0.4, 1.9, 0.34, [name], size=13 if k < 3 else 12, bold=True, color=pal.white,
            align=PP_ALIGN.CENTER, margin=0, pal=pal, tag=_tag(tag, "name"))
        for i, (m, t) in enumerate(ms):
            yy = ty + i * (row_h + row_gap)
            line(s, pcx + half(yy + row_h / 2) + 0.06, yy + row_h / 2, detail_x - 0.05, yy + row_h / 2, color=pal.mid, width=0.5, dash=True,
                 tag=_tag(tag, "leader"))
            box(s, detail_x, yy, 0.07, row_h, fill=col, tag=_tag(tag, "accent"))
            box(s, detail_x + 0.07, yy, metric_w, row_h, [m], size=12.5, bold=True, fill=pal.light, anchor=MSO_ANCHOR.MIDDLE, margin=0.14,
                pal=pal, tag=_tag(tag, "metric"))
            box(s, detail_x + 0.07 + metric_w, yy, text_w, row_h, [t], size=11.5, fill=pal.pale, anchor=MSO_ANCHOR.MIDDLE, margin=0.14,
                pal=pal, tag=_tag(tag, "desc"))
        ty += h + tier_gap
    return bottom


def cycle_quadrants(s, quads, cx, cy, ring_d=2.55, card_w=3.95, card_h=2.3, left_x=None, right_x=None,
                    top_y=None, bottom_y=None, center_lines=(), pal=DEFAULT_PALETTE, tag=None):
    """Four-quadrant cycle: a thick four-colour ring with arrowheads, centre label, one card per quadrant.

    quads = four (heading, RGBColor, icon_name, body) in CLOCKWISE order starting top-left:
    top-left, top-right, bottom-right, bottom-left. body is a list of str; more than two lines is set as a
    tighter list. The ring is centred (cx, cy) with outer diameter ring_d; each quadrant arc spans
    84 degrees (e.g. 183 to 267 for top-left) and ends in a rotated triangle arrowhead; a thin leader
    joins the arc to its card. Cards are card_w x card_h at left_x / right_x and top_y / bottom_y
    (defaults put the four cards symmetrically around the ring). center_lines = bold text lines in the middle.
    tag: prefix (use "cycle") giving parts `<tag>_card`, `_card_accent`, `_badge`, `_icon`, `_heading`,
    `_body`, `_ring_arc`, `_leader`, `_arrowhead` (rotated), `_center`.
    """
    left_x = cx - 5.71 if left_x is None else left_x
    right_x = cx + 1.76 if right_x is None else right_x
    top_y = cy - 2.4 if top_y is None else top_y
    bottom_y = cy + 0.1 if bottom_y is None else bottom_y
    spots = [(left_x, top_y), (right_x, top_y), (right_x, bottom_y), (left_x, bottom_y)]
    spans = [(183, 267), (273, 357), (3, 87), (93, 177)]
    for (h, col, ic, body), (x, y), (a0, a1) in zip(quads, spots, spans):
        left = x < cx
        box(s, x, y, card_w, card_h, fill=pal.pale, tag=_tag(tag, "card"))
        box(s, x, y, card_w, 0.06, fill=col, tag=_tag(tag, "card_accent"))
        box(s, x + 0.16, y + 0.2, 0.52, 0.52, fill=col, shape=MSO_SHAPE.OVAL, tag=_tag(tag, "badge"))
        icon(s, ic, x + 0.27, y + 0.31, 0.3, pal.white, pal, tag=_tag(tag, "icon"))
        box(s, x + 0.8, y + 0.2, card_w - 0.95, 0.52, [h], size=17, bold=True, color=col, anchor=MSO_ANCHOR.MIDDLE, margin=0.05, pal=pal,
            tag=_tag(tag, "heading"))
        lst = len(body) > 2
        box(s, x + 0.12, y + (0.85 if lst else 0.95), card_w - 0.2, card_h - 0.9 if lst else card_h - 1.1, body, size=12.5, margin=0.06,
            space=2 if lst else 5, pal=pal, tag=_tag(tag, "body"))
        arc(s, cx, cy, ring_d, a0, a1, col, width=9, dash=False, tag=_tag(tag, "ring_arc"))
        ang = math.radians((a0 + a1) / 2)
        ex = x + card_w if left else x
        ey = y + card_h / 2
        r_in = ring_d / 2 + 0.085
        line(s, cx + r_in * math.cos(ang), cy + r_in * math.sin(ang), ex, ey, color=col, width=1.25, tag=_tag(tag, "leader"))
        deg = math.radians(a1 + 3)
        r_mid = ring_d / 2
        tri = box(s, cx + r_mid * math.cos(deg) - 0.14, cy + r_mid * math.sin(deg) - 0.12, 0.28, 0.24, fill=col,
                  shape=MSO_SHAPE.ISOSCELES_TRIANGLE, tag=_tag(tag, "arrowhead"))
        tri.rotation = (a1 + 3 + 180) % 360
    if center_lines:
        box(s, cx - 0.9, cy - 0.65, 1.8, 1.3, [[(t, {"b": True})] for t in center_lines], size=14, color=pal.navy,
            align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, space=0, margin=0, pal=pal, tag=_tag(tag, "center"))


def floating_bars(s, rows, label_x, label_w, axis_x, scale, top, row_pitch=0.68, row_h=0.5, bar_h=0.42,
                  value_w=0.9, links=(), break_before=None, break_gap=0.2, axis_to_x=None, pal=DEFAULT_PALETTE, tag=None):
    """Floating (waterfall / range) horizontal bars, data values scaled to inches.

    rows = [(label, lo, hi, RGBColor, value_text), ...]: row i draws a bar from data value lo to hi,
    i.e. from axis_x + lo * scale to axis_x + hi * scale (scale = inches per data unit). The label sits
    left of the axis in a box (label_x, label_w); value_text sits just right of the bar's end.
    Rows are row_pitch apart starting at y = top. If break_before is a row index, that row and all
    below shift down by break_gap and a dashed separator is drawn above it (to axis_to_x if given).
    links = [(row_index, data_value), ...] draw a dashed vertical connector at data_value from the
    previous row's bar bottom to this row's bar top (the waterfall steps). A solid vertical axis line
    is drawn at axis_x. Returns the list of row top y values.
    tag: prefix (use "fbar") giving parts `<tag>_label`, `_bar`, `_value`, `_link`, `_axis`, `_break`.
    """
    ys = [top + i * row_pitch + (break_gap if break_before is not None and i >= break_before else 0) for i in range(len(rows))]
    for i, (lab, lo, hi, col, t) in enumerate(rows):
        y = ys[i]
        box(s, label_x, y, label_w, row_h, [lab], size=12, bold=True, anchor=MSO_ANCHOR.MIDDLE, margin=0.02, pal=pal,
            tag=_tag(tag, "label"))
        box(s, axis_x + lo * scale, y + (row_h - bar_h) / 2, (hi - lo) * scale, bar_h, fill=col, tag=_tag(tag, "bar"))
        box(s, axis_x + hi * scale + 0.08, y, value_w, row_h, [t], size=13, bold=True, anchor=MSO_ANCHOR.MIDDLE, margin=0, pal=pal,
            tag=_tag(tag, "value"))
    for i, v in links:
        line(s, axis_x + v * scale, ys[i - 1] + (row_h + bar_h) / 2, axis_x + v * scale, ys[i] + (row_h - bar_h) / 2,
             color=pal.mid, width=0.75, dash=True, tag=_tag(tag, "link"))
    line(s, axis_x, top - 0.05, axis_x, ys[-1] + row_h, color=pal.dark, width=1.25, tag=_tag(tag, "axis"))
    if break_before is not None:
        end_x = axis_to_x if axis_to_x is not None else axis_x + max(r[2] for r in rows) * scale
        line(s, label_x, ys[break_before] - 0.1, end_x, ys[break_before] - 0.1, color=pal.mid, width=0.75, dash=True,
             tag=_tag(tag, "break"))
    return ys


range_bars = floating_bars  # same function; "range" is the common name for non-waterfall data


# ---------------------------------------------------------------- animation

class FadeInAnimator:
    """Collects click-by-click fade-in steps per slide, then writes them as p:timing XML.

    Usage:  anim = FadeInAnimator(); anim.add(slide, [[shapeA, shapeB], [shapeC]]); ...
            make_powerpoint_safe(prs); anim.apply(prs)
    Each inner list is one click: its first shape fades in on the click, the rest fade in with it.
    apply() must run AFTER shape ids are final (after make_powerpoint_safe) and consumes the list.
    """

    def __init__(self):
        self.pending: list[tuple[object, list[list]]] = []

    def add(self, slide, steps):
        """steps = list of clicks, each a list of shapes returned by this module (or any pptx shapes)."""
        self.pending.append((slide, steps))

    def apply(self, prs=None):
        """Write the timing XML for every queued slide. prs is accepted for symmetry and unused."""
        for s, steps in self.pending:
            nid = iter(range(3, 5000))
            clicks, targets = [], []
            for step in steps:
                eff = []
                for k, sh in enumerate(step):
                    sid = sh.shape_id
                    targets.append(sid)
                    a, b, c = next(nid), next(nid), next(nid)
                    eff.append(
                        f'<p:par><p:cTn id="{a}" presetID="10" presetClass="entr" presetSubtype="0" fill="hold" grpId="0" '
                        f'nodeType="{"clickEffect" if k == 0 else "withEffect"}"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>'
                        f'<p:set><p:cBhvr><p:cTn id="{b}" dur="1" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst></p:cTn>'
                        f'<p:tgtEl><p:spTgt spid="{sid}"/></p:tgtEl><p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst></p:cBhvr>'
                        f'<p:to><p:strVal val="visible"/></p:to></p:set>'
                        f'<p:animEffect transition="in" filter="fade"><p:cBhvr><p:cTn id="{c}" dur="500"/>'
                        f'<p:tgtEl><p:spTgt spid="{sid}"/></p:tgtEl></p:cBhvr></p:animEffect></p:childTnLst></p:cTn></p:par>')
                i1, i2 = next(nid), next(nid)
                clicks.append(
                    f'<p:par><p:cTn id="{i1}" fill="hold"><p:stCondLst><p:cond delay="indefinite"/></p:stCondLst><p:childTnLst>'
                    f'<p:par><p:cTn id="{i2}" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>{"".join(eff)}'
                    f'</p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par>')
            bld = "".join(f'<p:bldP spid="{t}" grpId="0" animBg="1"/>' for t in targets)
            xml = (
                '<p:timing xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"><p:tnLst><p:par>'
                '<p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot"><p:childTnLst>'
                '<p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq"><p:childTnLst>'
                + "".join(clicks) +
                '</p:childTnLst></p:cTn><p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst>'
                '<p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst></p:seq>'
                '</p:childTnLst></p:cTn></p:par></p:tnLst><p:bldLst>' + bld + '</p:bldLst></p:timing>')
            s._element.append(parse_xml(xml))
        self.pending = []


# ---------------------------------------------------------------- PowerPoint compatibility

def make_powerpoint_safe(prs):
    """Fix things LibreOffice tolerates but PowerPoint reports as a damaged file.

    1. Shape ids unique per slide (copied placeholders can reuse an id).
    2. No c:dLblPos inside doughnut charts (not allowed there).
    3. Chart axis ids non-negative and below 2^31 (python-pptx can write negative ones).
    Run before FadeInAnimator.apply(), since step 1 can renumber ids.
    """
    for slide in prs.slides:
        els = list(slide._element.iter(qn("p:cNvPr")))
        nxt, seen = max(int(e.get("id")) for e in els) + 1, set()
        for e in els:
            if int(e.get("id")) in seen:
                e.set("id", str(nxt))
                nxt += 1
            seen.add(int(e.get("id")))
        assert len(seen) == len(els)
        for sh in slide.shapes:
            if not sh.has_chart:
                continue
            root = sh.chart._chartSpace
            if root.find(".//" + qn("c:doughnutChart")) is not None:
                for e in list(root.iter(qn("c:dLblPos"))):
                    e.getparent().remove(e)
            for e in root.iter(qn("c:axId"), qn("c:crossAx")):
                if int(e.get("val")) < 0:
                    e.set("val", str(int(e.get("val")) & 0x7FFFFFFF))


def finalize_deck(prs, animator: FadeInAnimator | None = None):
    """make_powerpoint_safe, then apply any queued animations. Call right before prs.save()."""
    make_powerpoint_safe(prs)
    if animator is not None:
        animator.apply(prs)
