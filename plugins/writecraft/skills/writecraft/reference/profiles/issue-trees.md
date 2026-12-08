# Issue trees / hypothesis-scoping documents

No history to calibrate against yet — this is a sensible published-practice default; correct it the first time it's used for real.

The pre-analysis consulting artifact: problem statement, decision criteria, and MECE sub-questions built *before* data-gathering starts. Distinct from the report that follows the analysis — see `consulting-report.md` for that. Dense-consulting register, compressed further than a report: this reads closer to an outline than to prose.

## What this is not

If the actual ask is a writeup of findings, this is the wrong profile — redirect to the consulting-report profile. This document's entire job is framing the question before any data exists. Building it well is what determines whether the eventual analysis answers the right question; rushing through it as a formality is the single biggest risk to the whole downstream engagement.

## MECE — the core discipline

Mutually Exclusive, Collectively Exhaustive, Barbara Minto's framework as adopted at McKinsey: every branch is genuinely distinct — no idea fits under two branches — and the full set of branches covers the whole problem space, with no plausible driver sitting outside the tree. This is the structuring discipline used on every real engagement, not a nice-to-have for this document specifically.

Mechanics: start from one root question, split into 3-5 MECE categories, keep splitting each branch until it reaches a question directly answerable by a specific piece of data or analysis. The tree's real job is surfacing hidden assumptions and forcing agreement on what needs testing before anyone starts pulling data — diagnosis quality gates solution quality.

## Issue tree vs. hypothesis tree — don't blend them

These are different documents with almost opposite goals, and conflating them is a named failure mode:

- **Issue tree**: exhaustive by construction. Maps the full space of possible causes or options. Non-committal by design — the point is not missing anything.
- **Hypothesis tree**: starts from a specific, testable, directional guess about the likely answer, then breaks that single hypothesis into the sub-claims that would have to be true for it to hold. Committal by design — the point is testing one bet efficiently.

In practice, build the exhaustive issue tree first to make sure nothing's missing, then prioritize investigation around the hypothesis-tree branches most likely to matter given time constraints. If a leading hypothesis exists, include it, but flag it explicitly as a hypothesis with its confirming/killing sub-claims — never silently present it as if it were an exhaustive branch of the tree.

## Decision criteria — locked before the analysis

A separate, explicit component: the measurable dimensions (financial return, feasibility, risk, strategic fit, whatever actually applies) the eventual recommendation will be judged against. These get defined and agreed *before* the analysis starts, not retrofitted afterward to justify whatever answer falls out. Each criterion should capture a genuinely distinct dimension — its own small MECE check.

## Structure

Problem statement (as one decidable question) → Decision criteria (explicit, locked) → Issue tree / sub-question breakdown, checked for MECE → optional leading hypothesis, flagged explicitly, with its confirming/killing sub-claims.

Short, declarative sub-questions. Not paragraphs — this document is a skeleton, not an argument.

## Anti-patterns

- Jumping to data-gathering or a recommendation before the problem statement and decision criteria are agreed.
- Branches that overlap (not mutually exclusive) or leave out a plausible driver (not collectively exhaustive).
- Confusing an issue tree with a hypothesis tree and building the wrong one for the stage of work.
- Decision criteria chosen or reweighted after seeing the answer.
- Treating this as a formality to get through quickly rather than the artifact that determines whether the real work answers the right question.
