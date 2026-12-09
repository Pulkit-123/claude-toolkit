# gate: one command to check AI-written Python code (tests, ruff, vulture, complexity, architecture)

> **macOS: works** (the author uses it). **Windows: not tested**; ask your Claude to check it on your computer before relying on it.

## What it does
Runs your tests and the best open-source Python quality tools in one command, and as a Claude Code Stop hook sends the agent back to fix problems before it finishes. Works for code written by Claude Code, Antigravity, or you. Missing tools are skipped with an install hint.

## You need
- Python 3.11 or newer.
- The checkers, from their own sources (all free): `pip install ruff vulture complexipy import-linter tach` ([ruff](https://github.com/astral-sh/ruff), [vulture](https://github.com/jendrikseipp/vulture), [complexipy](https://github.com/rohaquinlop/complexipy), [import-linter](https://github.com/seddonym/import-linter), [tach](https://github.com/tach-org/tach)). Pip may warn that its scripts folder is not on PATH; the gate finds it anyway.
- The [cleancheck](../cleancheck) folder next to this one.

## Set up
Paste this into your Claude Code:

> Read standalone/buildkit/README.md and SETUP.md. Tell me which of the checkers are missing, install them after I say yes, then run the gate on my project. Ask before adding the Stop hook to my settings.

## Check it works
`python3 -m unittest discover -s . -p "test_*.py"` ends with `OK`, and `python3 gate.py .` shows PASS or SKIPPED on every line.

One command that checks Python code quality across tests, linting, dead code, complexity, architecture contracts, and `cleancheck`.

## Usage

```bash
python3 gate.py <folder> [--baseline] [--fix] [--json] [--hook]
python3 gate.py --init <folder> [--force]
```

Checks run in order:
1. `tests` (`pytest -q` if available, else `unittest discover`; skipped if no test files)
2. `ruff` (`--fix` applies auto-fixes)
3. `vulture` (`--min-confidence 80`, plus `vulture_whitelist.py` if present)
4. `complexipy` (`--failed --plain`)
5. `import-linter` (only if `.importlinter` or `[tool.importlinter]` exists)
6. `cleancheck` (uses `.cleancheck-baseline.json` if present)
7. `tach` (only if `tach.toml` exists)

Missing tools are reported as `SKIPPED` with an install hint.

## Exit Codes

- `0`: all checks passed or skipped
- `2`: one or more checks failed (or CLI usage error)

## Hook Mode (`--hook`)

Reads Claude Code Stop hook JSON from `stdin`:
- Inside a git work tree (`git rev-parse --show-toplevel`), selects `.py` files in the folder that `git status --porcelain -z` reports as modified, added, renamed, or untracked-and-not-ignored (ignoring deleted files). Outside git (or if `git` is missing), falls back to `.py` files modified within `hook_recent_minutes` (default `45`). Exits `0` silently when `stop_hook_active` is `true` or no files match.
- Ignores folders listed in `hook_skip_folders` and any folder containing a `.gate-off` file.
- Judges only those selected files: `ruff` checks only those files, `cleancheck` runs with `--json` and keeps only findings in those files, and `import-linter` runs only if a selected file is inside its configured `root_package`.
- Runs the fast path (`ruff`, `import-linter` if applicable, `cleancheck`) within a 20s budget unless `gate.toml` sets `hook_full = true`.
- Fails open (`0`) on timeouts, missing tools, or internal errors; writes failure summaries to `stderr` and exits `2`.

## Baselines (`--init`)

```bash
python3 gate.py <folder> --init [--force]
```

Writes two files in the folder so old code passes while new code is held to the bar:
- `.cleancheck-baseline.json` (via `cleancheck.py --write-baseline`).
- `.gate-baseline.json` for `ruff`, `vulture` and `complexipy` findings (tests are never baselined). Keys avoid line numbers: ruff = path + rule + message + ordinal; vulture = path + name + kind; complexipy = path + function.

Normal and `--hook` runs drop baselined findings before counting. New findings fail; fewer findings than baselined still pass; the baseline only changes through `--init --force`. A missing file means no suppression. `--init` refuses to run if either file exists unless `--force` is given.

`gate.toml` `exclude` is also passed to cleancheck (merged into a temporary `--config`, keeping the folder's own `cleancheck.toml`).

## Config (`gate.toml`)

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
