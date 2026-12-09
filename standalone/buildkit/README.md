# buildkit: the code quality gate

**One command that runs your tests and the best open-source Python quality tools, and sends an AI agent back to fix problems before it says it is done.**

![Terminal showing gate.py with ruff, vulture and complexipy failing, each followed by a fix hint.](../../docs/assets/buildkit/gate-fail.png)

| At a glance | |
|---|---|
| For | Anyone who has Claude Code, Antigravity or other AI write Python for them, or writes it themselves |
| Type | Standalone (plain files) |
| Works on | macOS: works (the author uses it) · Windows: not tested |
| Needs | Python 3.11 or newer, the checkers below (free), and the cleancheck folder |
| Version | current |

## What it does
- Runs tests, ruff, vulture, complexipy, import-linter, cleancheck and (optionally) tach in one command.
- Prints PASS, FAIL or SKIPPED per check, with a fix hint on failures.
- Works as a Claude Code Stop hook: Claude cannot finish while the files it changed fail the gate.
- Records old problems in baselines so only new problems fail.
- Works for code written by Claude Code, Antigravity, or you. Missing tools are skipped with an install hint.

## See it work
A failing run: ruff, vulture and complexipy fail, each with a hint on how to fix it. Look for the FAIL lines and the hints under them.

![Terminal showing gate.py with ruff, vulture and complexipy failing, each followed by a fix hint.](../../docs/assets/buildkit/gate-fail.png)

Note: the gate-fail image shows `cleancheck (17 findings)`, while standalone [cleancheck](../cleancheck) finds 8 on the same sample. The counts differ because the gate runs cleancheck with its own settings (for example it passes `gate.toml` `exclude` to it and uses `.cleancheck-baseline.json` if present). I could not confirm from the code exactly which setting accounts for the gap.

A first run on existing code: `--init` writes the baselines, then every check passes.

![Terminal showing gate.py --init writing baselines, then every check passing.](../../docs/assets/buildkit/gate-pass.png)

### Does the coding brief help?
[CODING-BRIEF.md](CODING-BRIEF.md) is a short list of rules to paste into your `CLAUDE.md` or `AGENTS.md`. A small trial compared runs with and without it.

![Table comparing with-brief and without-brief runs on over-limit tasks, function length, tests and source lines.](../../docs/assets/ab-trial/ab-trial-summary.png)

![Bar chart: tasks with an over-limit function, 0 of 5 with the coding brief versus 4 of 5 without.](../../docs/assets/ab-trial/ab-trial-complexity.png)

![Grouped bar chart of longest function length per task, with brief versus without, and the 60-line limit.](../../docs/assets/ab-trial/ab-trial-longest-function.png)

With the brief, 0 of 5 tasks had an over-limit function; without it, 4 of 5 did. Honest caveat: this is 5 small tasks, one model, and it measures only quality the gate can see. Treat it as a signal, not proof.

## How it works
A baseline records old findings once; new findings fail the gate.

![Diagram of baselines: old findings are recorded once and ignored, new findings fail the gate.](../../docs/assets/buildkit/gate-baseline-flow.png)

The Stop hook: Claude finishes, the gate checks changed files, exit 2 sends Claude back to fix, exit 0 lets it finish. Errors and timeouts fail open.

![Diagram of the Stop hook: Claude finishes, the gate checks changed files, exit 2 sends Claude back to fix, exit 0 finishes; fail-open on errors.](../../docs/assets/buildkit/gate-hook.png)

1. `python3 gate.py <folder>` runs the checks below in order.
2. Baselined findings are dropped before counting.
3. Any failing check gives exit `2`; otherwise `0`.
4. In `--hook` mode it reads the Stop hook JSON, judges only recently changed `.py` files, and stays within a 20 second budget.

## Works on

| System | Status |
|---|---|
| macOS | works (the author uses it) |
| Windows | not tested; ask your Claude to check it on your computer before relying on it |

## You need
- Python 3.11 or newer.
- The checkers, from their own sources (all free): `pip install ruff vulture complexipy import-linter tach` ([ruff](https://github.com/astral-sh/ruff), [vulture](https://github.com/jendrikseipp/vulture), [complexipy](https://github.com/rohaquinlop/complexipy), [import-linter](https://github.com/seddonym/import-linter), [tach](https://github.com/tach-org/tach)). Pip may warn that its scripts folder is not on PATH; the gate finds it anyway.
- The [cleancheck](../cleancheck) folder next to this one.

More detail (the optional skills this approach uses, the Stop hook entry for `settings.json`): [SETUP.md](SETUP.md).

## Set up
Paste this into your Claude Code:

> Read standalone/buildkit/README.md and SETUP.md. Tell me which of the checkers are missing, install them after I say yes, then run the gate on my project. Ask before adding the Stop hook to my settings.

## Check it works
Inside this folder:

```bash
python3 -m unittest discover -s . -p "test_*.py"
python3 gate.py .
```

Success: the first ends with `OK`; the second shows PASS or SKIPPED on every line.

## Quick reference

```bash
python3 gate.py <folder> [--baseline] [--fix] [--json] [--hook]
python3 gate.py --init <folder> [--force]
```

Checks, in order:

| # | Check | Notes |
|---|---|---|
| 1 | `tests` | `pytest -q` if available, else `unittest discover`; skipped if no test files |
| 2 | `ruff` | `--fix` applies auto-fixes |
| 3 | `vulture` | `--min-confidence 80`, plus `vulture_whitelist.py` if present |
| 4 | `complexipy` | `--failed --plain` |
| 5 | `import-linter` | only if `.importlinter` or `[tool.importlinter]` exists |
| 6 | `cleancheck` | uses `.cleancheck-baseline.json` if present |
| 7 | `tach` | only if `tach.toml` exists |

Exit codes: `0` all checks passed or skipped; `2` one or more failed (or CLI usage error).

### Hook mode (`--hook`)
Reads Claude Code Stop hook JSON from `stdin`:
- Inside a git work tree, selects `.py` files that `git status --porcelain -z` reports as modified, added, renamed, or untracked-and-not-ignored (deleted files ignored). Outside git (or if `git` is missing), uses `.py` files modified within `hook_recent_minutes` (default `45`). Exits `0` silently when `stop_hook_active` is `true` or no files match.
- Ignores folders listed in `hook_skip_folders` and any folder containing a `.gate-off` file.
- Judges only those files: `ruff` checks only them, `cleancheck` runs with `--json` and keeps only findings in them, and `import-linter` runs only if a selected file is inside its configured `root_package`.
- Runs the fast path (`ruff`, `import-linter` if applicable, `cleancheck`) within a 20s budget unless `gate.toml` sets `hook_full = true`.
- Fails open (`0`) on timeouts, missing tools, or internal errors; writes failure summaries to `stderr` and exits `2`.

### Baselines (`--init`)
`python3 gate.py <folder> --init [--force]` writes two files in the folder:
- `.cleancheck-baseline.json` (via `cleancheck.py --write-baseline`).
- `.gate-baseline.json` for `ruff`, `vulture` and `complexipy` findings (tests are never baselined). Keys avoid line numbers: ruff = path + rule + message + ordinal; vulture = path + name + kind; complexipy = path + function.

Normal and `--hook` runs drop baselined findings before counting. New findings fail; fewer findings than baselined still pass; the baseline only changes through `--init --force`. A missing file means no suppression. `--init` refuses to run if either file exists unless `--force` is given.

### Config (`gate.toml`)
`exclude` is also passed to cleancheck (merged into a temporary `--config`, keeping the folder's own `cleancheck.toml`).

```toml
exclude = ["dist"]
hook_full = false
hook_recent_minutes = 45
hook_skip_folders = ["legacy"]
min_confidence = 80
skip = ["vulture"]
```

## If something breaks
See [CLAUDE.md](../../CLAUDE.md): fix small things and send a pull request, otherwise open an issue.
