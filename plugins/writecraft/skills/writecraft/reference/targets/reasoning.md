# Target: reasoning on the page

The reader has to trust the chain of the argument, not only accept its answer. Graded analysis, a diagnosis someone will check, a recommendation resting on one assumption. This file is the whole of that target; the switch and the fallback order are in `SKILL.md`.

## Build the spine before you write prose

Do not draft sentences until this holds. Six lines, in this order:

1. **The claim.** One sentence, in the form you would defend out loud.
2. **The facts that carry it.** Only the ones that do work. A fact that decorates the claim is not a support.
3. **The strongest objection.** The best case against the claim, at full strength. If you cannot state it better than its own holder would, you have not found it yet.
4. **What changes if it is wrong.** The observation that would flip the claim, and whether you have it.
5. **The ask or the action.** What the reader should do, or what follows.
6. **The gaps.** What the evidence does not cover, named where it bites.

The spine is what makes a piece read as thinking rather than as polish, and it is also the cheapest part: six lines you can throw away. If line 3 is weak or line 4 is empty, the problem is in the analysis, not the writing, and no amount of drafting fixes it. Fix the spine first.

## Put the spine on the page

Four devices, used where the argument needs them, not one per paragraph.

1. **The rejected read.** Name the first plausible answer, then the test that killed it. This is the alternatives rule the profiles already apply to decisions (`decision-memo.md`, `academic-writeup.md`), extended down to claims, drivers and interpretations.
   Without: "The drop is a mix problem, not a pricing one."
   With: "My first read was pricing. That does not survive the volume data: realised price per unit fell 0.4%, which is inside the normal discount drift."
2. **The shown step.** The intermediate number that produces the headline, not only the headline. Not "mix explains 2.4 points" but "at their 26% contribution margin, 14% to 22% of volume is worth 2.4 of the 3.1 points."
3. **The located uncertainty.** One live objection, hedged at the claim rather than across the paragraph. Not "this may be partly structural" but "I cannot separate mix from freight more precisely: the Q3 freight split by SKU is not in the file, and the segment report would settle it." The Constitution bans reflexive hedging (§9). This is the other kind, and it is the kind the reader needs. One objection, not three: a paragraph hedged end to end reads as having no position.
4. **The open question.** One real fork the analysis hit and could not close, stated where it matters, with what would answer it. Not the manufactured "Challenges and Future Directions" section, which §4 still bans.

**Paragraphs stay claim-first, and the order carries the argument.** This is not a contradiction of the devices above; it is how they survive contact with a reader. Each paragraph opens with its claim, then supports it. What makes the piece read as reasoning rather than as a list is the sequence: paragraph two could not be paragraph one, because it answers something paragraph one raised. The test: if two paragraphs can swap places and nothing is lost, the piece is a list and the thinking is missing. Run that test on the draft, and reorder or rewrite until every adjacent pair is load-bearing.

## What it is not

- **Not a diary.** No "first I opened the file, then I searched for". Only moves a reader would need in order to check the conclusion.
- **Not a plan preamble.** "Here is my approach" before any content is the staging §4 already bans.
- **Not hedging as a style.** A qualifier with no test attached is the §9 tic, not device 3.
- **Not permission to bury the answer.** The conclusion still appears early in the registers that demand it. This target adds a track; it does not remove the top line.
- **Not a relaxation of voice.** Em dashes stay at zero, the watched list still applies, nothing gets invented, and no number gets more precise than its source.

## Where it goes

- **Inline** (default for narrative-humanized and formal-precise): the rejected read and the shown step sit in the paragraph they belong to. For graded individual work this is the point, since the grader is marking the chain.
- **A short working section** (default for dense-consulting reports and decision memos, where the top stays BLUF): keep the pyramid, then put the trail in a "How this was built" block after the recommendation, or in an appendix.
- **Asides** (edit-in-place mode): the reasoning comes back as marked notes beside the changed line, never merged into the user's prose.

In Word output through `doccraft`, a working section is an ordinary `##` section or an appendix. `docx-handoff.md` notes there is no writecraft convention for appendices yet, so keep it plain.

## The rules this target relaxes, and the ones it does not

`constitution.md` §11 names the list. Relaxed, and only for text carrying reasoning:

- §4's **editorializing** ban and its "cut the throat-clearing, state the point directly": the flag sentence ("I cannot tell from this file whether...") is content here, not throat-clearing.
- §4's **staging instead of stating**, the "arguing with no one" shape: a candidate genuinely held and dropped is not a strawman. The other three shapes stay banned.
- §5's **commit to a position** and §9's anti-hedging: both still govern the recommendation line, neither governs intermediate claims the evidence leaves open.
- §4's **wrong-reader rule** (lead with the decision, keep only reasoning that changes agreement): that rule is for replies. Here the reader is checking the work.

Everything else holds at full strength, including §6 precision, §7 tables-versus-prose, §8 fidelity, and the whole watched-word and structural list.

## What it costs

About 1.3 to 1.7 times the length of the flat version for the same facts, and slower to read. That is the trade: the reader can check the argument instead of taking it. Do not use it on anything the reader will skim.

## Self-check

- Does the spine's objection appear on the page, at full strength, and get answered?
- Can any two paragraphs swap places without loss?
- Does every number in the conclusion have its step visible, or a stated reason it does not?
- Is the hedge attached to one claim and to what would settle it?
- Is there exactly one open question, and is it the real one?
- Zero em dashes, no watched words, nothing invented.
