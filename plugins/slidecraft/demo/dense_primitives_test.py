#!/usr/bin/env python3
"""Dogfooding test (2026-09-05) for dsl/dense_primitives.py — the second primitive family, built
after a side-by-side with a real competition deck showed the gap was
structural, not a density-tuning problem. Two slides, each exercising the ONE thing the original
primitive set could not represent at all:

  1. Nested, multi-color sub-panels within a column (add_panel_columns) — vs.
     add_comparison_cards' one-card/one-body/one-color-per-column shape.
  2. A custom coordinate-placed positioning/scatter chart (add_positioning_matrix) — vs.
     add_matrix_2x2's fixed four quadrants.

All figures illustrative demo data, not reproduced from any real deck.

Run: python3 demo/dense_primitives_test.py
Then: python3 qa/geometry_check.py demo/out/dense_primitives_test.pptx
Then: python3 scripts/render.py demo/out/dense_primitives_test.pptx 1 2 dense
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dsl.core import BODY_BOTTOM_IN, BODY_TOP_IN, SPACE_4_IN, SlideCraftDeck, SlideMeta
from dsl.dense_primitives import add_panel_columns, add_positioning_matrix
from dsl.primitives import add_callout_box, add_footer_banner

DENSITY = "compact"


def build(theme_id: str, out_path: str):
    deck = SlideCraftDeck(theme=theme_id)

    # ---- Slide 1: nested panel columns ----
    s1 = deck.add_slide(SlideMeta(
        action_title="Recruitment fixes span three levers, each with a different partner and cost profile",
        category_badge="Illustrative case demo, slide 1 of 2 (add_panel_columns)",
        source="Illustrative demo data",
    ))
    panels_h = add_panel_columns(s1, BODY_TOP_IN, [
        {"title": "Sourcing & referrals", "panels": [
            {"label": "Employee referral program",
             "body": "Cash bonus of INR 15,000 per hire; **only 8% of hires** come through referrals today."},
            {"label": "Campus partnerships",
             "body": "4 partner colleges renewed annually; **22% conversion**, the highest of any channel."},
        ]},
        {"title": "Screening & verification", "panels": [
            {"label": "Address pre-verification",
             "body": "**14% of first orders fail verification**, forcing a reschedule averaging 2.3 days."},
            {"label": "Background check SLA",
             "body": "Turnaround cut from 6 days to 2 via an API-based vendor, live in 4 of 6 metros."},
            {"label": "Interview-to-offer ratio",
             "body": "Holding at 3:1 across channels; **not the bottleneck**, so out of scope here."},
        ]},
        {"title": "Retention after hire", "panels": [
            {"label": "90-day cold-chain training",
             "body": "Mandatory for all delivery hires; **completion is only 61%** in the two newest metros."},
            {"label": "Buddy mentorship", "color_index": 1,
             "body": "Pairs every new hire with a 6+ month peer for the first 30 days."},
        ]},
    ], density=DENSITY)
    banner1_top = BODY_TOP_IN + panels_h + SPACE_4_IN
    add_footer_banner(s1, banner1_top, 0.35, "So what",
        "Referrals and training completion are the two levers with the most room to move, since verification and screening are already near their ceiling.")

    # ---- Slide 2: positioning matrix ----
    s2 = deck.add_slide(SlideMeta(
        action_title="Retention rises fastest where training and mentorship are both in place, not for either alone",
        category_badge="Illustrative case demo, slide 2 of 2 (add_positioning_matrix)",
        source="Illustrative demo data",
    ))
    problem_h = add_callout_box(s2, 1, 12, BODY_TOP_IN, "The pattern",
        "Across 10 metros, day-90 retention tracks BOTH training completion and mentorship pairing, not either alone.",
        density=DENSITY)
    matrix_top = BODY_TOP_IN + problem_h + SPACE_4_IN
    matrix_h = add_positioning_matrix(s2, matrix_top, [
        {"label": "Metro A (buddy + training)", "x": 0.82, "y": 0.88},
        {"label": "Metro B", "x": 0.75, "y": 0.70},
        {"label": "Metro C (training only)", "x": 0.80, "y": 0.55, "label_dy": 0.10},
        {"label": "Metro D (buddy only)", "x": 0.35, "y": 0.60},
        {"label": "Metro E", "x": 0.30, "y": 0.45},
        {"label": "Metro F (neither)", "x": 0.25, "y": 0.30},
        {"label": "Metro G", "x": 0.55, "y": 0.50},
        {"label": "Metro H", "x": 0.60, "y": 0.62},
        {"label": "Metro I", "x": 0.40, "y": 0.35, "label_dx": -0.05, "label_dy": 0.10},
        {"label": "Metro J", "x": 0.90, "y": 0.40, "label_dy": 0.10},
    ], x_label="90-day cold-chain training completion", y_label="Day-90 retention rate",
       height_in=3.3, density=DENSITY)
    banner2_top = matrix_top + matrix_h + SPACE_4_IN
    add_footer_banner(s2, banner2_top, 0.35, "So what",
        "Metro A proves the combined approach works; the rollout plan should sequence buddy pairing alongside training, not training alone.")

    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    deck.save(out_path)
    print(f"saved {out_path} (theme={theme_id})")


if __name__ == "__main__":
    build("case-comp-bold", "demo/out/dense_primitives_test.pptx")
