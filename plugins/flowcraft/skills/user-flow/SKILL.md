---
name: user-flow
description: Use whenever something a person uses is being designed, built or changed - app, web app, site, dynamic HTML page, dashboard, extension, bot, command-line tool - or it feels unfinished, confusing or inconsistent. Breaks the user's journey into steps, seams and failure states, and keeps names and actions the same everywhere. Not for decks or Word documents.
---

# user-flow

Finds the small missing things before and after code, and keeps the same thing looking, reading and behaving the same everywhere.

**Who owns what.** `shape` drafts a vague idea with the user. This skill breaks the journey down and keeps it consistent. `design-contract` decides how screens look and owns `ROUTES.md`. Run in that order. Do not copy their rules here.

## Size it first

| Change | Do |
|---|---|
| Bug fix, copy, styling | Check the consistency ledger (part B) for anything you renamed or added. Nothing else. |
| A feature or screen in an existing product | Steps 1, 3 to 6 for the chunks it touches and both their neighbours, then B and C. |
| A new product, or a redesign | All of it. |
| Review of something built, no code change | Steps 4 and 5, then B and C. Skip the reference search. |

Say in one line which size you picked. Never skip the skill silently.

Everything goes in one file, `FLOW.md`, in the project. Read it first if it exists and extend it.

## A. Break the journey down

0. **References.** Before designing, find two or three existing products or patterns that do this (web search; reuse the ones `shape` recorded). Note the link, what to copy and what its users complain about, only from what you read. Copy structure and behaviour, never brand or text.
1. **Frame.** Five lines: who the person is, where they start, where they end, what it costs them (time, effort), and the constraint that settles arguments. If you have to guess a line, mark it as a guess.
2. **Chunks.** 5 to 12, each a verb phrase with the one thing the person decides there. Cut on decisions, not screens or features. For a new product, show the user this list and ask what is missing before going deeper: everything below inherits its gaps.
3. **Recurse.** Take one chunk at a time and go down until each leaf is one decision ("The person decides X") or one interaction ("The person does X"). Name what serves each leaf: a screen, a control, or "nothing needed". For a leaf that changes something, also say what the system does in response, who is allowed to, and how it is undone; a clear button with undefined behaviour is not a finished leaf. Give each chunk a plan line: what runs in what order, on what trigger, and when it is finished. Stop splitting when a wrong result below that level would cost nobody anything (chance it goes wrong x what it costs).
4. **Seams.** For every adjacent pair of chunks, and from the last back to the first: what crosses, who writes it, which chunk owns it, what the person sees. Ask: they stop here and return tomorrow; something changes while they are away; the crossing fails. Also, for each thing the person saves or marks: what if the action is repeated, or its source record is duplicated, moves or disappears? No owner means it is listed as unowned. Recursion never visits seams, so do this as its own pass.
5. **States**, per screen or command, before listing its features: first run, empty, loading, slow (over 2 s and over 10 s), error, partial data, expired or stale, done out of order, interrupted halfway, offline, not allowed. Each gets one line: what they see and what they can do. Write "cannot happen" with the reason rather than dropping one.
6. **Weight and input.** Mark each leaf daily, weekly or rare, and high or low value. Daily leaves earn detail: the keys, what has focus before and after, tap target or pointer path, how many actions it takes, undo, and what is remembered for next time. A rare, low-value leaf only has to work.
7. **Reconcile, going back up.** Every chunk has steps; every leaf is served; nothing is orphaned or duplicated; every seam has an owner or a written reason; every screen has its states; every expensive decision has "This is wrong if ___" naming something observable. End with an **Assumptions** list of the product decisions nobody actually made, and show the riskiest ones to the user.
8. **Sweep again.** Assume every fix found so far is built, then walk the whole journey top to bottom once more, looking for what that now exposes. Do not re-argue settled choices; if one is truly wrong, say so and redo what sits under it. Repeat until a sweep adds nothing that passes the cost test in step 3, three sweeps at most. Log what each sweep added.

Worked example of a seam that every other check missed: `references/seam-example.md`.

## B. Consistency ledger

Two tables in `FLOW.md`, filled before building and updated with every new label or action.

**Names:** the thing or action, the one word for it, words not to use. One object has one name in buttons, headings, messages, URLs and commands. Never "Delete" here and "Remove" there for the same result.

**Actions:** action, control, where it sits, keyboard, feedback, confirm or undo. The same action matches on every row where it appears.

Checks, each pass or fail:

1. The same function has the same label and icon everywhere (WCAG 3.2.4).
2. Navigation and help keep the same order and place on every screen (WCAG 3.2.3, 3.2.6).
3. Nothing already given in a process is asked for again (WCAG 3.3.7).
4. Enter, Escape and back do the same kind of thing everywhere.
5. Saving works one way: automatic or by button, not a mix.
6. Destructive actions share one pattern: undo if reversible, named confirmation if not.
7. Dates, times, numbers, money and status words have one format.
8. Platform and product conventions are followed; any departure is written down with its reason.

Across sibling tools of the same owner, reuse the existing ledger's words before inventing new ones.

## C. Walk the built thing

A plan that reads well proves nothing about the running product.

- Run it and do the main journey and each seam by actually clicking and typing, then once by keyboard only, once at phone width, and once with no data. A screenshot alone misses timing, focus and feedback faults.
- Force each state with the action that causes it (empty the data, slow or cut the network, bad input, expired item; add a delay or failure switch in a test copy if nothing else will show loading or first-load errors); seeded data never exercises them. Say which you could not force.
- A state or a fix counts only with rendered evidence: a screenshot, computed style or real output taken after the change. Reading the source is not evidence, and "fixed" without it is a fail.
- For a new product, where helpers are allowed, also give the running build and the frame (not your plan) to a fresh helper to try the main task cold, and report where it stumbled.
- Search the code for user-facing strings and compare them with the Names table.
- Report: leaves walked out of total, ledger checks passed out of 8, and what failed or was not checked.

## Limits

- It checks that the design agrees with itself, not that it is what people need. You invented the chunks, so it cannot find one you never thought of.
- A model reviewing an interface misses many faults real users hit. When a person's experience disagrees with `FLOW.md`, the person is right.
- When the user reports a miss this skill should have caught, fix it and propose one line for this file (a yes/no check), added after they agree.

## Gotchas

One line per miss actually seen in use, added as in Limits.

- A bookmarked item expired and no screen owned that (a seam).

## Handing off

Next, invoke `design-contract` and carry on with the build after it loads. A brief to a helper or another tool that builds UI names `FLOW.md` and this file, so it follows the same words and states.
