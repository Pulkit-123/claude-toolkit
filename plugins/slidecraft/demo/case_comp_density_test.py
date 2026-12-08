#!/usr/bin/env python3
"""Dogfooding test (2026-09-05): a 3-slide deck at case-comp-level density — the register
winning competition decks use, not the sparser main demo. Deliberately a FRESH case (not the story build_demo.py already uses),
`density="compact"` throughout, and exercises primitives added today (funnel, table, quote,
phase_plan) alongside the older ones, on the `case-comp-bold` theme — one of the themes
curated specifically for this register.

Storyline (diagnosis -> recommendation -> execution, one throughline across 3 slides):
  1. Where the drop-off actually happens, and the single biggest cause of it
  2. What we're proposing, its cost/impact, and why it pays back
  3. How it rolls out, in what order, with an early proof point

All figures illustrative demo data.

Run: python3 demo/case_comp_density_test.py
Then: python3 qa/geometry_check.py demo/out/case_comp_density_test.pptx
Then: python3 scripts/render.py demo/out/case_comp_density_test.pptx 1 3 casecomp
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dsl.core import BODY_BOTTOM_IN, BODY_TOP_IN, SPACE_4_IN, SlideCraftDeck, SlideMeta
from dsl.primitives import (
    add_callout_box, add_chart, add_comparison_cards, add_footer_banner, add_funnel,
    add_phase_plan, add_quote, add_stat_callout, add_table, estimate_quote_height,
    estimate_stat_callout_height,
)

DENSITY = "compact"


def bottom_anchor_top(flow_top: float, element_h: float) -> float:
    """Same convention as build_demo.py's own helper — pin to a consistent bottom position
    across the deck unless content would overflow it."""
    return max(flow_top, BODY_BOTTOM_IN - element_h)


def build(theme_id: str, out_path: str):
    deck = SlideCraftDeck(theme=theme_id)

    # ---- Slide 1: diagnosis ----
    s1 = deck.add_slide(SlideMeta(
        action_title="Churn concentrates in the first 60 days, and delivery misses are why",
        category_badge="Illustrative case demo, slide 1 of 3",
        source="Illustrative demo data",
    ))
    problem_h = add_callout_box(s1, 1, 12, BODY_TOP_IN, "The problem",
        "Monthly churn has risen from 4% to 9% even as new signups grew 30%, threatening the FY25 margin target.",
        density=DENSITY)
    row1_top = BODY_TOP_IN + problem_h + SPACE_4_IN
    funnel_h = add_funnel(s1, row1_top, [
        {"label": "Signed up", "value": "100"},
        {"label": "First delivery on time", "value": "78"},
        {"label": "Active at day 60", "value": "61"},
        {"label": "Renewed at day 90", "value": "54"},
    ], col_start=1, col_span=7, density=DENSITY)
    add_stat_callout(s1, 8, 5, row1_top, "68%",
        "Of day-60 churn cites a missed or late delivery in the exit survey",
        caption="The remaining 32% split between price and recipe variety, a distant second and third reason.",
        bordered=True, height_in=funnel_h, density=DENSITY)
    # Second evidence row (added on revision): the first pass left the whole bottom half of
    # every slide empty — density="compact" alone only pulls the micro-typography lever,
    # it doesn't add the additional evidence real case-comp decks use to fill the slide. This
    # chart adds a genuinely new layer (the trend/urgency, not a restatement of the funnel).
    row2_top = row1_top + funnel_h + SPACE_4_IN
    s1.add_textbox(1, 12, row2_top, 0.28, "Monthly churn rate has climbed every month since Q1",
                    size_pt=11, bold=True, color=deck.theme.heading_navy, font=deck.theme.font_display, tag="chart_caption")
    chart1_h = add_chart(s1, row2_top + 0.32, "line", ["Mar", "Apr", "May", "Jun", "Jul", "Aug"],
                          {"Monthly churn": [4.1, 4.8, 5.9, 6.7, 8.1, 9.0]}, height_in=1.35,
                          col_start=1, col_span=12, value_number_format="0.0")
    banner1_top = bottom_anchor_top(row2_top + 0.32 + chart1_h + SPACE_4_IN, 0.35)
    add_footer_banner(s1, banner1_top, 0.35, "So what",
        "The problem is concentrated and specific: fix delivery reliability in the first 60 days, not price or variety.")

    # ---- Slide 2: recommendation ----
    s2 = deck.add_slide(SlideMeta(
        action_title="Fixing delivery reliability recovers most of the lost margin, at a two-quarter payback",
        category_badge="Illustrative case demo, slide 2 of 3",
        source="Illustrative demo data",
    ))
    cards_h = add_comparison_cards(s2, BODY_TOP_IN, [
        {"title": "Courier capacity", "variant": "muted",
         "body": ["**Peak-day volume exceeds capacity** in 6 of 12 metro pincodes."]},
        {"title": "Address verification", "variant": "muted",
         "body": ["**14% of first orders fail verification,** forcing a reschedule."]},
        {"title": "Cold-chain on reroutes", "variant": "highlight",
         "body": ["**A rescheduled order breaks the cold-chain window** 40% of the time."]},
    ], density=DENSITY)
    support_top = BODY_TOP_IN + cards_h + SPACE_4_IN
    table_h = add_table(s2, support_top,
        ["Fix", "Cost (INR L)", "Churn reduction", "Payback"],
        [["Add couriers in 6 flagged metros", "18", "3.5 pts", "4 months"],
         ["Pre-verify address at signup", "6", "1.5 pts", "2 months"],
         ["Dedicated reroute cold-chain kits", "9", "1.0 pts", "5 months"]],
        col_start=1, col_span=8, density=DENSITY)
    stat_h = add_stat_callout(s2, 9, 4, support_top, "6.0 pts",
        "Combined day-60 retention improvement across all three fixes",
        caption="Recovers an estimated INR 2.1 Cr in annualized subscription margin.",
        bordered=True, density=DENSITY)
    # Second evidence row: proves the "two-quarter payback" claim in the title with an actual
    # trend, rather than leaving the table's Payback column as the only support for it.
    row3_top = support_top + max(table_h, stat_h) + SPACE_4_IN
    s2.add_textbox(1, 12, row3_top, 0.28, "Cumulative margin recovered pays back the INR 33L spend inside two quarters",
                    size_pt=11, bold=True, color=deck.theme.heading_navy, font=deck.theme.font_display, tag="chart_caption")
    chart2_h = add_chart(s2, row3_top + 0.32, "bar", ["M1", "M2", "M3", "M4", "M5", "M6"],
                          {"Cumulative margin recovered (INR L)": [4, 9, 15, 22, 29, 36]}, height_in=1.35,
                          col_start=1, col_span=12)
    banner2_top = bottom_anchor_top(row3_top + 0.32 + chart2_h + SPACE_4_IN, 0.35)
    add_footer_banner(s2, banner2_top, 0.35, "So what",
        "All three fixes together cost INR 33 Lakh and pay back within two quarters, inside the FY25 retention budget already approved.")

    # ---- Slide 3: execution ----
    s3 = deck.add_slide(SlideMeta(
        action_title="A 90-day rollout, sequenced by speed and cost, with an early proof point already in hand",
        category_badge="Illustrative case demo, slide 3 of 3",
        source="Illustrative demo data",
    ))
    # Three bullets per phase, not two (added on revision): real case-comp execution slides
    # in competition decks consistently specify 3 concrete actions per phase, not 2 — the
    # first pass under-specified this on all three cards, which is exactly why the slide read
    # thin. Not padding: each addition is a real, distinct action, not a restatement.
    phase_h = add_phase_plan(s3, BODY_TOP_IN, [
        {"period": "30 Day", "body": [
            "**Deploy address pre-verification** at signup, nationally.",
            "**Add 15 couriers** in the two highest-volume metros.",
            "**Baseline the current on-time delivery rate** by metro.",
        ]},
        {"period": "60 Day", "body": [
            "**Extend courier additions** to all 6 flagged metros.",
            "**Pilot reroute cold-chain kits** in one metro.",
            "**Publish a weekly delivery-reliability scorecard** to ops leads.",
        ]},
        {"period": "90 Day", "body": [
            "**Roll out cold-chain kits** nationally.",
            "**Re-measure day-60 retention** against the 6-point target.",
            "**Lock the FY26 retention target** based on the result.",
        ]},
    ], density=DENSITY)
    # Quote + proof-point stat side by side (added on revision): the title promises "an early
    # proof point already in hand," but the first pass never actually delivered one on the
    # slide — a real storytelling gap, not just a whitespace one, caught by re-reading the
    # slide against its own headline. Scoped the same way slide 1's funnel+stat pair is: two
    # peer pieces of evidence, not one stretched to fill the row.
    #
    # Real bug hit here on the first attempt: passed add_quote's returned height straight into
    # add_stat_callout's height_in without checking whether the stat's OWN content (a two-line
    # label + caption) actually fit in it — it didn't, and the caption rendered past the
    # bordered box's own bottom edge. check_container_overflow (added same day, once this was
    # found) now catches this class of mistake; the actual fix is using the estimate_*_height()
    # functions BEFORE committing, exactly as intended.
    quote_text = "Once we could see which pincodes were actually breaching capacity, fixing it was a routing problem, not a headcount problem."
    stat_label = "Day-60 retention in the pilot metro after 3 weeks of pre-verification"
    stat_caption = "Already ahead of the 61% baseline, before couriers or cold-chain kits are added."
    quote_top = BODY_TOP_IN + phase_h + SPACE_4_IN
    row_h = max(
        estimate_quote_height(quote_text, "Regional Operations Lead", col_start=1, col_span=8, density=DENSITY),
        estimate_stat_callout_height(stat_label, stat_caption, col_start=9, col_span=4, bordered=True, density=DENSITY),
    )
    add_quote(s3, 1, 8, quote_top, quote_text, attribution="Regional Operations Lead",
              height_in=row_h, density=DENSITY)
    add_stat_callout(s3, 9, 4, quote_top, "66%", stat_label, caption=stat_caption,
                      bordered=True, height_in=row_h, density=DENSITY)
    # Third row (added on revision): a rollout slide's own standard, expected content — a
    # risk/mitigation callout — was simply missing, not padding invented to close the gap.
    # Real execution slides in competition decks consistently carry one; this
    # slide didn't, which is a content gap the pre_banner_gap check correctly flagged even if
    # its own suggested fix ("add scoped content") doesn't know what that content should be.
    risk_top = quote_top + row_h + SPACE_4_IN
    risk_h = add_callout_box(s3, 1, 12, risk_top, "Key risk",
        "Courier hiring could lag in 2 of the 6 flagged metros; mitigated by sequencing rollout there first, ahead of the other four.",
        density=DENSITY)
    banner3_top = bottom_anchor_top(risk_top + risk_h + SPACE_4_IN, 0.35)
    add_footer_banner(s3, banner3_top, 0.35, "Why this order",
        "Courier capacity is the fastest, cheapest lever; cold-chain fixes take longer but close the loop once volume is under control.")

    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    deck.save(out_path)
    print(f"saved {out_path} (theme={theme_id})")


if __name__ == "__main__":
    build("case-comp-bold", "demo/out/case_comp_density_test.pptx")
