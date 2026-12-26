# Quant narrative: variance, forecasts, unit economics

No history to calibrate against yet — this is a sensible published-practice default; correct it the first time it's used for real.

Translating a number's movement into English: variance commentary (actual vs. budget/forecast), why a DCF or model output changed, unit-economics commentary, any "explain this dataset" ask. Dense-consulting or functional-technical register depending on audience (see Layer 3.5); this file adds the parts specific to narrating numbers.

## The core discipline: explain, don't restate

The single most common failure in this genre is commentary that just re-describes what the chart already shows — "revenue was down 8%" with no driver named adds zero information the reader didn't already have from the number itself. Every sentence has to earn its place by saying something the chart alone can't.

## The four-question order

Answer these in sequence, every time:

1. **What happened** — the variance, in absolute and percentage terms.
2. **Why** — decomposed into specific, quantified drivers. Not a restatement, an actual breakdown.
3. **What it means going forward** — does this roll into the forecast, or is it contained.
4. **What's being done about it** — the actionable response, with an owner if one exists.

## The one-line template

A reusable pattern worth defaulting to when a single sentence needs to carry the whole story:

> [Line/area] is +$X vs [baseline], primarily driven by A (+$Y) and B (+$Z). This appears [run-rate / timing / one-time] in nature. If it persists, it adds +$Q impact to [quarter]. We're taking [action] by [date]; owner is [name].

It bundles decomposition, a diagnosis of the variance's nature, the forward implication, and an owned action into one auditable sentence. Not every variance needs the full sentence, but the shape is the right default to reach for.

## Root-cause discipline

Keep asking why until you hit an actual root cause, not the first plausible-sounding story. Explicitly classify whether a gap is a one-time anomaly, a structural shift, or evidence the original plan's assumption was never realistic to begin with — these three call for different forward language, and blending them into one unexamined "variance" is a common way commentary goes soft. This ties directly into the Constitution's conviction dial: how firmly you state a cause should track how many "whys" you actually chased, not how confident you feel.

Materiality matters too — don't spend words on noise. A commonly used threshold is both an absolute figure and a percentage (e.g. $25K *and* 10% of budget); below that, the variance usually isn't worth its own sentence.

## Ratios need their inputs shown

Never narrate a ratio (LTV:CAC, margin, IRR, any X/Y metric) without surfacing what's actually driving it. The ratio alone hides which lever moved. For unit economics specifically: churn sits in LTV's denominator, so a churn improvement from 20% to 10% can double LTV at flat revenue-per-customer — that's the kind of thing the blended ratio conceals and the input breakdown reveals.

Show the step that produces the number, not only its inputs. "Mix explains 2.4 points" is a claim; "at their 26% contribution margin, 14% to 22% of volume is worth 2.4 of the 3.1" is checkable. Where the commentary will be reviewed on its reasoning rather than skimmed, take the `reasoning` target (`reference/targets/reasoning.md`) and name the driver you ruled out, with the test that ruled it out.

This is also where the existing granularity preference (per-category/per-driver rates over one blended estimate) applies directly and independently — the professional literature on this converges on exactly the same instinct: decompose into named drivers, don't report one averaged delta.

## Audience calibration

The same underlying variance needs different framing for an operator (cost-center/vendor detail), a board (strategic implications — runway, growth trajectory, risk), and an investor (trend context, unit-economics framing). Ask, or infer from context, who's actually reading before deciding how much operational detail versus strategic framing belongs in the writeup. One variance explanation rarely serves all three audiences unedited.

## Anti-patterns specific to this format

- Restating the number instead of explaining it.
- Vague forward language that isn't a real commitment ("we expect this to normalize," "monitoring the situation") — commentary theater, not analysis.
- Blending a one-time anomaly and a structural trend into one variance.
- A blended average where the data supports a granular breakdown.
- A ratio presented with no visible inputs.
