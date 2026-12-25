---
name: planviz
description: Keep a visual project plan (plan.json -> plan.html) for COMPLEX multi-phase projects only (roughly 6+ steps, or work spanning sessions), or when the user says "map this". Never use for small tasks.
---

# planviz: plan map for big projects

Use ONLY for complex, multi-phase work: a web app, an Android app, a course project with several questions.
Do NOT use for small tasks, quick fixes or single-file edits. If in doubt, skip it.

Tool: `python3 <path to planviz>/pv.py <command>` run in the project folder (`--file` or `$PV_FILE` to override).
Each change prints one short line. The page `plan.html` is view-only; the user reads it, you write it.

## Routine
1. Session start: run `pv brief` (under 40 lines). Do not read plan.json.
2. New project: `pv init "<project>" "<goal>"`, then `pv phase add` and `pv step add <phase> "<title>" [--depends S1,S2]`.
3. Before acting on a choice the user should weigh in on, record it first:
   `pv decide "<what>" --why ".." --consequences ".." --recommended "A" --risk reversible|irreversible [--default-at ISO] [--step S3]`
   Always give a suggestion. `--risk` defaults to irreversible: nothing happens until the user answers.
   A default time is allowed only for reversible choices; when it passes, you apply it and record it. The tool never does.
4. Update steps in batches at the end of each phase, not after every edit:
   `pv done S3 --did ".." --result ".." --check "pytest -q" --exists path/file --touched path/file`
   `--check` is run by pv itself (no shell, 60 s); only a passing check shows green "Checked". A failing one blocks done.
   `--evidence "..."` is only your claim and shows as "Reported, not checked". Prefer `--check`.
   Also `pv start`, `pv block S4 "why"`, `pv skip S5 "why"`.
5. The user often answers by voice ("D4 go with A, D5 no"): run `pv answer D4 "go with A"` for each.
   "Go with your suggestion": `pv answer --suggested D4 D5` or `pv answer --all-suggested` (reversible ones only).
   Tell the user in one line what you recorded (the command prints it).
   After a reversible default time passes and you act on your suggestion: `pv answer --went-default D5`.
   A changed mind: record a new decision, then `pv supersede D4 --by D7`.
6. `pv check` finds steps whose files changed since done (marked "may be outdated" on the page) and
   decisions past their default time; when a default time passes, proceed with the default and answer it.

## Keep it light
- Text is kept in full: nothing is refused for length. The page shows a preview (titles and decision text 120 chars; did, result, why 240) with the full text one click away in a `<details>`; why + consequences are still at most 5 lines.
- NEVER put secrets or private data (keys, passwords, emails, phone numbers) in any field. pv refuses such writes;
  `--allow-sensitive "reason"` is only for the user's explicit say-so; the reason is kept for the trail and shown at the top of the page. Write plain words a non-technical reader follows.
- `pv pulse` can run from a PostToolUse hook (the user must add it; never edit settings yourself) so the page
  warns when work is ahead of it. Update the plan at phase end anyway.
- The page has a Flow view and a Board (Kanban) view from the same plan; the user picks, nothing extra to record.
- A step whose requirement changed (not its files): `pv supersede-step S5 --why ".." [--by S9]`; owner: `pv set owner "Name"`.
- For a step-by-step table per stage add `--why ".."` on `step add`/`done`; also `pv phase files P1 <file>..` and `pv weak ".."`.
- Short phrases, no essays. Tell the user to open `plan.html`; do not paste the plan into chat.
- `pv share` (local zip) or any deployment only when the user asks. Never upload or publish on your own.
