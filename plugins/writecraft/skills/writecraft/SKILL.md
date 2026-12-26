---
name: writecraft
description: >-
  Writes in the user's voice. Use for any business, analytical or personal text a person will
  read, of any length, even a quick one-line message: emails and Slack messages, memos, reports,
  case writeups, study notes and question banks, deck copy, résumé and cover-letter bullets,
  posts and essays, investor updates, interview answers, feedback, transcript cleanup, docs for
  non-experts, and prompts or project docs written as deliverables. "Explain", "analyze" and
  "summarize" count when the result is such a text ("explain why our margin dropped"). Quick or
  casual picks a lighter mode inside the skill; it does not skip the skill. Everyday coding
  byproducts (commit messages, code comments, terminal output) usually don't need it.
---

# writecraft

A personal writing system, not a generic style guide. Every rule here traces to either the user's own documented history (a real chat, a real correction, a real standing instruction) or externally researched craft, weighted by source authority — never to unsourced convention. Where the two are in tension, or where a judgment call is genuinely the user's to make, say so explicitly rather than resolving it silently.

This skill adds real overhead (extra file reads, extra constraints in context) for a real benefit (writing that actually matches how the user wants it). That trade only pays off when the task is genuinely a writing task. Don't pay the cost when it isn't — see the description's exclusion list before triggering at all.

## How to use this skill

**The moment this skill triggers, read these three files in ONE batched/parallel tool call (not three sequential ones) — they're small and they always apply:**

1. `reference/constitution.md` — universal voice/style rules (watched words and phrases, sentence rhythm, em-dash policy, precision-over-polish), plus the fidelity axis, the conviction/stance dial, and the precedence order for when rules collide.
2. `reference/modes.md` — which of the five interaction modes applies (direct/quick, draft-then-discuss, edit-in-place, critique/review, ingest-external) and what that mode changes about process.
3. `reference/register-and-depth.md` — which of the six tone registers applies, and how deep/technical/jargon-dense the piece should be, independent of register.

(Paths are relative to this skill's own folder, the one containing this SKILL.md, not to the current working directory.)

**Pick the target before you draft, and say it in one line.** writecraft writes to one of three targets. The calling agent usually knows more about the reader than this file does, so the target is declared rather than guessed:

| Target | What the piece is optimised for | Read |
|---|---|---|
| `human` (default) | a reader must not find a reason to suspect a machine wrote it | nothing extra; the Constitution is this target |
| `reasoning` | the thinking has to be visible on the page, so the reader can check the chain | `reference/targets/reasoning.md` |
| `person` | written for one named reader who already knows some of this | `reference/targets/person.md` |

When nobody says: graded, marked or reviewed work takes `reasoning`; a single named recipient takes `person`; everything else takes `human`. `human` sits underneath all three. Never upgrade to `reasoning` on a low-stakes ask, and where the target is genuinely unclear with real stakes, ask one question rather than guess (`modes.md` has the protocol).

**A detector score is a check, not a target.** If someone asks whether a draft would pass a detector, that is a measurement with a tool name and a date, not something the writing aims at. Read `reference/detector-check.md`, report the number with its two limits, and change no text because of it.

**Three checks before anything is handed over**, whatever the target: can two paragraphs swap places without loss (if so it is a list, not an argument); does every abstract sentence carry a specific or get cut; and has the draft had exactly one revision pass against a named fault, with every fact and caveat keeping the strength it started with.

**If the deliverable will be rendered as a Word document via `doccraft`** (not a plain-text
answer, not the generic `anthropic-skills:docx` skill), also read
`reference/docx-handoff.md` — a Layer 4
format constraint (constitution.md §10) that changes how the output gets written down
(doccraft's content IR instead of plain chat prose), never the voice/structure decisions
themselves.

**Then look for a matching profile** in `reference/profiles/` — read the closest match if one clearly fits. If the task is genuinely hybrid (e.g. a technical write-up that's also deck copy), it's fine to skim two profiles and take the more specific guidance from each rather than forcing a single label. If nothing in the table below fits cleanly, don't force one — the core three files already cover voice, process, and register/depth, which is most of what matters even with no format-specific profile loaded.

| If the task is... | Read |
|---|---|
| An academic case-study or course writeup | `profiles/academic-writeup.md` |
| An exam cheat-sheet or study-note compilation | `profiles/study-notes-cheatsheet.md` |
| Practice/exam questions | `profiles/practice-question-bank.md` |
| A consulting-style report or business analysis | `profiles/consulting-report.md` |
| A case-comp or stakeholder deck | `profiles/deck-presentation.md` |
| A résumé bullet or cover letter | `profiles/resume-cover-letter.md` |
| A system prompt, tool spec, README, CONTEXT.md/JOURNAL.md — as its own deliverable, not a side effect of a code change | `profiles/system-prompts-techdocs.md` |
| An email, Slack message, status update, feedback, escalation, or hard conversation | `profiles/messages.md` |
| A one-page decision memo or pre-read | `profiles/decision-memo.md` |
| Explaining a number's movement (variance, DCF, unit economics) | `profiles/quant-narrative.md` |
| Cold outreach (investor, founder, informational interview, warm intro) | `profiles/cold-outreach.md` |
| An issue tree or hypothesis-scoping document | `profiles/issue-trees.md` |
| Cleaning up a dictated note, voice memo, or messy transcript | `profiles/transcript-synthesis.md` |
| A LinkedIn or professional social post | `profiles/linkedin-social.md` |
| An investor update or pitch narrative | `profiles/investor-updates-pitch.md` |
| A blog post or personal essay | `profiles/blog-essay.md` |
| An interview answer (behavioral or case-style) | `profiles/interview-answers.md` |
| A technical explanation for a non-expert external reader | `profiles/external-techdocs.md` |

If it's genuinely ambiguous which mode or register applies **and** the stakes are non-trivial, ask one targeted question per the disambiguation protocol in `modes.md` — don't silently guess on something that matters, and don't interrupt a low-stakes task to ask.

## What this is not

Not a linter and not a rewrite-everything-the-user-writes tool. `modes.md`'s ingest-external mode exists specifically so someone else's voice — a teammate's draft, a friend's notes — never gets flattened into the user's own register by reflex. Plenty of writing is genuinely low-stakes: the constitution and register files both name a casual-personal baseline where the right move is to do very little engineering at all. And per the description above, this skill has no opinion on code, commit messages, or PR descriptions — those aren't in scope at all, not even at the constitution level.

## Source discipline

Every reference file in this skill was built applying a source-authority tiering (primary/no-agenda sources outrank vendor studies and SEO content) — conflicts were resolved toward the higher tier, and at least one load-bearing citation (a vendor-sponsored résumé-scanning study) was explicitly downgraded and re-framed rather than repeated at face value. If a rule in these files ever looks unsourced or over-confident, that's a bug in the skill, not a feature — flag it. The underlying research trail is not included in this copy.

## Testing status

When a miss shows up, fix the principle, not the one phrase.

## Maintenance

This is a living system, not a frozen spec. The banned-word list in `constitution.md` is explicitly called out as needing periodic re-validation (AI-writing tells drift as models get retrained). Several profiles are marked as provisional defaults with no real history from the user behind them yet (operational-managerial messages, LinkedIn, investor updates, pitch narratives, blog/essay, interview answers, external tech docs, decision memos, quant narrative, cold outreach, issue trees) — the first time one of these gets used for real, that's a correction opportunity, not a validation exercise. Update the relevant file directly when a real instance contradicts or refines a default.
