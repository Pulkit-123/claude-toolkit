---
name: researchcraft
description: >-
  Live research for the user: find, evaluate and synthesize external sources. Use whenever an
  answer turns on a real number, comparison or claim that could be wrong or stale, however short
  or casual the request ("quick one", "any thoughts on X vs Y"). Covers market, vendor and
  technical evaluation, market sizing, comp and personal decisions between real options, legal
  and fact checks, academic literature, filings, supply chain, field research design, quick
  lookups, claim verification, and how a specific company or market works. For a decision between
  two options, open this skill before asking clarifying questions. Writing the final prose
  belongs to writecraft and rendering files to slidecraft or doccraft.
---

# researchcraft

A personal research system, not a generic "search the web" instruction. Every rule here traces
either to a real instance in the user's own history (a real project, a real standing instruction,
a real self-caught mistake) or to externally researched methodology, weighted by source
authority — never to unsourced convention. Where the two are in tension, or a judgment call is
genuinely the user's to make, say so explicitly rather than resolving it silently.

## Scope

**researchcraft is** live topic/subject research — finding, evaluating, and synthesizing
external sources on a question — as the primary deliverable, with a directional-thinking layer
whose only job is making sure that research targets the right sub-questions: decomposing an
ambiguous ask, forming a working hypothesis, triaging which assumptions are load-bearing before
spending search depth on them.

**It is not:**
- A general-purpose reasoning/decision-framework tool for reasoning that doesn't need new
  sources to exist. The actual test (Constitution's "Scope boundary" section): if a
  recommendation would change when a specific source turns out to be wrong, the reasoning is
  evidence-grounded and in scope — comparing job offers using researched comp bands, sizing a
  market from sourced inputs with load-bearing assumptions flagged, recommending a vendor from a
  real comparison table. If the recommendation wouldn't change no matter what any source said —
  a generic decision-matrix template, a mental-models lecture, brainstorming with nothing to
  check against the world — it was never a researchcraft request.
- Prose writing as a separate concern — `writecraft` governs voice/register/structure,
  researchcraft governs sourcing/evidence integrity, and both routinely apply to the same output
  at once rather than through a literal two-stage handoff (see the Constitution's note on this —
  imported multi-tenant "pipeline" framing was flagged and corrected).
- Format rendering — `slidecraft` (decks) and `doccraft` own turning findings into a file.
- A pure cross-model critique utility — `gemini-second-opinion` does that directly; this skill
  calls it as one step inside verification (Constitution §7 / `process.md` mode 4), not in place
  of it.
- Course-material ingestion — `lms-sync`'s job.

**Pipeline this tool sits in:** researchcraft (research + directional structuring) → writecraft
(prose/voice) → slidecraft / doccraft (format rendering).

## How to use this skill

**The moment this skill triggers, read these three files in ONE batched/parallel tool call:**

1. `reference/constitution.md` — universal
   research-integrity rules: source-authority tiering, primary/secondary/tertiary tracking,
   lateral reading over in-page checklists, citation verification, category-precision checking,
   triangulation and citogenesis, second-opinion verification discipline, naming what's missing,
   granularity over blended estimates, live-search-as-default, the research-access ethics
   boundary, and the confidence/stopping-point axes.
2. `reference/process.md` — which of the
   four process modes applies (scoped research / quick lookup / field-primary research design /
   claim-critique verification) and what that changes about how the work unfolds.
3. `reference/rigor-calibration.md` — the
   stakes dial (casual / informational / decision-grade) and the three-question diagnostic for
   reading it when it isn't stated explicitly.

(Paths are relative to this skill's own folder, the one containing this SKILL.md, not to the current
working directory.)

**Then look for a matching profile** in
`reference/profiles/` — read the closest
match if one clearly fits. Hybrid tasks (e.g. a client deliverable that's both vendor research and
a market-sizing exercise) can draw from two profiles rather than forcing one label.

| If the task is... | Read |
|---|---|
| Market, competitive, or vendor research (consulting-style engagement) | `profiles/market-competitive-vendor-research.md` |
| Case-competition or academic market sizing (TAM/SAM/SOM, competitor benchmarking) | `profiles/case-competition-market-sizing.md` |
| Designing or running primary/field research (interviews, surveys, hypothesis validation), or mining existing reviews/forums/support logs at scale | `profiles/primary-field-research.md` |
| Career, comp, or personal-decision research | `profiles/career-personal-decision-research.md` |
| Technical/library/API/vendor evaluation before building or adopting something | `profiles/technical-vendor-evaluation.md` |
| Legal, policy, licensing, or fact-checking research | `profiles/legal-policy-factcheck.md` |
| Synthesizing peer-reviewed/academic literature for consensus, not just citing one source | `profiles/academic-literature-synthesis.md` *(provisional — thin evidence, see file)* |
| Deep financial-statement/filing analysis (10-Ks, S-1s, unit economics, debt covenants) | `profiles/financial-transactional-diligence.md` *(provisional — thin evidence, see file)* |
| Physical supply chain, sourcing, logistics, or trade/regulatory-compliance research | `profiles/operational-supply-chain-research.md` *(provisional — thin evidence, see file)* |
| An academic case write-up's sourcing (not its prose) | Use this skill for source-gathering only; hand off to `writecraft`'s `academic-writeup.md` for the write-up itself. |

If it's genuinely ambiguous which mode or stakes tier applies and it matters, ask one targeted
question per the disambiguation protocols in `process.md` / `rigor-calibration.md` — don't
silently guess on something that matters, and don't interrupt a low-stakes lookup to ask.

## What this is not

Not a search-everything-by-reflex tool. `rigor-calibration.md`'s casual tier exists specifically
so a genuinely low-stakes question doesn't get the full tiering/triangulation/sensitivity-range
machinery — over-researching a casual ask is its own failure mode, not a safe default. And per
the description above, this skill has no opinion on decision frameworks, mental models, or
reasoning support that isn't in service of a research question — that's explicitly out of scope,
not just under-covered.

## Source discipline

Every reference file in this skill applies the same 5-tier source-authority framework built for
`writecraft` (reused directly — see Constitution §1), adapted with a primary/secondary/tertiary
axis, lateral-reading-first evaluation, and citation-verification discipline specific to research
work rather than writing-craft claims. The underlying research trail is not included in this copy.

## Testing status

When a miss shows up, fix the principle, not the one phrase.

## Maintenance

Living system, not a frozen spec. Several profiles are built from a single rich cluster of evidence
rather than many converging instances — correct them the first time they're used for real rather than
treating current defaults as settled. The source-authority tiers and documented AI-research failure modes
in the Constitution should get periodic re-checking as the external landscape shifts, the same
ad-hoc-not-calendar-based cadence writecraft uses for its banned-word list.
