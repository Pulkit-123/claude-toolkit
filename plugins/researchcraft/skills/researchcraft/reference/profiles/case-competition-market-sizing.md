# Case-competition and academic market sizing

A time-boxed market-sizing or valuation exercise built against a case package: a fictional or
case-study brand, a fixed set of given exhibits (a brochure, a data appendix), a submission
deadline, and a panel or grader as the audience rather than a live client. The research task is
narrower than open-ended market research — most of the raw material is handed to you in the
case itself — but the construction discipline (funnel logic, sourcing hygiene, assumption
transparency) has to be tighter, because every number in the buildup is auditable by a judge
who has the same case package.

## What this is not

If the brand is real and the engagement is ongoing rather than bounded to a submission, use
`market-competitive-vendor-research.md` instead — that profile's triangulation and
vendor-matrix-as-asset discipline is built for a live client relationship, not a case package.
A graded or judged submission is decision-grade by default under `rigor-calibration.md` (it
goes into a graded/client-reviewed document) — don't treat "it's just a case" as license to
skip sourcing discipline; the stakes come from who reviews it and what it costs to be wrong in
front of them, not from the brand being fictional.

## Bottom-up TAM/SAM/SOM funnel, sourced at every step

Build the funnel as a named sequence — **size → addressable % → penetration rate → frequency →
price** — sourced explicitly at each link (the case package's appendix plus web research), so the
buildup is auditable end to end rather than a single output number asserted whole. A judge (or the
user, revisiting this later) should be able to trace any final figure back through every multiplier
to its source without asking. Never present a TAM/SAM/SOM number without the visible funnel behind
it.

## Tag every figure by where it came from

Case-given data and fresh web research get blended constantly in this task type, and the two need to
stay distinguishable. Surface the sourcing question to the user rather than silently resolving it
(pull these from web search, or are there go-to figures already?). Tag each number in the buildup as
"case-given (appendix X)" or "web research (sourced: X)" as it's used — this is what makes the funnel
in the section above actually auditable, not just sequential.

## Competitor benchmarking against named real comparables — as calibration anchors, never as the brand itself

Real market comparables get used to ground a fictional case brand's numbers, and the guardrail
matters as much as the technique. Score the case brand against market size, competitive whitespace and
analogue-data richness, and use named real competitors *as benchmarks* only. Never let a real
comparable's own data get folded into the fictional brand's numbers as if it were the brand's own
data, and never present the fictional brand as if it were one of the real ones being cited. The same
pattern applies when a real company's dated, sourced figures (funding history, a rebrand, annual
financials) calibrate a case answer: cite and table them, don't blend them in unmarked.

## The sensitivity-range instruction — load-bearing

The standing instruction: give a **sensitivity range**, not one blended point estimate; flag
explicitly which assumptions are load-bearing; and stress test with second opinions from each
stakeholder's perspective rather than stopping after one pass. Every TAM/SAM/SOM output should be a
low/base/high range driven by named assumptions, triaged by Constitution §9's "what would change my
answer" test, not a single confident number. Treat this as the default for the whole funnel, not just
the final figure — an assumption buried at the "penetration rate" step can be exactly as load-bearing
as one at the "price" step.

## Working out whether a known methodological flaw is disqualifying — live, not by rule

Case buildups (market sizing and valuation both) sometimes have a genuine methodological wrinkle
— most often a circular reference, where a given or derived figure is used as an input to
validate the very thing that figure is supposed to represent. Don't apply "this method has a
known limitation" as a flat verdict in either direction. Work it out for the specific case, using
`process.md` mode 4's distinguishing question: **is the flawed input itself the thing being
tested, or just an input alongside it?**

A valuation example shows the reasoning, and it generalizes directly to a market-sizing buildup:
- The flaw: using a company's own market price to compute D/E, which feeds WACC, which feeds the
  fair-value estimate being used to judge whether that same price was fair — a test that can never
  fail isn't a test.
- The standard challenge to this kind of flag: wouldn't this always happen whenever someone is trying
  to validate whether a price is correct, in equity research as well? Refuse to accept "it's circular,
  therefore invalid" as complete.
- The resolving distinction: a mild mispricing produces a mild, ignorable distortion — routine
  and uncontroversial in ordinary coverage — but the same flaw is disqualifying exactly when *the
  input under dispute is the specific thing the case is asking you to test*. Compressed,
  report-ready version worth reusing verbatim: *"This circularity exists in principle whenever a
  market price is used to value that same stock, but it is usually too small to matter... It
  becomes disqualifying here because [the price] was the extreme case under dispute."*
- For a market-sizing buildup specifically: if a case's own given figure (an "already achieved"
  penetration rate, a stated market share) is both an input to your funnel *and* the thing the
  case is implicitly asking you to interrogate or justify, that's the disqualifying case. If it's
  just a routine input nobody is disputing, the same-shaped flaw is safe to use as-is and doesn't
  need a caveat.

## Structure

Case question restated as one decidable ask → given data tagged explicitly by Appendix/exhibit →
TAM→SAM→SOM funnel, each multiplier sourced and named → sensitivity range (low/base/high) with
load-bearing assumptions flagged per Constitution §9 → competitor benchmarking against named real
comparables, with the fictional-brand guardrail stated outright → any spotted methodological
wrinkle in the buildup addressed explicitly — disqualifying or immaterial, reasoned through rather
than asserted.

## Anti-patterns

- A single blended TAM/SAM/SOM number with no range and no named assumptions behind it.
- A funnel step that isn't individually sourced — "SOM = 40 million" with no visible path from
  size → penetration → frequency → price.
- Case-given and web-researched figures blended without tagging which is which.
- Treating a real named comparable as data about the fictional brand
  itself rather than a calibration anchor kept clearly separate.
- Applying "this has a known flaw, therefore invalid" — or the mirror failure, "this is standard,
  therefore ignore it" — without working out whether the flawed input is the specific thing this
  case is testing.
- Defaulting to casual-tier rigor because the brand is fictional or the exercise is "just a case,"
  when a grader or panel reviewing it makes it decision-grade by default.
