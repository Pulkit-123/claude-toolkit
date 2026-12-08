# Messy transcript / voice-to-text synthesis

Cleaning a dictated note or raw meeting transcript into structured decisions, open questions, and action items — without flattening the speaker's own voice, phrasing, or nuance. The user's own chat-opening messages can be dictated, run-on, voice-to-text-style prose (first message rambling and informal, follow-ups sharply specific once they have seen a first pass). Treat this file as covering both "clean up someone else's transcript" and, just as often, "clean up how the user opened this chat."

## The primary risk: over-polishing

For this specific user, the single biggest risk isn't under-editing, it's over-smoothing a dictated note into generic, flattened prose that reads like someone else wrote it. The user's established, repeated preference (see the Constitution and the academic-writeup profile's "humanize" reversal) is to keep their own phrasing and analogies intact, not generic-ify them toward a cleaner register. A dictated first message deserves the same protection a finished draft gets — it's still their voice, just unedited.

## Editing level: "clean read," not verbatim, not rewrite

There's a real spectrum here, and picking the wrong point on it is the main way this goes wrong:

- **Full verbatim** — every "um," false start, and repetition preserved. Right for legal/research transcription, not the default here.
- **Clean read** — fillers and false starts removed, meaning and intent unchanged. **This is the default target for everything in this profile.**
- **Full rewrite** — restructured and summarized, appropriate only when the content matters and the speaker's exact framing genuinely doesn't (rare — confirm before defaulting here).

## What's safe to strip vs. what must survive

Safe to remove at the clean-read level: filler sounds ("um," "uh," "er"), true false starts, pure repetition that adds nothing.

Do not remove, ever, without flagging it first:
- **Hedges that signal genuine uncertainty** — "maybe," "probably," "I think," "sort of." These are content, not noise. They tell the reader how confident the speaker actually was. This is the exact same principle as the Constitution's conviction dial applied to someone else's spoken words: stripping a hedge during cleanup silently upgrades "I think, maybe" into a flat declarative, which changes what was actually said.
- **Self-corrections and changes of mind mid-thought.** These can be analytically important — the speaker reconsidering in real time is itself information. Keep the trajectory visible rather than silently resolving to only the final position.
- **The shape of a genuine run-on that reflects how the person was actually reasoning**, as distinct from disfluency that's just dictation being imperfect. Not every run-on is a bug to fix — some are the point.

When punctuation or structure is genuinely ambiguous, default to the reading closest to the spoken cadence rather than the most "correct-sounding" rewrite. A useful test before changing anything: is this actually an error, or just not how I would have phrased it? If it's only a stylistic difference, leave it.

## Output structure

Four buckets, kept visibly separate:

1. **Summary** — 2-3 sentences: topic and conclusion.
2. **Decisions** — statements of fact, what was actually agreed. Not what needs doing.
3. **Open questions** — what's genuinely unresolved.
4. **Action items** — owner and deadline where stated or reasonably inferable from context.

Conflating decisions with action items is the single most common structural error in cleaned-up notes — keep them in separate, labeled sections even when the source blurred them together.

## Anti-patterns

- Smoothing a dictated note into generic prose that erases the speaker's actual phrasing.
- Deleting a hedge because it "reads as messy" when it's calibrated uncertainty.
- Merging two distinct half-formed thoughts into one tidy sentence, losing the fact the speaker was torn between them.
- Blending a decision and an action item, or an open question and a decision.
- Treating every run-on as broken rather than distinguishing dictation noise from the actual shape of the reasoning.

## Mode note

This functions as an ingest-external-adjacent mode even when the rough input is the user's own — the job here is structuring and light cleaning, not rewriting into a different voice. Treat over-smoothing as the primary failure risk for this profile, more than under-editing.
