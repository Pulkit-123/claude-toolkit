# Financial and transactional diligence

Thinner evidence than most profiles in this set, flagged accordingly. The closest real precedent is a
methodology-critique exercise (whether a DCF's circular D/E-via-market-price reference was
disqualifying for judging a share price), documented in `case-competition-market-sizing.md`'s
"working out whether a known methodological flaw is disqualifying" section and referenced via
`process.md` mode 4. That is a *methodology-critique* instance, not a documented case of bottom-up
primary-document line-item reconciliation start to finish. This profile is the underlying
financial-statement-reading discipline that kind of exercise depends on — not a duplicate of the
materiality-interrogation skill `case-competition-market-sizing.md` already covers, and not invented
from nothing either. The rest is built from external professional-analysis sources (Damodaran, SEC
investor education), named and cited below.

This is a precision task: extracting exact historical numbers and understanding the mechanism
behind them (how a margin is actually built, what a covenant actually restricts, how LTV/CAC is
actually calculated) from primary financial disclosures — 10-Ks, S-1s, DRHPs, earnings-call
transcripts, cap tables — for a question where a directionally-right estimate isn't good enough
and the exact line item matters.

## What this is not

- **Not `market-competitive-vendor-research.md`.** That profile already uses DRHPs and annual
  reports as Tier 1 sources — but for *qualitative competitive positioning*: characterizing a
  named brand's market position, sourcing a vendor comparison, triangulating a contested
  operational claim. This profile is for the opposite direction of work on the same document
  type: reconciling a specific claimed number back to the line items that actually produce it,
  where the deliverable is the reconciliation itself, not a positioning narrative that happens to
  cite the filing.
- **Not `case-competition-market-sizing.md`.** That profile is top-down funnel estimation — size
  → addressable % → penetration → frequency → price, sourced and sensitivity-ranged, for a case
  package where most of the raw material is handed over. This profile is bottom-up: starting from
  a real company's actual filed numbers and working out what they mean, not estimating a market
  from assumptions layered onto given exhibits.
- **Not the circularity materiality-interrogation skill, restated.** `case-competition-market-sizing.md`
  already owns "is this known methodological flaw disqualifying or safely ignorable in this
  specific case" — that's a reasoning skill about *when a flaw matters*. This profile is a
  narrower, more mechanical discipline underneath it: actually being able to read the filing,
  find the number, and check it against its own supporting schedule. That exercise assumes
  that mechanical skill rather than exercising it directly — this profile is what makes that
  exchange possible in the first place.

## Primary-source discipline, specifically for financial documents

The actual filing over a summary of it, without exception, for anything load-bearing. A news
article's restatement of a 10-K's revenue figure, an equity-research note's paraphrase of a DRHP
risk factor, or a secondhand description of an earnings call is a secondary source with its own
selection and framing choices already baked in — go to the filing itself (SEC EDGAR for US
filings, a company's investor-relations site, or the exchange/regulator's own disclosure portal
for others) before treating a number as settled. The SEC's own investor-education material makes
the same case for why this matters, not just how: its "How to Read a 10-K" bulletin (Investor.gov)
walks through the filing's actual sections — Business, Risk Factors, Management's Discussion and
Analysis (MD&A, "management's own story of the results, in its own words"), and the audited
Financial Statements and Supplementary Data — precisely because each section serves a different
purpose and a summary collapses that structure into one flattened narrative. MD&A in particular
is management's own framing of the numbers, not the numbers themselves; read it as management's
argument for how to interpret the filing, not as a substitute for the financial statements it's
discussing.

## Reconciling a claimed metric back to its line items

Never accept a headline metric — LTV/CAC, gross margin, adjusted EBITDA, "same-store growth" — at
the company's own framing. Trace it back to the components that actually produce it:

- **Gross margin mechanics**: what's actually included in cost of revenue versus pushed down into
  opex (a company that reclassifies costs out of COGS can show margin "improvement" that's really
  a presentation change) — check the revenue-recognition and cost-classification notes, not just
  the income-statement line.
- **LTV/CAC and other unit-economics figures**: these are almost never GAAP-defined, which means
  the company chooses its own methodology (what counts as a "customer," what discount rate and
  churn assumption LTV uses, whether CAC includes only paid marketing or also sales headcount and
  overhead) — find the definition the company states for its own metric before comparing it to a
  textbook formula or to a different company's same-named metric, since two companies' "LTV/CAC"
  are frequently not measuring the same thing at all.
- **Debt covenants**: read the actual covenant language and the compliance calculation in the
  filing's debt footnote, not a summary that says "the company is in compliance" — covenant
  definitions of EBITDA are routinely adjusted (add-backs for stock comp, one-time items,
  pro-forma synergies) in ways that diverge meaningfully from the income statement's own EBITDA,
  if one is even presented there.

Aswath Damodaran's public valuation and financial-statement-analysis writing (NYU Stern; his
`pages.stern.nyu.edu` teaching notes are freely published and widely used as a professional
reference, not just classroom material) is a legitimate primary-ish source for this discipline —
his own framing is that financial statement analysis exists to find the "true" earnings and
"true" value hidden inside reported numbers shaped by accounting choices, not to accept the
reported number as the analysis's endpoint.

## Red flags in financial disclosures

- **Aggressive non-GAAP adjustments.** Non-GAAP metrics are not audited or standardized, which
  means management chooses what to exclude — a company that consistently reports non-GAAP
  earnings well above GAAP earnings, whose exclusions change definition period to period, or
  whose "one-time" or "non-recurring" charges recur every period, is using the non-GAAP framing to
  manage the narrative rather than to genuinely clarify it. Check for a clean GAAP-to-non-GAAP
  reconciliation table (required disclosure) and treat its absence, or a reconciliation that
  changes its own methodology quarter to quarter, as a flag in itself.
- **A changed accounting policy without restatement.** A shift in revenue-recognition timing,
  inventory-costing method, or consolidation treatment that improves a reported metric, disclosed
  in a footnote but not accompanied by a restatement of prior periods on a comparable basis, makes
  a trend line look better than the underlying business actually changed — flag any policy change
  found in the notes and check whether comparability across periods was actually preserved.
- **Related-party transactions.** Disclosed transactions with officers, directors, controlling
  shareholders, or their affiliated entities (in a US 10-K, under Regulation S-K Item 404; in a
  DRHP, under the equivalent related-party disclosure schedule) can mean revenue, cost, or asset
  values that aren't arm's-length — read what's being transacted and on what terms before treating
  a related-party-influenced number as comparable to one from an unrelated counterparty.

## When this level of rigor is actually warranted

This profile is deliberately expensive: full primary-document reading, line-item reconciliation,
and disclosure-note scrutiny take real time per number. Per `rigor-calibration.md`, this should
rarely if ever apply at casual or informational stakes — a "roughly how big is this company's
margin" question doesn't need a covenant-footnote read. It belongs squarely in the decision-grade
tier: a live diligence question, a negotiation or investment decision anchored on an exact
historical number, a graded case requiring genuine line-item reconciliation rather than a
plausible estimate, or any exercise where the answer's precision is itself what's being tested
(the same test `case-competition-market-sizing.md`'s circularity section already applies to
methodological flaws — *is the exact number itself the thing under test, or just a rough input
alongside others?* — decides whether this profile's full cost is warranted or whether a lighter
top-down estimate is the right tool).

## Structure

The claimed metric or question stated precisely, including which company, which period, and
which specific number → primary document identified and cited directly (filing, section, and
page or note number where practical) rather than a summary of it → the metric's own stated
definition/methodology surfaced before comparing it to anything else → reconciliation shown
explicitly back to the underlying line items or footnote schedule → red flags named where found
(non-GAAP gap, unrestated policy change, related-party exposure), each tied to the specific
disclosure it came from → confidence stated per Constitution §13, hedged if the filing's own
disclosure was incomplete or the reconciliation couldn't be fully closed (Constitution §8 — name
what couldn't be verified rather than estimating past it).

## Anti-patterns

- Citing a news article's or analyst note's restatement of a filing's number instead of the
  filing itself, for anything load-bearing.
- Accepting a company's own non-GAAP or unit-economics framing without checking its stated
  definition or its reconciliation to the GAAP figure.
- Comparing two companies' same-named metric (LTV/CAC, adjusted EBITDA) as if the underlying
  definitions matched, without checking.
- Treating a disclosed accounting-policy change or related-party transaction as a footnote detail
  to skim past rather than a fact that changes how the headline number should be read.
- Applying this profile's full cost to a casual or directional question that a top-down estimate
  would answer just as usefully — this is `case-competition-market-sizing.md`'s or
  `market-competitive-vendor-research.md`'s job at lower stakes, not this one's.
