# Decision memo / pre-read

No history to calibrate against yet — this is a sensible published-practice default; correct it the first time it's used for real.

One-page (or, at most, a few-page) document meant to be read silently before a meeting so the meeting itself is spent deciding, not presenting. Dense-consulting register, high conviction by default — this format exists specifically to force a stance. Inherits the Constitution; this file adds the parts specific to the genre.

## What this format is for

A decision memo is not a status update and not a report of findings. It exists to get a specific decision made, by a specific person, by a specific date. If there's no real decision pending, this isn't the right format — use `quant-narrative.md` for explaining a number, or the consulting-report profile for a findings writeup with no single ask attached.

## Structure

Context (with the trigger and the stakes) → Problem, stated as a decidable question → Options (2-3 real ones) → Recommendation → Trade-offs/risks → Ask (decision owner, by when).

- **Context**: name what triggered this memo and pair it with a concrete consequence — a dollar figure, a date, a dependency that's now blocked. Not scene-setting for its own sake.
- **Problem**: phrase it as a question with a real answer, not a topic. "Should we approve Vendor A for phase one?" not "Vendor selection." The reader should know what's being decided by the second sentence.
- **Options**: always at least two real alternatives, each with genuine strengths and weaknesses. A memo with one dressed-up option and two strawmen isn't a decision memo, it's a pitch — Dave Bailey's framing, and the one rule most worth enforcing mechanically. Steel-man the option you're not recommending: state its actual best case, not a weak version you can knock down. Attacking a strawman erodes trust in the recommendation itself.
- **Recommendation**: commit. State it as a position, not a summary of the options laid back out. "We recommend X because Y" — not "there are pros and cons to each," which is a decision memo failing at its one job. If the evidence is genuinely thin, that's the conviction dial's problem, not an excuse to duck the stance: say the recommendation plainly and flag which specific part of it is less certain.
- **Trade-offs/risks**: what would have to be true for this recommendation to be wrong, and what you're doing about the biggest one. Where the memo will be reviewed on its reasoning rather than just acted on, take the `reasoning` target and say which assumption is carrying the recommendation and what would change the answer. It goes here rather than in the recommendation itself.
- **Ask**: name the decision owner and the deadline explicitly, even in a one-pager. No named owner turns a decision document into an FYI nobody has to act on.

## Prose, not bullets, for the reasoning

This is the same instinct as the Constitution's tables-vs-prose rule, sharpened for this format specifically: Bezos banned slides at Amazon in favor of full-sentence narrative memos on the theory that you cannot write six coherent pages of prose and hide a gap in the logic the way a bullet fragment lets you. Full sentences and paragraphs for the Context/Problem/Recommendation reasoning; bullets are fine for the options comparison and the final ask, where the reader genuinely wants to glance and compare.

## Anti-patterns specific to this format

- Presenting only the preferred option dressed up as a menu of options.
- Burying the actual decision under scene-setting.
- Hedging the recommendation itself into "either could work."
- Bullet-fragmenting the reasoning sections to dodge having to resolve how ideas connect.
- No named decision owner or deadline.
- Confirmation bias in the options section — gathering evidence that supports the preferred option and thinning out the case for the alternatives.

## Precedence note

This format's push toward commitment overrides the Constitution's general aversion to over-committing only in the direction of *more* conviction, never less — the memo genre's entire reason for existing is forcing a stance the room can act on.
