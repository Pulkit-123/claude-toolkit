#!/usr/bin/env python3
"""Demo of dsl/charts_extra.py: one slide per chart (fictional data) plus a waterfall + doughnut
side by side to prove column placement.

Run: python3 demo/charts_extra_demo.py
Then: python3 scripts/contact_sheet.py demo/out/charts_extra_demo.pptx demo/out/charts_extra_render 80 2
      python3 qa/geometry_check.py demo/out/charts_extra_demo.pptx
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dsl.charts_extra import add_diverging_bars, add_doughnut, add_scatter_labeled, add_waterfall
from dsl.core import BODY_TOP_IN, SlideCraftDeck, SlideMeta
from dsl.infographic_kit import make_powerpoint_safe

OUT = Path(__file__).resolve().parent / "out" / "charts_extra_demo.pptx"


def build(theme_id: str = "classic-navy", out_path: Path = OUT):
    deck = SlideCraftDeck(theme=theme_id)
    src = "Illustrative demo data"

    s = deck.add_slide(SlideMeta(action_title="Operating profit grows 31 on volume, with price erosion the main drag",
                                 category_badge="Waterfall", source=src))
    add_waterfall(s, BODY_TOP_IN, [
        ("FY24 profit", 120), ("Volume", 85), ("Price", -62), ("Mix", 18), ("Input costs", -40),
        ("Efficiency", 30), ("FY25 profit", None)], height_in=4.6, number_format="#,##0")

    s = deck.add_slide(SlideMeta(action_title="Waterfall that dips below zero keeps its labels and bars straight",
                                 category_badge="Waterfall (negative running total)", source=src))
    add_waterfall(s, BODY_TOP_IN, [
        ("Start", 40), ("Launch cost", -90), ("Subsidy", 25), ("Sales", 120), ("Write-off", -30), ("Net", None)],
        height_in=4.2, number_format="#,##0.0", connectors=True)

    s = deck.add_slide(SlideMeta(action_title="Three segments carry 81% of revenue",
                                 category_badge="Doughnut", source=src))
    add_doughnut(s, BODY_TOP_IN, {"Enterprise": 41.5, "Mid-market": 24.0, "SMB": 15.5, "Public sector": 9.0,
                                  "Partners": 6.0, "Other": 4.0},
                 center_value="Rs 100 cr", center_caption="Revenue FY25", height_in=4.2,
                 number_format="#,##0.0", show="both", col_start=1, col_span=7)
    add_doughnut(s, BODY_TOP_IN, [("Online", 58), ("Stores", 30), ("Wholesale", 12)], center_value="58%",
                 center_caption="Online share", height_in=4.2, labels="outside", ring_thickness=0.3,
                 col_start=8, col_span=5)

    s = deck.add_slide(SlideMeta(action_title="Price and volume dominate the sensitivity of the margin case",
                                 category_badge="Diverging bars", source=src))
    add_diverging_bars(s, BODY_TOP_IN, {
        "Price (+/-5%)": 4.2, "Volume (+/-8%)": 3.1, "Input cost (+/-6%)": -3.6, "FX (INR/USD +/-3%)": -1.8,
        "Staff cost (+/-4%)": -2.4, "Utilisation (+/-5 pts)": 1.5, "Tax rate": -0.6},
        number_format="+0.0;-0.0;0.0", marker_value=0, marker_label="Base case: 12.4% margin",
        sort="abs", col_start=1, col_span=12)

    s = deck.add_slide(SlideMeta(action_title="Portfolio B sits on the efficient frontier at a 9% risk budget",
                                 category_badge="Scatter", source=src))
    add_scatter_labeled(s, BODY_TOP_IN, [
        ("Fund A", 6.2, 4.1), ("Fund B", 9.0, 7.4), ("Fund C", 9.6, 7.0), ("Fund D", 12.5, 8.1),
        ("Fund E", 14.8, 9.0), ("Fund F", 7.5, 4.8), ("Fund G", 10.2, 6.1), ("Fund H", 13.1, 6.7),
        ("Fund I", 5.1, 3.0), ("Fund J", 9.3, 5.9)],
        x_title="Annualised volatility (%)", y_title="Annualised return (%)", highlight="Fund B",
        line=[(5, 3.6), (7, 5.2), (9, 7.5), (11, 8.2), (13, 8.7), (15, 9.1)], line_label="Efficient frontier",
        line_smooth=True, x_format="0", y_format="0", height_in=4.8)

    s = deck.add_slide(SlideMeta(action_title="Column placement holds: waterfall left, doughnut right",
                                 category_badge="Side by side", source=src))
    add_waterfall(s, BODY_TOP_IN, [("Q1", 50), ("New", 30), ("Churn", -22), ("Upsell", 14), ("Q2", None)],
                  col_start=1, col_span=7, height_in=4.2)
    add_doughnut(s, BODY_TOP_IN, {"North": 35, "South": 25, "East": 22, "West": 18}, center_value="4",
                 center_caption="regions", col_start=8, col_span=5, height_in=4.2)

    make_powerpoint_safe(deck.prs)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    deck.save(str(out_path))
    return out_path


if __name__ == "__main__":
    print(build())
