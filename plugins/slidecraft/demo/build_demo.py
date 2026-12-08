#!/usr/bin/env python3
"""End-to-end proof of the slidecraft pipeline: build a couple of slides with the DSL, across
two different themes, to confirm the theme-swap is genuinely free (no per-slide hand-edits
needed) and that the primitives produce a real, professional-looking .pptx.

v2 (2026-09-03): rebuilt after a critical review caught the v1 demo stamping every card with
an arbitrary fixed height instead of sizing to its actual content — leaving 35-68% of each
slide as dead white space that still passed the (too-weak) QA check. Primitives now auto-size
by default; this version also demonstrates using the space that frees up deliberately (a
second content row) rather than leaving it blank, and exercises add_table/add_matrix_2x2,
which the first pass never visually verified.

Run: python3 demo/build_demo.py
Then: python3 qa/geometry_check.py demo/out/demo_classic.pptx
Then: python3 scripts/render.py demo/out/demo_classic.pptx 1 3 demo
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dsl.core import BODY_BOTTOM_IN, BODY_TOP_IN, SPACE_3_IN, SPACE_4_IN, SlideCraftDeck, SlideMeta
from dsl.primitives import (
    add_agenda, add_callout_box, add_chart, add_comparison_cards, add_process_steps,
    add_stat_callout, add_footer_banner, add_table, add_matrix_2x2,
)

# Slide 3 was thinner on evidence than its neighbors (two-column structural fix, 2026-09-04) —
# caught by check_pre_banner_gap (qa/geometry_check.py), not by eye: the gap between its content
# and the closing banner measured 1.83in vs. 0.65-0.68in on slides 1 and 2. Per the "how many
# elements does the content justify" framework, the fix is a genuine third piece of
# scoped support, not padding — a concrete timing fact that the stat's own caption already
# gestures at ("before this baseline exists") but never states.


def bottom_anchor_top(flow_top: float, element_h: float) -> float:
    """Reverted to max() (2026-09-04).
    A brief min()-based version made this a ceiling only (stop overflow, never pull the banner
    down when content is short) — that fixed one visible problem (a banner artificially pinned
    below short content, gap sandwiched above it) but silently created a WORSE one: with the
    banner now flowing right after short content, all the slide's trailing whitespace piled up
    AFTER the banner instead, floating it mid-page with 1.5-2in of dead space beneath and
    nothing near the bottom — caught only by actually looking at the render, not by any check.

    The two problems this function has to balance are genuinely different and need different
    answers: (1) don't stretch or pad CONTENT elements to fill space — that's check_dead_space's
    job and a content/structure decision, not this function's; (2) DO keep a closing banner at
    a consistent position near the bottom across the deck (design-system convention: footer/
    logo position stays fixed slide to slide) — a gap ABOVE a bottom-anchored banner reads as
    intentional breathing room before a closing statement; a gap BELOW a floating banner reads
    as the slide stopping early. So: pin to the bottom UNLESS that would overflow past the body
    zone (in which case fall back to flowing right after content, same as before)."""
    return max(flow_top, BODY_BOTTOM_IN - element_h)


def build(theme_id: str, out_path: str):
    deck = SlideCraftDeck(theme=theme_id)

    # Bookend slides (added 2026-09-05, closing the "no title/closing slide" gap flagged in
    # the tool-completeness review): these skip the standard header/footer entirely — see
    # SlideCraftDeck.add_title_slide's own docstring for why that's a deliberate difference
    # from every content slide below, not an oversight.
    deck.add_title_slide(
        "Fixing refill reliability, not coffee prices",
        subtitle="Illustrative demo deck with made-up data about an office coffee supplier",
    )
    s0 = deck.add_slide(SlideMeta(action_title="Agenda", category_badge="Illustrative demo data"))
    add_agenda(s0, BODY_TOP_IN, [
        "Customers leave after missed refills, not over price",
        "A five-phase refill redesign closes the response gap",
        "Missed refills keep falling as the fix takes hold",
        "We're prioritizing stock visibility, not a bigger fleet",
    ])

    # Slide 1: callout box + short-term/long-term cards + a stat callout.
    # Bodies are now bullet lists (real markers, not just paragraph spacing — review finding).
    s1 = deck.add_slide(SlideMeta(
        action_title="Customers cancel after missed refills far more than over the price per cup",
        category_badge="Recommendation 4 of 5",
        source="Illustrative demo data",
        confidentiality_note="Analysis based on publicly available data and demo material.",
    ))
    # top_in = BODY_TOP_IN, not a hardcoded 1.35 — the earlier version hardcoded the header
    # divider's OWN y-position here, which made the callout box start flush against (very
    # slightly overlapping) the divider rule instead of clearly below it. BODY_TOP_IN already
    # bakes in the intended gap after the divider (calibration pass, 2026-09-03).
    problem_h = add_callout_box(s1, 1, 12, BODY_TOP_IN, "The problem",
                     "Late refills leave machines empty, and an empty machine sends office managers looking for another supplier.")
    row1_top = BODY_TOP_IN + problem_h + SPACE_4_IN
    # Cards span cols 1-8, the stat callout cols 9-12 — contiguous, one normal grid gutter
    # between them, not a deliberately skipped column. The earlier version skipped a full
    # column for "section separation," which produced a 1.22in gap — 6-7x every other gap on
    # the slide and not something any of the spacing research supported; all three are peer
    # elements in one analysis row, so they read fine at the same gutter as the two cards
    # use between each other.
    cards_h = add_comparison_cards(s1, row1_top, [
        {"title": "Short term (0-3 months)", "variant": "muted", "body": [
            "**Split the refill clock** into order, packing, dispatch, drop‑off.",
            "**Record the reason** behind every late‑or‑missed refill.",
        ]},
        {"title": "Longer term (6-12 months)", "variant": "highlight", "body": [
            "**Add stock sensors** to machines at high-use sites.",
            "**Redraw delivery routes** around the highest-volume offices.",
        ]},
    ], weights=[1, 1], col_start=1, col_span=8)
    add_stat_callout(s1, 9, 4, row1_top, "30-50%", "Cancellations that follow a missed refill",
                      caption="In this made-up exit survey, empty machines come up far more often than price or taste.",
                      bordered=True, height_in=cards_h)  # matched to the cards' own computed height, not a guess

    # Second content row: this is the space that content-driven sizing actually freed up —
    # filled with real supporting evidence (a small table) rather than left blank, per the
    # "adapt to the slide's circumstances" principle from the review.
    row2_top = row1_top + cards_h + SPACE_4_IN
    table_h = add_table(s1, row2_top,
              ["Site type", "Refills due", "Refills missed", "Miss rate"],
              [["Head office", "420", "38", "9%"],
               ["Branch office", "310", "45", "15%"],
               ["Warehouse", "180", "31", "17%"],
               ["Clinic", "150", "12", "8%"]])

    # Footer position: follow the content above it, but never leave it floating with a gap
    # below — pin to the bottom of the body zone if content ended early.
    footer_top = bottom_anchor_top(row2_top + table_h + SPACE_4_IN, 0.35)
    add_footer_banner(s1, footer_top, 0.35, "Success measure", "% of late refills with a recorded reason; delay split by root cause.")

    # Slide 2: process steps, sized to content, then a synthesis line using the reclaimed
    # space instead of leaving the bottom two-thirds of the slide blank (the review's sharpest
    # finding — 68% dead space on this exact slide in v1).
    s2 = deck.add_slide(SlideMeta(
        action_title="A five-phase refill redesign closes the gap between running low and restocking",
        category_badge="Recommendation 2 of 5",
        source="Illustrative demo data",
    ))
    intro_h = s2.add_bulleted_text(1, 12, BODY_TOP_IN, 0.3,
        ["Every phase has a named owner and a tracked time limit."],
        size_pt=10.5, color=deck.theme.text_primary, bullet_color=deck.theme.accent, tag="section_intro")
    steps_top = BODY_TOP_IN + 0.3 + SPACE_3_IN
    steps_h = add_process_steps(s2, steps_top, [
        {"number": 1, "title": "Detect", "body": "Flag low stock early. **Owner:** field team."},
        {"number": 2, "title": "Route", "body": "Assign by real capacity, not proximity. **Owner:** dispatch."},
        {"number": 3, "title": "Diagnose", "body": "Confirm the cause before acting. **Owner:** route lead."},
        {"number": 4, "title": "Resolve", "body": "Refill within the time limit. **Owner:** driver."},
        {"number": 5, "title": "Confirm", "body": "Close the loop, log the outcome. **Owner:** service desk."},
    ])
    matrix_top = steps_top + steps_h + SPACE_4_IN
    matrix_h = add_matrix_2x2(s2, matrix_top, [
        {"title": "High use, low reliability", "body": "Priority for the next route redesign."},
        {"title": "High use, high reliability", "body": "Protect these routes; they're carrying the load."},
        {"title": "Low use, low reliability", "body": "Monitor; not urgent while use stays low."},
        {"title": "Low use, high reliability", "body": "Candidates to absorb stops from the first quadrant."},
    ])
    banner_top = bottom_anchor_top(matrix_top + matrix_h + SPACE_4_IN, 0.35)
    add_footer_banner(s2, banner_top, 0.35, "So what",
                       "Route Phase 2 (Route) toward the most reliable drivers identified here first.")

    # Slide 3: the "positive"/"negative" card variants, as a "what we are not doing" slide.
    # The rejected path is styled in red; that variant is reserved for negative or exclusion framing.
    s3 = deck.add_slide(SlideMeta(
        action_title="We're prioritizing stock visibility, not a bigger delivery fleet, to protect execution capacity",
        category_badge="Recommendation 6 of 5",
        source="Illustrative demo data",
    ))
    # Structural redesign (2026-09-04): the first version stacked cards, then a full-width
    # stat, then a full-width table, as three independent rows — and to satisfy the dead-space
    # checker, first stretched the stat to fill the row (giving supporting evidence the same
    # visual weight as the actual recommendation) and then bolted on a table that wasn't
    # scoped to anything. Neither element's SIZE or PLACEMENT was decided by what it was
    # evidence for. Fixed by asking that question first: the stat is specifically why we're
    # NOT expanding the delivery fleet (evidence for the right card only); the ownership
    # detail is specifically about the items we ARE doing (evidence for the left card only).
    # So: two parallel columns, each card paired with its own scoped support directly beneath
    # it, not three stacked rows guessing at what comes next. Columns can end at different
    # heights — that's fine; nothing forces the two sides of an argument to weigh the same.
    cards3_h = add_comparison_cards(s3, BODY_TOP_IN, [
        {"title": "Doing now", "variant": "positive", "body": [
            "**Track stock levels** at every site, in one shared view.",
            "**Standardize the delay log** before changing any route.",
            "**Plan driver capacity** against real, not rostered, availability.",
        ]},
        {"title": "Not doing yet", "variant": "negative", "body": [
            "**Expanding the delivery fleet** before this one is measured.",
            "**Building a forecast model** the underlying data can't support yet.",
        ]},
    ], col_start=1, col_span=12)

    support_top = BODY_TOP_IN + cards3_h + SPACE_4_IN
    # Left column, under "Doing now": who owns each item — scoped to that card's own width,
    # not the full row, so it visually reads as belonging to that card specifically.
    table3_h = add_table(s3, support_top,
              ["Item", "Owner"],
              [["Track stock levels", "Ops lead"],
               ["Standardize delay log", "Route lead"],
               ["Plan driver capacity", "Dispatch"]],
              col_start=1, col_span=6)
    # Right column, under "Not doing yet": the specific evidence for THAT claim, sized as
    # secondary support — smaller than the cards above it, not stretched to fill the row.
    stat3_h = add_stat_callout(s3, 7, 6, support_top, "40%", "Of delivery routes have no measured on-time baseline",
                      caption="Adding vans or a forecast before this baseline exists would rest on incomplete data.",
                      bordered=True)

    checkpoint_top = support_top + max(table3_h, stat3_h) + SPACE_4_IN
    checkpoint_h = add_callout_box(s3, 1, 12, checkpoint_top, "Timing",
        "The route baseline audit finishes in Q1; fleet expansion and the forecast model are revisited only after that baseline is complete, on the same Q1 checkpoint as the visibility items above.")

    why_top = bottom_anchor_top(checkpoint_top + checkpoint_h + SPACE_4_IN, 0.35)
    add_footer_banner(s3, why_top, 0.35, "Why this order",
                       "A measured baseline has to exist before a bigger fleet or a forecast model can be trusted.")

    # Slide 4: exercises add_chart for the first time in the validated demo — a native chart,
    # not a picture, following directly from slide 1's own refill story rather than
    # inventing unrelated content. Two charts side by side (bar = the historical trend this
    # deck is arguing from; line = actual vs. target once the fix lands) exercise both a
    # single-series and a multi-series/legend chart in the same slide.
    s4 = deck.add_slide(SlideMeta(
        action_title="Missed refills have fallen every year, and the fix should keep that trend on target",
        category_badge="Recommendation 4 of 5, supporting data",
        source="Illustrative demo data",
    ))
    s4.add_textbox(1, 6, BODY_TOP_IN, 0.3, "Missed refills per 100 orders", size_pt=12, bold=True,
                    color=deck.theme.heading_navy, font=deck.theme.font_display, tag="chart_caption")
    s4.add_textbox(7, 6, BODY_TOP_IN, 0.3, "Actual vs. target once the fix lands", size_pt=12, bold=True,
                    color=deck.theme.heading_navy, font=deck.theme.font_display, tag="chart_caption")
    # Height 3.6in, not the estimate_chart_height() default 2.6in: unlike a text box, a taller
    # chart genuinely shows more (finer gridline resolution, more legible axis labels) rather
    # than just accumulating empty padding — sizing it to use the slide's real available room
    # is a legitimate call here, not the stretch-to-fill-space anti-pattern flagged elsewhere
    # in this file for text primitives (2026-09-05).
    chart_top = BODY_TOP_IN + 0.35
    h_bar = add_chart(s4, chart_top, "bar", ["2021", "2022", "2023", "2024"],
                       {"Missed refills": [24, 19, 15, 12]}, height_in=3.6, col_start=1, col_span=6)
    h_line = add_chart(s4, chart_top, "line", ["Q1", "Q2", "Q3", "Q4"],
                        {"Actual": [13, 12, 11, 9], "Target": [13, 11.5, 10, 8.5]}, height_in=3.6, col_start=7, col_span=6)
    banner4_top = bottom_anchor_top(chart_top + max(h_bar, h_line) + SPACE_4_IN, 0.35)
    add_footer_banner(s4, banner4_top, 0.35, "So what",
                       "The trend already supports the target; the recommendation is what keeps it from stalling.")

    deck.add_closing_slide("Thank you", subtext="Questions welcome, see the appendix for the full model")

    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    deck.save(out_path)
    print(f"saved {out_path} (theme={theme_id})")


if __name__ == "__main__":
    build("classic-navy", "demo/out/demo_classic.pptx")
    build("bain-red", "demo/out/demo_bain.pptx")
    build("mckinsey-teal", "demo/out/demo_mckinsey.pptx")
