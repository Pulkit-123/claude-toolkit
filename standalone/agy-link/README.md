# agy-link

## What it does
Lets Claude Code hand a coding task to Google Antigravity (`agy`), to save Claude allowance. The script copies the project as a backup, lets Antigravity edit it, runs your test command in a macOS sandbox, sends failures back, has a second Antigravity run review the diff, and prints a short report. `plan` suggests how much to delegate from both allowances.

## Works on
| System | Status |
|---|---|
| macOS | tested (unit tests; in daily use by the author) |
| Windows | not tested. Running tests (`--test`, `--gate`) is not possible: it uses the macOS `sandbox-exec` |

## You need
- Python 3.11 or newer.
- Antigravity's command-line tool `agy`, signed in with your own Google account. Allowances depend on your plan (the author uses a paid one).
  1. macOS or Windows: install Antigravity from https://antigravity.google and set up its command-line tool as its documentation says (steps not verified here).
  2. Run `agy` once and sign in yourself.
  3. Check: `agy usage --json` prints your quota.
- Optional: keep the `buildkit` and `reuse-map` folders of this repo beside this one (a clone already does) for `--gate`, the coding brief and the code index.

Your project's files are sent to Google by Antigravity. It refuses folders that hold secret-looking files (`.env`, `*.pem`, ...), but check for yourself that the project may be shared.

## Set up
Paste into your Claude Code:

> Read standalone/agy-link/README.md and delegate.py. Check that agy is installed and signed in; I will sign in myself. Run the tests. Then propose, and ask before adding, a short rule in my CLAUDE.md saying when you should hand work to Antigravity.

Settings (environment variables, all optional):

| Variable | Default | Meaning |
|---|---|---|
| `AGY_BIN` | `agy` on PATH, else `~/.local/bin/agy` | the command |
| `AGY_BUILD_MODEL` | `gemini-helium-high` | model that writes; check `agy` for the names you have |
| `AGY_REVIEW_MODEL` | `claude-sonnet-5-5-medium` | model that reviews |
| `AGY_BACKUPS` | `~/.agy-link/backups` | project copies and logs (delete old ones yourself) |
| `AGY_SYNC_SKILLS` | empty | skill names from `~/.claude/skills` to copy into Antigravity; replaces its copy of the same name |

## Check it works
```bash
python3 -m unittest
python3 delegate.py quota
```
Success: the tests end with `OK` (they do not call Antigravity); `quota` prints percentages.

To delegate:
```bash
python3 delegate.py --dir ~/projects/app --task "goal, and what done means" --test "python3 -m unittest"
```
`RESULT: DONE` means the tests passed and the review cleared it.

## If something breaks
See [CLAUDE.md](../../CLAUDE.md): fix small things and send a pull request, otherwise open an issue.
