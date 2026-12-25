# Setup instructions for Claude

The person asking you to follow this file wants lower token use with no loss of quality.

Rules for this setup:
- Before each step, say what will change and wait for a yes. Skipping a step is fine.
- Back up `~/.claude/settings.json` and `~/.claude/CLAUDE.md` (if they exist) before editing.
- Add to existing files. Never overwrite them. If something is already there, say so.
- Read any script or hook in this folder before running or installing it, and tell them what it does.
- Change nothing that is not listed here.
- On Windows use `python` (or `py`) wherever this file says `python3`, and `\` in paths. `~/.claude` is
  `%USERPROFILE%\.claude`. Windows has not been tested: say so, and show any error as it is.

## 1. Baseline
Run `python3 tools/usage_report.py` (last 30 days). It only reads local transcripts.
Save the output to `baseline.txt` in this folder and explain the main costs in a few lines.
If `~/.claude/projects` has no history, say so and carry on.

## 2. Auto-compact window
Ask them to type `/autocompact 400k`. Many versions already default to about 400k;
`/autocompact` alone shows the current value. Sessions already open may need a restart.

## 3. Connectors and plugins
Using the report and your own tool list, show which connectors and plugins were not used
in the last 30 days. Let them choose which to switch off. Turn them off with your
connector tool if you have one, otherwise tell them where the toggle is. Warn that the
connector switch can apply to their whole account.

## 4. Rarely used skills (optional)
In `~/.claude/settings.json`, `"skillOverrides": { "<skill-name>": "name-only" }` keeps a
skill available but lists only its name. Suggest only skills they rarely use. Check the key
is still supported by their version before adding it.

## 5. Lean helper
Copy `agents/lean-worker.md` to `~/.claude/agents/lean-worker.md`.
It appears in new sessions.

## 6. Rules
Append the contents of `rules/CLAUDE-token-rules.md` to `~/.claude/CLAUDE.md`.
If their file already has rules that conflict, show both and ask which wins.

## 7. compact-on-return (optional, recommend skipping unless they want it)
First tell them the gain is marginal and can be negative (see README), and that it is a
hook that runs on every message they type. Requirements: Claude Code 2.1.334 or later
(tested on macOS only). A desktop app may bundle a newer `claude` than the one on PATH.

    claude plugin test mods/compact-on-return
    claude plugin marketplace add "<full path to this folder>/mods"
    claude plugin install compact-on-return@token-saver-mods

If a test fails or the version is too old, do not install. This folder must stay where it
is afterwards. Tell them to restart the app.

## 8. Idle guard (optional)
A hook that stops your first message once when a session of about 200k tokens or more has been idle for
over an hour, so you can start a new session instead. Sending the same message again goes through. It runs
locally on every message you send, uses no tokens, and writes only `~/.claude/usage-idle-guard.json`.
Copy `tools/idle_guard.py` to `~/.claude/`, then add to `~/.claude/settings.json` (keep any existing hooks;
use the full path, and `python` on Windows):

    "hooks": { "UserPromptSubmit": [ { "hooks": [
      { "type": "command", "command": "python3 \"/full/path/.claude/idle_guard.py\"", "timeout": 10 }
    ] } ] }

Tell them a `SessionStart` or other existing hook stays as it is. To undo, remove that entry and the file.

## 9. Finish
List what changed, where the backups are, and how to undo each item. Suggest running
`python3 tools/usage_report.py --split <today>` after a week or two.
