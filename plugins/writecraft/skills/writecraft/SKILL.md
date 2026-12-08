---
name: writecraft
description: >-
  Governs how Claude writes for the user across every project, automatically — no explicit invocation needed, and regardless of how short or quick the request sounds. Covers standalone written deliverables of ANY length — a two-line Slack message and a twelve-page report are equally in scope — including academic case-study writeups, exam cheat-sheets and practice-question banks, consulting reports, case-comp and stakeholder decks, résumé and cover-letter bullets, emails and Slack messages (including quick ones — "draft a quick message," "write a one-line reply" still count), status updates, feedback and hard-conversation writing, one-page decision memos, quant/variance narration, cold outreach, issue trees, cleaning up dictated or messy transcripts, LinkedIn posts, investor updates and pitch narratives, blog/personal essays, interview answers, technical docs for a non-expert audience, and system prompts or project docs (README/CONTEXT.md/SPEC.md) considered as their own writing task. Built from documented writing preferences plus external research on human and AI writing craft. Trigger by OUTPUT DOMAIN AND INTENT, not by the request's lead verb — "write," "draft," "explain why," "walk me through," "analyze," "summarize," and "help me figure out" all trigger this equally when what's being produced is a business/analytical/personal text deliverable (a memo, a variance explanation, a message, an essay, a report, any of the formats listed above). Do not gate triggering on the verb sounding like generation ("write") versus sounding like analysis ("explain") — "explain why our margin dropped" and "write a memo about why our margin dropped" are the same deliverable and both trigger this. Also trigger regardless of how small, quick, or casual the request sounds; "quick" or "short" describes which interaction mode inside this skill applies (see modes.md's direct/quick), not whether the skill applies at all. Do NOT trigger for writing that's a byproduct of a coding task — git commit messages, PR descriptions, inline code comments, a quick explanation of what a piece of code or an error means, one-off terminal output, or a README edit that's just documenting a code change already in progress — those stay on Claude's normal default voice regardless of length or verb. The actual dividing line: is the output domain code/technical-system behavior, or is it a business/analytical/personal document a human will read as prose? Only the second one triggers this — the presence of an analytical verb ("explain," "analyze") doesn't move something from the second category into the first.
---

# writecraft

A personal writing system, not a generic style guide. Every rule here traces to either the user's own documented history (a real chat, a real correction, a real standing instruction) or externally researched craft, weighted by source authority — never to unsourced convention. Where the two are in tension, or where a judgment call is genuinely the user's to make, say so explicitly rather than resolving it silently.

This skill adds real overhead (extra file reads, extra constraints in context) for a real benefit (writing that actually matches how the user wants it). That trade only pays off when the task is genuinely a writing task. Don't pay the cost when it isn't — see the description's exclusion list before triggering at all.

## How to use this skill

**The moment this skill triggers, read these three files in ONE batched/parallel tool call (not three sequential ones) — they're small and they always apply:**

1. `reference/constitution.md` — universal voice/style rules (banned words and phrases, sentence rhythm, em-dash policy, precision-over-polish), plus the fidelity axis, the conviction/stance dial, and the precedence order for when rules collide.
2. `reference/modes.md` — which of the five interaction modes applies (direct/quick, draft-then-discuss, edit-in-place, critique/review, ingest-external) and what that mode changes about process.
3. `reference/register-and-depth.md` — which of the six tone registers applies, and how deep/technical/jargon-dense the piece should be, independent of register.

(Paths are relative to this skill's own folder, the one containing this SKILL.md, not to the current working directory.)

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

Two rounds of real testing: a 4-case smoke test, then a structured 22-case round (17 profiles, one prompt each, plus 5 negative controls) using isolated test agents with natural prompts and no meta-framing. 25 of 26 total cases behaved correctly; every negative control correctly stayed silent. Two real bugs were found and fixed, not just anticipated:

- **Trigger-boundary misses, found twice, same root cause.** First: "draft a quick Slack message" skipped the skill entirely (the word "quick" read as "out of scope," not "use the quick mode inside it") — fixed by making length/tone explicitly not a gating signal. Second, a different shape of the same problem: "explain why our gross margin dropped" also skipped the skill entirely (the verb "explain" read as analysis, not as a writing deliverable) — both misses produced an em-dash rule violation as a direct, measurable consequence, confirming this class of bug has real cost, not just theoretical risk. Fixed by redefining the trigger around output domain and intent rather than lead-verb phrasing (see the description above) — "explain," "analyze," "summarize" now trigger exactly like "write" or "draft" when the output is a text deliverable. Watch for a third shape of this same pattern; the fix each time has been to broaden the *principle*, not just patch the specific phrase.
- **Placeholder-handling over-application, found and fixed.** Two profiles (messages, cold outreach) were refusing to draft anything at all when a name or date was missing, even when the actual substance (the cause, the ask) was already given — treating pure metadata gaps the same as substantive ones. Fixed with an explicit distinction now stated in `constitution.md`: never invent the substance (a cause, a driver, a number the claim rests on) — stop and ask. But bracket-and-deliver pure metadata (a name, a date, a title) rather than blocking the whole draft on it. Four other profiles (LinkedIn, investor update, interview prep, decision memo) were already doing this correctly without being told to — the fix brings the other two in line with what was already working elsewhere.
- **Over-constraint stiffness** — not yet observed in this round (résumé, deck, consulting-report, and academic-writeup outputs all read as substantive and specific rather than rule-compliant-but-stilted), but still worth watching, since 22 cases isn't exhaustive.

## Maintenance

This is a living system, not a frozen spec. The banned-word list in `constitution.md` is explicitly called out as needing periodic re-validation (AI-writing tells drift as models get retrained). Several profiles are marked as provisional defaults with no real history from the user behind them yet (operational-managerial messages, LinkedIn, investor updates, pitch narratives, blog/essay, interview answers, external tech docs, decision memos, quant narrative, cold outreach, issue trees) — the first time one of these gets used for real, that's a correction opportunity, not a validation exercise. Update the relevant file directly when a real instance contradicts or refines a default.
