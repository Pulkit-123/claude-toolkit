# Career and personal-decision research

Research done for the user's own decisions — role/industry targeting, comp benchmarking, job
offers, any "help me decide" question where the user is the one who has to live with the
answer. This is the profile most directly anchored to reading stakes correctly: cross-reference
`rigor-calibration.md` before applying anything below, because the entire discipline here exists
*because* this task type reads as decision-grade even when it's phrased casually. Everything
else inherits the Constitution and Process mode 1 (Scoped research) unmodified; this file adds
only what's specific to researching the user's own life decisions.

## What this is not

Not a decision-memo or issue-tree exercise — those are `writecraft`/reasoning-layer formats for
presenting or structuring a decision once the inputs exist. This profile is about how to *gather
the inputs*: sourced comp data, market reality checks, primary human confirmation. If the ask is
"help me lay out the options I already have," that's a structuring task, not a research one — the
research job here is done once the tradeoffs are sourced, not once they're formatted.

Also not the same as `technical-vendor-evaluation.md` even though both involve comparing options
against sourced data — the difference is what's at stake. A wrong library choice costs a
refactor; a wrong comp benchmark anchors a real negotiation or a real six-month bet on an
industry. Read this profile's discipline as the technical-evaluation profile's discipline plus
the weight of it being the user's own money, time, and career runway.

## Why this reads as decision-grade even when it's phrased casually

`rigor-calibration.md`'s own calibration anchor pairs a casual purchase (no sourcing — the right
call) against a structurally identical-sounding "help me decide between options" question that earns
the opposite treatment. Career research is that second kind. The lesson for this profile
specifically: don't read "which industry should I target" or "is this offer good" as casual just
because it arrives in casual language. Apply the three-question diagnostic (cost of being wrong,
reversibility, who relies on it) explicitly before defaulting to quick-lookup mode — a long job
search or a comp negotiation fails all three tests toward high stakes, regardless of how the question
was phrased.

## The standing instruction — general-purpose

Search the web regularly, at each or regular steps, at least in the planning phase. Don't give
generic, sugar-coated or diplomatic answers. Use web search or a second-model opinion as fits.

Both rules are already Constitution-level (§10 live search as default, §12 bluntness over diplomacy).
Read them as a standing signal for this task type specifically: career and comp research is exactly
where the temptation to soften a finding ("well, it depends") is strongest, because the finding lands
on the user personally. Resist it here more than anywhere else, not less.

## Segmented comp research over "my past comp = market rate"

The default failure mode this profile exists to prevent: anchoring a comp expectation on one data
point (what the user was paid before) instead of a sourced market range. Two moves:

- **Research a role family as segmented bands**, junior tiers against senior tiers, not a single
  figure. Collapsing a wide spread into one blended "this role pays X" number is actively misleading.
- **Set the user's own prior package explicitly against the researched range.** The finding isn't
  "your number is right" or "your number is wrong" in the abstract; it is a direct comparison showing
  where their data point sits inside the range, including when it was not typical (Constitution §12).

The operating rule: treat the user's own past comp as one unweighted data point to be checked
against a sourced range, never as the range itself. This is the comp-research version of
Constitution §9's granularity-over-one-blended-estimate rule — segment by seniority tier, segment
by role archetype, and only then place their number inside the segmented picture.

## A named trap: Socratic questions about a domain the user doesn't know yet

Asking Socratic-style questions to help the user reason toward an answer about a domain (e.g.,
"what does day-to-day work in this role actually look like?") only works when the person being
questioned already has the domain knowledge to answer from. For a career-exploration question, the
user often *doesn't* have that knowledge yet — that's the whole reason they're researching it.
Socratic questioning in that situation just returns their own uncertainty back to them dressed as
progress. The fix is structural, not cosmetic: re-scope the research into a
**fact-sheet-per-archetype** format (real daily work, comp ceiling for the user's specific profile,
career ladder) — externally sourced content delivered directly, not elicited through questions the
user can't yet answer.

Process-mode note: a second opinion used to check this is Process mode 4 (Claim/critique
verification) nested inside a mode 1 scoped-research task — the second opinion isn't the deliverable,
it is a check on the research *method* itself (Constitution §7).

## Time-boxing surfaced as a decision, not silently adopted

If a second opinion suggests time-boxing the exploration, surface that to the user as something for
them to decide, not quietly folded into the research plan as if it were settled. Research scope and
research *time budget* are both decisions that belong to the user when the research is about their
own life, even when the suggestion comes from a generally-reliable second opinion. Constitution §7's
"second opinion is a claim to verify" rule covers factual critiques; this is the adjacent case — a
second opinion's *process* recommendation (how long to spend) gets the same treatment: surfaced, not
silently executed.

## Escalating to primary human sourcing once secondary research plateaus

Once the fact-sheet-per-archetype research is in place, the next step isn't more web search — it is
a stated plan to validate via **live informational interviews**, with a concrete example question:
*"what % of your week is stakeholder alignment vs deep work."* This is Process mode 3's
(Field/primary research design) core move — "when secondary research plateaus, propose primary
sourcing" — for a career-decision context. The signal that secondary research has plateaued here
isn't a fixed search count; it's the point where the remaining open question ("what does this role
actually feel like day to day")

is not the kind of thing that shows up reliably in comp surveys or role descriptions, and only a
person currently doing the job can answer it. When a career-research thread hits that kind of
question, name it explicitly and propose an informational interview rather than continuing to
search for a secondary source that was never going to settle it.

## Surface tradeoffs, don't hand down a verdict

The standing preference for this entire task type: don't give verdicts; build something that
surfaces the tradeoffs so the user lands on the answer.

This is the operating principle for every deliverable this profile produces: the job is to
surface sourced, comparable options — segmented comp ranges, archetype fact sheets, informational-
interview findings — in a form the user can weigh themselves, not to compress that into "here's what
you should do." A recommendation phrased as a verdict on the user's own career is a structural
anti-pattern for this profile specifically, even though `writecraft`'s decision-memo profile
explicitly wants exactly the opposite (commit to a stance) for other people's business decisions.
The difference is ownership: Claude can commit to a recommendation on a vendor choice or a client
deliverable; it should not commit to a recommendation on which job the user should take.

## Structure

Segmented research findings (by role archetype / seniority tier, sourced) → the user's own data
point placed inside the segmented range, named explicitly rather than left implicit → open
questions secondary research can't settle, named as the trigger for primary sourcing → informational-
interview questions proposed, not conducted (Claude doesn't do the interview; it designs the
question) → tradeoffs surfaced side by side, no verdict.

## Anti-patterns

- Treating the user's last comp figure as the market rate instead of one data point inside a
  sourced range.
- Softening a finding that contradicts what the user expected going in — this is exactly the task
  type the "no generic, sugar-coated, diplomatic answers" instruction was given for.
- Asking Socratic questions about a domain the user doesn't yet have knowledge in, mistaking that
  for helping them reason toward an answer.
- Silently adopting a second opinion's process recommendation (time-boxing, scope) without
  surfacing it as a decision for the user to make.
- Continuing to search for a secondary source to answer a question only a primary human source can
  actually settle.
- Compressing surfaced tradeoffs into a verdict ("you should take Job A") rather than leaving the
  call with the user.
- Reading a casually-phrased career question as low-stakes by default — check it against
  `rigor-calibration.md`'s three-question diagnostic first.
