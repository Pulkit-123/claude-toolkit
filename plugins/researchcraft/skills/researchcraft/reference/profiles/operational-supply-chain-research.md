# Operational / supply-chain research

Research into how a real physical good or complex service is actually built, sourced, fulfilled,
and kept running — component and vendor sourcing, bill-of-materials cost estimation, logistics
and lead-time bottlenecks, tariff and trade-compliance exposure, and the physical/regulatory
compliance regimes (RoHS, REACH, FDA-type approval pathways, conflict-minerals due diligence)
that a specific supply chain has to clear. The subject is execution mechanics — how the thing
actually moves from raw input to shipped unit — not whether the company selling it is
competitively well-positioned, and not which SaaS vendor to build against.

Primary evidence is thin and single-instance: one academic case analysis of a large company's global
supply chain. It used a **"value-chain lever by lever, both alignment and gaps" structure**, drew on
the firm's annual reports, press briefings and news articles, took a second opinion on the draft
argument, and only rendered it as a formatted one-pager at the very end. If case material carries a
copyright or AI-training restriction, get the live rule before engaging with it (Constitution §11).
This is one session, not a multi-instance cluster.

## What this is not

Not `market-competitive-vendor-research.md` — that profile researches a company's competitive and
market position (share, pricing power, vendor comparison at a business level); this profile
researches whether and how the physical thing actually gets made and moved, one operational lever
at a time. A company can be competitively dominant and still have a fragile single-sourced
component three tiers down its supply chain — that fragility is this profile's subject, not the
market profile's.

Not `technical-vendor-evaluation.md` — that profile is about choosing a software/API vendor before
a build decision (pricing tiers, docs, benchmarks). This profile is about physical component and
logistics vendors already embedded in someone else's real supply chain (a contract manufacturer, a
freight forwarder, a materials supplier) — the sourcing question is "how does this actually get
built and shipped," not "which SaaS should the user's own project use."

If the deliverable never needs to touch a bill of materials, a customs classification, a lead
time, or a named compliance regime, it probably belongs in one of those two profiles instead.

## Value-chain-lever structure, not case-segment structure

Structure the analysis **supply-chain-lever-wise (design, sourcing, manufacturing,
logistics/distribution, after-sales), not case-segment-wise**, which is more intuitive to follow. For
each lever, show **both alignment and gaps** — where the firm's actual practice matches its stated
strategy, and where it doesn't — rather than defaulting to a gaps-only teardown. Carry this structure
forward as the default shape for any operational supply-chain writeup: pick the levers that actually
apply to the subject's supply chain (they won't always be those five), and require a stated alignment
finding and a stated gap finding for each one, not just whichever is easier to find evidence for.

## Sourcing hierarchy: the firm's own disclosures and press over commentary

Drawing on firms' annual reports, press briefings, news articles and the like to characterize a
firm's supply chain is this profile's version of Constitution §1-2's tiering, and it names the right
vocabulary for supply-chain research specifically. In practice, roughly in descending priority:

- **Tier 1**: the firm's own annual report / 10-K, particularly Item 1A risk factors, which
  routinely disclose sole-source or limited-source supplier dependence, geographic concentration
  of first-tier suppliers, and export-control exposure — a genuine primary disclosure, not analyst
  speculation — plus investor-day and press-briefing transcripts, and named-supplier trade press
  when it's reporting a confirmed contract rather than repeating a rumor.
- **Tier 2-3**: teardown-based bill-of-materials estimates from firms that do this professionally
  (TechInsights, formerly IHS Markit's teardown practice, is the named industry example) — these
  are structured, methodology-visible reverse-engineering estimates, not guesses, but they're
  still a third party's inference about someone else's actual costs, so tag them as an estimate,
  not a confirmed BOM.
- **Tier 4-5**: unsourced "leaked BOM" blog posts and single-analyst supply-chain-shakeup takes
  with no visible primary behind them — directional/illustrative only, same as any other Tier 5
  source.

Apply Constitution §6's citogenesis check especially hard here: a specific unit-cost figure for a
component (a display panel, a chipset) tends to get copy-pasted across dozens of trade-press
articles from one original teardown report — trace it back before treating three citations as
three independent data points.

## Bill-of-materials cost estimation as its own research move

Estimating what a physical product actually costs to build is a distinct research task from
pricing or market research, and it needs its own named technique rather than an inferred number
dressed up as fact. The standard external practice — teardown analysis, where a firm physically
disassembles a unit and prices each component against known supplier costs and volumes — is the
right thing to point to when a case or engagement asks "what does this actually cost to make." The
honest framing is always an *estimate with a stated method*, never a discovered number: name
whether the underlying BOM figure comes from a teardown, a disclosed supplier contract, or an
analyst's inference, and carry that provenance into the writeup rather than presenting a single
clean unit-cost figure with no lineage.

## Logistics and lead-time bottlenecks: trade-data platforms as the primary tool

Where a physical shipment actually is, and how long it took to get there, has its own dedicated
evidence base most desk research skips past: customs and bill-of-lading trade-data platforms
(**Panjiva/S&P Global**, **ImportGenius**, and similar) aggregate government-filed customs
declarations into shipment-level records — shipper, consignee, port pair, commodity, volume,
timing — across dozens of countries' customs sources. This is Tier 1 primary evidence in the
library-science sense (Constitution §2): an actual filed customs record, not someone's summary of
one. When a question turns on a real bottleneck (a single-port dependency, a lead-time spike, a
supplier's actual shipment cadence), naming this class of source and what it would show — even
when the user doesn't have a paid seat on one — is more honest than inferring logistics timing from
a company's press-release language alone.

## Tariff and trade-compliance exposure

Tariff exposure research has a specific evidence shape distinct from general trade-news reading: a
product's classification under a **Harmonized System (HS) code** determines its duty rate, and
that classification — not the product's marketing category — is what a tariff schedule actually
keys on. When a case or engagement turns on trade-policy exposure (a proposed tariff, an export
control, a sanctions regime), name the relevant HS code family and the actual schedule or
government notice, rather than reasoning from a news article's plain-language description of "a
25% tariff on X" without checking what X is classified as. Treat a government tariff schedule or
customs ruling as Tier 1, and a news article reporting on it as Tier 4 corroboration at best.

## Physical/regulatory compliance regimes

RoHS (hazardous-substance restriction), REACH (EU chemical registration), and Dodd-Frank-style
conflict-minerals due diligence are the named regimes most electronics/hardware supply chains have
to clear, and each has a real, checkable evidence trail rather than a vague "is it compliant"
question: supplier-declaration platforms (industry examples: **Assent**, the **CDX/e2open**
conflict-minerals and RoHS/REACH database) aggregate validated per-part material declarations
against these named regulations. For a non-electronics supply chain, the equivalent regime is
domain-specific (FDA approval pathways for a medical-device or drug supply chain, USDA/FSMA for
food) — the general move is the same: name the actual regulatory regime by name, find its own
primary text or the agency's own guidance, and treat a compliance claim as unverified until it's
checked against that primary source rather than a vendor's own marketing claim that it's "fully
compliant."

## SCOR as an optional scaffolding framework, not a mandatory template

**SCOR (Supply Chain Operations Reference)**, maintained by ASCM (formerly APICS / the Supply
Chain Council), is the industry-standard cross-company process framework for exactly this kind of
research — it decomposes any supply chain into **Plan, Source, Make, Deliver, Return, Enable** and
is built for benchmarking a firm's actual practice against a named process taxonomy. It's worth
reaching for when a supply chain's own natural levers aren't obvious from the source material
— but don't force a subject's real structure into SCOR's six buckets if the subject's own
disclosures already suggest a more natural lever breakdown; favor the domain-native structure over a
forced generic one. Use SCOR as a checklist to catch a missed lever, not as a mandatory table of
contents.

## Structure

Value-chain levers identified for the specific subject (from its own disclosures, not a forced
generic template; SCOR as a checklist if the natural levers aren't obvious) → sourcing hierarchy
stated up front, with the firm's own filings/press briefings prioritized over trade press and
trade press over unsourced blog commentary → alignment and gap stated explicitly per lever → any
BOM/cost figure carries its provenance (teardown, disclosed contract, analyst inference) rather
than being presented as a bare number → logistics/lead-time claims traced to the trade-data class
of evidence that would actually settle them → tariff exposure tied to the actual HS classification
and schedule, not the plain-language news description → compliance claims checked against the
named regime's own primary text or agency guidance, not a vendor's self-declaration alone.

## Anti-patterns

- Structuring the writeup case-segment-wise when a value-chain-lever structure would be more
  intuitive to follow, or forcing SCOR's six buckets onto a subject whose own disclosures suggest a
  more natural breakdown.
- Reporting only gaps (or only alignment) per lever instead of stating both, every time.
- Presenting a teardown-derived or analyst-inferred BOM cost as a discovered fact with no stated
  method or provenance.
- Reasoning about tariff exposure from a news article's plain-language product description instead
  of the actual HS classification and schedule.
- Treating a vendor's own "fully RoHS/REACH compliant" marketing claim as settling the question
  without checking it against the named regime's own declaration database or primary text.
- Letting one original teardown report's unit-cost figure get treated as independent corroboration
  just because it's been repeated across several trade-press articles (Constitution §6).
