"""Demo deck for dsl/infographic_kit.py: fictional "Lumo" smart-lamp launch, 5 slides.

Run:  python3 demo/infographic_kit_demo.py     (writes demo/out/infographic_kit_demo.pptx)
Render for a look:  python3 scripts/render.py demo/out/infographic_kit_demo.pptx 1 5 kit
All content is made up for demonstration.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_MARKER_STYLE
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR
from pptx.oxml.ns import qn
from pptx.util import Inches

from dsl.infographic_kit import (
    DEFAULT_PALETTE as P, FadeInAnimator, box, clear_chart_background, cycle_quadrants, finalize_deck,
    floating_bars, line, process_arc, pyramid, set_plot_layout, stat_tile, style_line_series, flat_table,
    xy_line_chart,
)

OUT = ROOT / "demo" / "out" / "infographic_kit_demo.pptx"
X0, XW = 0.96, 11.42

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]
anim = FadeInAnimator()


def new_slide(title, note=None):
    s = prs.slides.add_slide(BLANK)
    box(s, X0, 0.4, XW, 0.85, [title], size=22, bold=True, color=P.navy, anchor=MSO_ANCHOR.MIDDLE, margin=0.0, tag="title")
    line(s, X0, 1.3, X0 + XW, 1.3, color=P.blue, width=2.25)
    if note:
        box(s, X0, 6.85, XW, 0.3, [note], size=9, color=P.grey, margin=0.0, tag="note")
    return s


# 1. process_arc -------------------------------------------------------------
s = new_slide("The Lumo lamp reaches shelves in five steps, each owned by one team",
              "Illustrative content for the infographic kit demo; not real data.")
process_arc(s, [("Design", "Industrial design locks the shade and base", "head", P.navy),
                ("Build", "Contract factory runs the pilot batch", "gears", P.blue),
                ("Test", "Safety and app checks before sign-off", "checkbox", P.teal),
                ("Ship", "Freight and warehousing to three regions", "chain", P.coral),
                ("Support", "Help desk and returns go live on day one", "chat", P.navy)],
            x0=X0 + 1.1, dx=2.3, cy=4.0, up_y=1.75, down_y=4.75, tag="process_arc")

# 2. pyramid -----------------------------------------------------------------
s = new_slide("Launch priorities: reach and quality first, margin only after the basics hold",
              "Illustrative content for the infographic kit demo; not real data.")
pyramid(s, [("3  Margin", P.blue, "dollar", [("Gross margin", "at least 38% by the second quarter"),
                                              ("Return rate", "below 4% of units shipped"),
                                              ("Warranty cost", "under 1.5% of revenue")]),
            ("2  Quality", P.teal, "search", [("Defect rate", "under 1 in 200 at final inspection"),
                                              ("App rating", "4.3 stars or better")]),
            ("1  Reach", P.navy, "target", [("Stores stocking", "120 stores by launch week"),
                                            ("Online listings", "live in three marketplaces")])],
        y=1.65, tag="pyramid")

# 3. cycle_quadrants ---------------------------------------------------------
s = new_slide("After launch, the team follows a four-part review rhythm",
              "Illustrative content for the infographic kit demo; not real data.")
cycle_quadrants(s, [("Weekly", P.navy, "cycle", ["Sales and stock check.", "Fix listing errors."]),
                    ("Monthly", P.teal, "chat", ["Share results with retail partners: sell-through, returns, reviews."]),
                    ("Quarterly", P.blue, "checkbox", ["Review pricing and the product roadmap."]),
                    ("On a trigger", P.coral, "warning", ["• Rating drops below 4.0", "• Return rate above 6%", "• Stock-out in a region",
                                                          "• A rival cuts price", "• Safety report filed"])],
                cx=6.67, cy=4.05, center_lines=["Launch", "review", "rhythm"], tag="cycle")

# 4. floating_bars + stat tiles ----------------------------------------------
s = new_slide("Year-one revenue builds from three channels and ends at Rs 14.2 crore",
              "Illustrative content for the infographic kit demo; not real data.")
box(s, X0, 1.5, 7.6, 0.3, ["How year-one revenue builds, Rs crore"], size=12, bold=True, color=P.navy, margin=0.0)
floating_bars(s, [("Online store", 0, 6.1, P.navy, "6.1"), ("Retail partners", 6.1, 11.4, P.blue, "5.3"),
                  ("Corporate orders", 11.4, 14.2, P.teal, "2.8"), ("Year-one revenue", 0, 14.2, P.teal, "14.2"),
                  ("Less cost of goods", 8.8, 14.2, P.mid, "(5.4)"), ("Gross profit", 0, 8.8, P.coral, "8.8")],
              label_x=X0, label_w=2.35, axis_x=3.35, scale=0.3, top=1.95, links=[(1, 6.1), (2, 11.4), (4, 14.2), (5, 8.8)],
              break_before=3, axis_to_x=8.9, tag="fbar")
for i, (h, big, sub, fill, bc, lc) in enumerate([("Online share", "43%", "of year-one revenue", P.pale, P.navy, P.dark),
                                                 ("Gross margin", "62%", "after cost of goods", P.navy, P.mint, P.white),
                                                 ("Units sold", "86,000", "across all channels", P.pale, P.navy, P.dark)]):
    stat_tile(s, 9.3, 1.55 + i * 1.6, 3.08, 1.45, big, sub, fill=fill, bcol=bc, lcol=lc, bs=28, pal=P, tag="stat")
    box(s, 9.3, 1.58 + i * 1.6, 3.08, 0.3, [h], size=11, bold=True, color=P.mint if fill == P.navy else P.grey,
        align=None, margin=0.12, pal=P)

# 5. native line chart on shaded bands + animated callouts + table -----------
s = new_slide("Weekly sales climb after launch week and settle above the plan",
              "Illustrative content for the infographic kit demo; not real data. Animation: three clicks.")
box(s, X0, 1.5, 7.5, 0.3, ["Units sold per week, thousands"], size=12, bold=True, color=P.navy, margin=0.0)
cx0, cy0, cw0, ch0 = X0, 1.85, 7.6, 3.4
fx, fy, fw, fh = 0.06, 0.12, 0.92, 0.72
px0, py0, pw0, ph0 = cx0 + fx * cw0, cy0 + fy * ch0, fw * cw0, fh * ch0
xmin, xmax, ymax = 0, 12, 12


def X(v):
    return px0 + (v - xmin) / (xmax - xmin) * pw0


box(s, X(0), py0, X(2) - X(0), ph0, fill=RGBColor(0xFB, 0xE4, 0xDE))        # band behind chart: pre-launch
box(s, X(2), py0, X(12) - X(2), ph0, fill=RGBColor(0xE4, 0xF7, 0xF3))       # band behind chart: on sale
actual = [(0, 0.6), (1, 1.1), (2, 3.2), (3, 8.9), (4, 10.4), (5, 9.1), (6, 8.4), (7, 8.7), (8, 8.9), (9, 9.3), (10, 9.4), (11, 9.8), (12, 10.1)]
plan = [(0, 0.5), (2, 2.5), (3, 6.0), (6, 7.0), (12, 7.5)]
ch = xy_line_chart(s, cx0, cy0, cw0, ch0, [("Actual", actual, P.navy, 2.75), ("Plan", plan, P.mid, 2.0)],
                   xmin, xmax, 2, 0, ymax, 3, pal=P, tag="chart")
style_line_series(ch.plots[0].series[0], P.navy, 2.75, marker=XL_MARKER_STYLE.CIRCLE, msize=6)
style_line_series(ch.plots[0].series[1], P.mid, 2.0, dash=True)
set_plot_layout(ch, fx, fy, fw, fh)
clear_chart_background(ch)
box(s, X(0) + 0.04, py0 + 0.05, X(2) - X(0) - 0.08, 0.5, [[("Pre-launch", {"b": True, "c": P.coral})]], size=10, margin=0.02, pal=P)
box(s, X(2) + 0.1, py0 + 0.05, 3.0, 0.5, [[("On sale", {"b": True, "c": P.teal})]], size=10, margin=0.02, pal=P)
box(s, X0, 5.4, 7.6, 0.3, ["Week number from first pre-order"], size=9, color=P.grey, margin=0.0, pal=P)
steps = []
for i, (h, body) in enumerate([("Launch spike", "Peak of 10,400 units in week 4"),
                               ("Dip and recovery", "Sales fall 19% by week 6, then grow every week"),
                               ("Ahead of plan", "Week 12 is 35% above the plan line")]):
    card = box(s, 8.85, 1.55 + i * 1.3, 3.53, 1.15, [[(h, {"b": True, "s": 12.5, "c": P.navy})], [(body, {"s": 11})]],
               fill=P.pale, anchor=MSO_ANCHOR.MIDDLE, margin=0.15, space=2, pal=P, tag="callout")
    bar = box(s, 8.85, 1.55 + i * 1.3, 0.07, 1.15, fill=[P.coral, P.teal, P.blue][i])
    steps.append([card, bar])
anim.add(s, steps)
flat_table(s, X0, 5.8, 7.6, [2.6, 1.7, 1.65, 1.65],
           [["Metric", "Week 4", "Week 8", "Week 12"], ["Units, thousands", "10.4", "8.9", "10.1"], ["Plan, thousands", "6.3", "7.2", "7.5"]],
           row_h=0.3, size=10, pal=P, tag="table")

# finish: PowerPoint-safe ids and chart XML, then animations ------------------
finalize_deck(prs, anim)

# checks ----------------------------------------------------------------------
for i, slide in enumerate(prs.slides, 1):
    ids = [int(e.get("id")) for e in slide._element.iter(qn("p:cNvPr"))]
    assert len(ids) == len(set(ids)), f"slide {i}: duplicate shape ids"
    for sh in slide.shapes:
        if sh.has_chart and sh.chart._chartSpace.find(".//" + qn("c:doughnutChart")) is not None:
            assert not list(sh.chart._chartSpace.iter(qn("c:dLblPos"))), f"slide {i}: dLblPos in doughnut"
        if sh.has_chart:
            for e in sh.chart._chartSpace.iter(qn("c:axId"), qn("c:crossAx")):
                assert 0 <= int(e.get("val")) < 2 ** 31, f"slide {i}: bad axis id"
assert prs.slides[4]._element.find(qn("p:timing")) is not None, "animation timing missing"

OUT.parent.mkdir(parents=True, exist_ok=True)
prs.save(OUT)
print("saved", OUT, len(prs.slides), "slides; checks passed")
