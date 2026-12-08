# Market, competitive, and vendor research

Client- or stakeholder-facing research that feeds a real, ongoing engagement — a Secondary
Research Report, a vendor selection, a competitive-landscape section of a deliverable someone
outside the user will read and act on. The organization being researched is real, the engagement
is open-ended rather than deadline-boxed to a single submission, and the output (a vendor
matrix, a triangulated market claim, a benchmarking set) is expected to outlive the specific
question that prompted it. Dense-consulting register: this is evidence assembled to be relied
on, not a survey of interesting facts.

## What this is not

If the brand under research is fictional or case-study material and the work is bounded to one
submission deadline, this is the wrong profile — see `case-competition-market-sizing.md`. If
the question is a one-off personal curiosity ("roughly how big is the market for X") with no
real decision riding on it, this is also the wrong profile — that's quick-lookup mode
(`process.md` mode 2) at the casual tier (`rigor-calibration.md`). This profile assumes
decision-grade stakes by default: the research feeds a client-reviewed or otherwise
consequential deliverable, which under `rigor-calibration.md` means full discipline — tiering,
triangulation, sensitivity ranges, citation verification — applies without having to be argued
for case by case.

## Named source hierarchy — the layer this profile actually originates

State the engagement's source hierarchy directly, for example: annual reports, red herring
prospectuses (DRHPs) or MCA disclosures for the named brands; peer-reviewed operations research or
service-supply-chain literature; and interviews with named individuals as the primary layer.

Apply Constitution §1's tiers with this vocabulary specifically in mind for this task type:
filings and DRHPs are Tier 1, peer-reviewed operations/supply-chain literature is Tier 1,
named structured interviews are Tier 1 primary. Anecdote, forum chatter, and un-sourced
"everyone knows" claims about a named competitor don't clear the bar for this register at all —
they don't even earn a Tier 5 mention unless explicitly flagged as illustrative color.

## Triangulating contested claims across independent primaries

Don't present a disputed number flatly once one source says it. Triangulate it with stakeholder
context from structured interviews; treat a contested headcount claim, say, as solid only once a
second, independent primary (a contact at another organization) lines up with the first. Follow
Constitution §6's independence test (different method, different origin, different institution — not
just a second URL), and say so explicitly in the writeup ("triangulated with X," "corroborated
independently by Y") rather than silently upgrading confidence once a second source appears.

## Vendor-comparison tables that refuse false numeric precision

Where the underlying data doesn't actually support a scored ranking (a weighted 1–10, an averaged
composite), the table says so ("no provider was numerically scored") rather than manufacturing a
number that implies more precision than the inputs justify. Build the comparison on real, named
dimensions (capability, pricing tier, contract terms, data granularity offered) and score only where
the evidence genuinely supports comparison at that resolution — a table that refuses to score is
doing its job, not failing at it.

## Deliberately widened cross-industry benchmarking scope

Benchmark across industries rather than only direct peers. Cross-industry analogs (airline/hotel
dynamic-pricing practice, say) are legitimate comparison points, not off-topic because the industry
label differs. When the obvious same-industry comparison set is thin, widen the aperture to adjacent
industries solving a structurally similar problem before settling for weak same-industry data — judge
relevance by structural similarity of the problem being solved, not by SIC-code proximity.

## Naming known data-access limits as a finding, not hiding them

Vendors often don't provide granular data because they are not contractually obliged to. Per
Constitution §8, that belongs in the deliverable as its own line — what couldn't be obtained, and
specifically why (a vendor's non-disclosure, a contractual boundary, an access ceiling) — not folded
into a caveat or dropped silently. The same discipline applies to missing data points: name each one
outright and go to get it rather than filling the gap with a plausible guess.

## A second opinion is a claim to verify, not a verdict

Use a second opinion (Gemini, say) as a standing reviewer, and check each point against the underlying
evidence rather than adopting it on authority (Constitution §7); some turn out to be wrong when
checked against the report's own data. Worth carrying forward as a technique: ask for explicit numeric
ratings per section with a named reason for each deduction — critique specific enough to act on, not
a single undifferentiated verdict.

## A completed vendor/comparison matrix is a durable, reusable asset

Once a vendor or competitor comparison matrix has been built to this standard (sourced, tiered,
gaps named), it outlives the engagement it was built for and can be directly reusable for an
unrelated project's competitive analysis. Treat a rigorously-built matrix as an asset to check for
and reuse before rebuilding one from scratch on a related question.

## Failure and post-mortem research as a deliberate anti-survivorship-bias check

Constitution §6 already names the survivorship-bias risk in triangulation; the direct technique
that counters it in a market/competitive engagement is to deliberately research companies and
products that *failed* in the relevant space — not just the current market leaders and the
vendors still standing to build a comparison table from. A vendor or competitive-landscape matrix
built only from firms currently selling in the category silently assumes survivorship: the firms
that tried the same category and folded (a discontinued platform, a competitor that couldn't
sustain unit economics, a failed market entrant) often carry more diagnostic evidence about what
actually breaks in this market, precisely because they're gone. CB Insights' own body of startup
failure post-mortems is a named example of doing this systematically — reading founders' own
shutdown accounts rather than only case-studying the survivors — and their own methodology note is
worth carrying forward directly: even a deliberate failure-research pass doesn't fully solve
survivorship bias (companies that never raised money or made press are still underrepresented in
any post-mortem corpus), so name the residual bias rather than treating a failure pass as having
fully corrected for it.

## Structure

Source hierarchy stated up front (what tiers of evidence this engagement draws on and why) →
contested claims shown with their triangulation inline, not asserted flatly → vendor/competitor
comparison table, with a stated scoring methodology that refuses false precision where the data
doesn't support it → cross-industry benchmarking section, explicit about why the scope was
widened beyond same-industry comparators → a named section for data-access limits and missing
data points, distinct from a generic limitations footnote.

This is what `process.md` mode 1 (scoped research) produces when the domain is vendor/market/
competitive research for a live engagement: the reference-interview, decomposition, and
load-bearing triage steps in that mode are exactly how the scope decisions here (which claims
needed triangulation, which industries to widen into) actually got made.

## Anti-patterns

- Scoring vendors numerically when the underlying data doesn't support a ranking — manufactured
  precision dressed up as rigor.
- Treating one primary source's contested claim as settled without a second, independent primary
  lining up behind it.
- Restricting benchmarking to same-industry competitors out of habit when a structurally similar
  cross-industry comparator would be more informative.
- Hiding a data-access gap instead of naming it and the specific reason it exists.
- Silently adopting a second opinion (Gemini or otherwise) without checking it against the
  underlying evidence, or silently ignoring it without saying so.
- Rebuilding a vendor or competitor matrix from scratch without checking whether a
  rigorously-built one from a related project already answers, or partially answers, the question.
