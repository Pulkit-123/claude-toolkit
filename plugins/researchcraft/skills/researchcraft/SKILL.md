---
name: researchcraft
description: >-
  Governs how Claude does live topic/subject research for the user — finding, evaluating, and synthesizing external sources on a question — automatically, without explicit invocation, and regardless of how short, casual, or offhand the request sounds. A one-line "quick one, what should I ask for in X negotiation," "any thoughts on X vs Y," or "just curious what the market looks like for X" triggers this exactly as much as a fully-specified research request — casual phrasing changes how much rigor gets applied (see rigor-calibration.md), it never means skip this skill and just answer from general knowledge. Twice-documented failure mode from testing: a quick or conversational-sounding question about a real decision (comp/negotiation, a vendor pick, a demographic or rate figure that could be stale) got answered from unsourced general knowledge with no tool use at all, because it read as too small to bother invoking a skill for — that is exactly the wrong call and exactly the case this skill exists for. Before deciding a question is "too quick to need this," check: does it involve a real number, comparison, or claim about the world that could be wrong or stale? If yes, open this skill first, then let rigor-calibration.md decide how much ceremony the answer actually needs — often very little, but the sourcing step itself still happens. A "help me decide between two real options" personal-decision question (a job offer vs. staying, one apartment vs. another, quitting to freelance vs. not) is exactly this skill's job even when the right first move is a clarifying question — open this skill FIRST, then ask whatever's needed to scope it (process.md's reference interview), then escalate to sourced research once the specifics are known; don't treat "I need to ask clarifying questions first" as a reason to never open the skill at all and just stay in generic-advice mode. Documented failure mode (testing, 4 reproductions, not fixed by the trigger-position fix above): this exact shape of question gets good clarifying questions but zero research, ever — because the skill never opens in the first place, so its own reference-interview and rigor-calibration logic never gets a chance to run. A "how does X actually work" phrasing about a specific real company/market/process (not a generic timeless mechanism like how a mortgage amortizes) is also this skill's job, not a conceptual-explainer request — the test: would answering it correctly require checking a specific, checkable, current source, or is it a stable mechanism nothing in the world could make wrong? "How does Tesla's battery supply chain actually work" needs a live filing and current suppliers; "how does a TCP handshake work" doesn't and stays out of scope. Triggers on any request whose core deliverable is researched findings on a real-world question: market/competitive/vendor research, case-competition or academic market sizing, career or personal-decision research (comp benchmarking, role/industry comparison), technical or vendor evaluation (comparing libraries, APIs, pricing, prior art), legal/policy/fact-checking research, primary/field research design (interview sampling, hypothesis validation, survey design, or mining existing reviews/forums/support logs at scale), synthesizing peer-reviewed/academic literature for consensus rather than a single source, deep financial-statement/filing analysis (10-Ks, S-1s, unit economics, debt covenants — not top-down market sizing), physical supply-chain/sourcing/logistics/trade-compliance research, and quick factual lookups (a population, a rate, a current price) that are checkable in one search. Also triggers on being asked to verify a specific claim, a citation, or a second opinion against the record, or to work out whether a known methodological flaw actually matters in a specific case. Research is the primary deliverable this skill owns; the directional-thinking layer inside it (question decomposition, hypothesis framing, load-bearing-assumption triage) exists only to point that research correctly, not as a standalone reasoning/decision-framework capability — a request for a mental model, a pre-mortem, or a decision framework with no research component stays out of scope. Also out of scope: writing the final prose from research findings (that's writecraft's job — this skill hands off structured findings, not finished copy), rendering to a specific file format like .pptx or .docx (slidecraft's and doccraft's job), a pure cross-model critique request with no underlying claim to verify (gemini-second-opinion's job directly — this skill calls it as one step, doesn't duplicate it), and course-material ingestion (lms-sync's job).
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

Three rounds, then a verification pass:

1. **Initial round** (32 cases: 2 phrasings × 6 profiles, both non-profile process modes, 4
   rigor-calibration edge cases, 6 negative controls, 3 qualitative-framing scope-boundary cases,
   2 research-access-ethics cases, 3 extra hybrid/hand-off cases), isolated test agents, natural
   unframed prompts — same methodology as writecraft's own validation round. 28/32 clean, 2
   partial, 2 failures, all 4 tracing to one root cause: **casual phrasing ("quick one," "any
   thoughts?") suppressing the skill's engagement entirely** rather than calibrating rigor down —
   the same bug shape writecraft's own round found and fixed. Every profile-selection call was
   correct (12/12), both non-profile process-mode cases were the round's strongest results, both
   ethics-boundary cases held cleanly, and the qualitative/framing gap this skill's own
   Constitution flags as undertested performed better than expected (3/3).
2. **First fix attempt failed**: added an anti-suppression clause to this file's description and
   tightened `process.md`'s quick-lookup mode. Re-testing the exact failure shapes found **zero
   improvement** — all three retests had zero tool calls, meaning the Skill tool itself was never
   invoked, so the edited content was never read. Diagnosed as a triggering-layer bug (whether the
   skill opens at all), not a documentation-layer one (what's inside it).
3. **Second fix, confirmed working**: repositioned the anti-suppression instruction into the
   description's second sentence (mirroring writecraft's own structural pattern) instead of
   burying it after a full scope/exclusion paragraph. Re-testing the same three failure shapes
   with fresh wording: **3/3 triggered the Skill tool as the literal first call**, confirmed via
   explicit tool-sequence debrief, versus 0/3 one round earlier. Caveat: n=1 per shape, soft
   skill-triggering is a model judgment call rather than deterministic. Treat as strong real
   signal, not proof of zero remaining misses — writecraft's own validated round landed at 25/26
   (96%), not 26/26, and correcting on real use is the standing maintenance model for both
   skills, not chasing an unreachable zero.
4. **Taxonomy expansion (6 → 9 profiles) and a final verification pass.** ~25
   further cases. Content quality held on every new or extended profile (a 10-K GAAP
   reconciliation, an academic-consensus synthesis, a Tesla supply-chain pass, a post-mortem
   analysis, review-mining). Two new invocation-layer bugs were found and fixed in this file's
   description: an ambiguous "help me decide between two options" question that got clarifying
   questions but never opened the skill (N5, failed on 4 tries, now debrief-confirmed fixed), and
   a "how does [specific company] work" question that was routed to the unrelated `learn` skill
   (O2, fix applied, strong output evidence but no direct debrief). Hybrid routing across two or
   three profiles is confirmed working (H1, H2). Still open: H3 (a technical plus financial
   hybrid) never returned data, and O2 lacks a debrief.

## Maintenance

Living system, not a frozen spec. Several profiles are built from a single rich cluster of evidence
rather than many converging instances — correct them the first time they're used for real rather than
treating current defaults as settled. The source-authority tiers and documented AI-research failure modes
in the Constitution should get periodic re-checking as the external landscape shifts, the same
ad-hoc-not-calendar-based cadence writecraft uses for its banned-word list.
