# Technical, library, and vendor evaluation research

Research done before building or committing to something technical — which embedding model,
which backend vendor, which recovery-mechanism design, which spec-driven-dev pattern, which API
and pricing tier. This is the highest-count cluster in the user's research history and the most
uniform in discipline: every instance reduces to the same throughline — **check current
docs/benchmarks/prior art before assuming or building, live-verify pricing/capability claims
rather than trusting training knowledge, and name the explicit boundary between what research
settled and what needs the user's own account or environment to confirm.** Inherits the
Constitution and Process mode 1 (Scoped research) unmodified; this file is the task-specific
version of "check current docs, don't assume."

## What this is not

Not `career-personal-decision-research.md`, even though both are "compare options against sourced
data" tasks — the stakes are different in kind, not just degree. A wrong technical choice here
costs a refactor or a migration; it doesn't anchor a negotiation or a career bet. Rigor-calibration
places most of this cluster in the **informational/moderate** tier by default ("check current
docs, don't assume" is the whole discipline, not a multi-source corroboration exercise) — only
escalate to decision-grade rigor (full triangulation, sensitivity ranges) when a specific technical
call turns out to be genuinely load-bearing (e.g., a vendor lock-in decision with real switching
costs, not a swappable library choice).

Also not a request to actually build or integrate anything — this profile covers the research
phase that precedes a build decision. Once the vendor/library/approach is chosen, execution is a
separate task outside researchcraft's scope.

## Check current docs/benchmarks before assuming — four instances, one pattern

- **Model selection**: check a public leaderboard (e.g. MTEB for embedding models) rather than picking
  a plausible-sounding default, and separately research which model tier a feature actually needs. A
  leaderboard is a live, third-party benchmark — Tier 1/2 territory — not a vendor's own marketing
  claim about its model.
- **Platform limits**: check the documentation before assuming anything and get real numbers rather
  than guesses. Pull free-tier limits and the competitor landscape from live search before the
  architecture decision is made, not after.
- **Prior art**: research existing tooling (papers, repositories) *before* your own design choices are
  finalized, and reject specific patterns on the strength of that research rather than reinventing
  blind.
- **API pricing**: search live for the current model list and pricing tiers instead of working from
  training knowledge that could plausibly be stale. Confirm against the primary source before building
  against it — "primary source" in the library-science sense (Constitution §2): the vendor's own
  current docs, not a summary blog about the vendor's pricing.

The common shape across all four: research happens *before* the build decision it informs, against
a live and checkable source (a leaderboard, official docs, a competitor-comparison page, arxiv),
never against what training knowledge alone would plausibly guess.

## Prior art from adjacent industries, used to ground a design decision

This profile's most distinctive move: when a design problem doesn't have an obvious answer inside the
immediate domain, check how a genuinely different but structurally analogous industry already solved
it, rather than inventing a novel mechanism from scratch. For secure account recovery without a
central authority holding the key, for example, look at how password managers and crypto wallets
solved it before designing a bespoke solution.

This is a distinct move from checking docs for the tool being built. Treat "has an adjacent industry
already solved a structurally similar problem" as a standing question to ask before designing a novel
mechanism, the same way a leaderboard gets checked before picking a model — both are "don't invent
past evidence that already exists."

## Pushing back on a second opinion with evidence, not deference

Constitution §7 (a second opinion is a claim to verify, never an authority to defer to) belongs in
this profile too, because the way such a clash is resolved is itself a research-discipline move. When
a second opinion marks prior art as missing but it was in fact researched, and the rejection reasoning
is in the project's notes (the reviewer just didn't have the file), don't dismiss it on authority
("I already checked, trust me"). Check it against the project's own documented record. This is Process
mode 4 (Claim/critique verification) applied inside a build-planning session: the correct response is
neither silent deference nor silent dismissal — it's pulling up the actual record (a CONTEXT.md, a
prior search log, a decision doc) and showing whether the gap is real. If the record shows the
research was done, say so explicitly and name why the critique missed it (visibility, not a flaw in
the research itself).

## The explicit boundary: what research settles vs. what needs the user's own verification

The single most reusable discipline in this profile, and the one most worth enforcing as a
structural habit rather than an occasional caveat. Track research with an explicit status line, for
example:

> "Research complete, per-account verification pending (user to check their own)"

This is Constitution §8 (name what's missing or unverifiable) applied to a specific, recurring
technical-research situation: secondary research (what a vendor's public API generally supports, what
a published rate limit generally is) can settle the general shape of an answer, but it cannot settle
account-specific, environment-specific, or region-specific facts that vary per user or per
deployment — the user's own account's actual API quota, their own region's actual pricing tier. Mark
research "complete" only up to that boundary, and name the boundary explicitly rather than letting
"research complete" imply the whole question is settled. This status-line pattern (a named research
state, not just a finding) is worth reusing as a structural convention for this profile: **state what
secondary research settled, and separately state what still needs the user's own account/environment
to confirm, as two distinct lines, not folded together.**

## Failure and post-mortem research as a deliberate anti-survivorship-bias check

The same Constitution §6 survivorship-bias risk applies directly to technical vendor and
architecture research: benchmarking only against tools and vendors currently thriving misses the
diagnostic value of researching ones that failed or were shut down for reasons that could recur —
a deprecated backend-as-a-service (Parse's 2016 shutdown, after Facebook's acquisition, stranding
600,000+ dependent apps), an abandoned API, a design pattern a team documented backing away from.
A named platform's own shutdown post-mortem, or a documented "why we moved off X" writeup, is
often more informative about a real switching-cost or lock-in risk than another glowing case study
from a vendor still selling the thing. Treat "has this category had a notable failure, and what
did it actually reveal" as a standing question before finalizing a vendor or library
recommendation — especially once a specific call turns out to be genuinely load-bearing (real
switching costs, real lock-in), which is exactly when this profile's rigor note above says to
escalate past the informational/moderate default.

## Structure

Current-docs/benchmark check (with the specific query or source used, named) → adjacent-industry
prior-art check, when the design problem doesn't have an obvious answer inside the immediate
domain → findings synthesized with the settled/needs-verification boundary stated as two separate
lines → if a second opinion was consulted, its critique checked against the actual record before
being acted on, with the outcome stated explicitly either way.

## Anti-patterns

- Picking a plausible-sounding library, model, or vendor from training knowledge without checking
  a current leaderboard, changelog, or pricing page first.
- Inventing a novel design for a problem an adjacent industry has already solved, without checking.
- Treating "research complete" as covering account-specific or environment-specific facts it
  cannot actually settle.
- Accepting a second opinion's critique about missing prior art without checking the project's own
  record first — or dismissing it without checking either.
- Applying decision-grade rigor (full triangulation, sensitivity ranges) to a swappable technical
  choice that doesn't carry real switching costs — this cluster's default tier is
  informational/moderate, not high-stakes, unless a specific call turns out to be load-bearing.
