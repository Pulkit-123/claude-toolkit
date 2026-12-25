# gate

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
8. `ty` (advisory; does not block)
9. `silenced` (`# noqa`, `# type: ignore`, and `unittest`/`pytest` skips without a reason)
10. `secrets` (private key blocks, known token prefixes, and long secret/password/token literals)

Missing tools are reported as `SKIPPED` with an install hint. Python `-m` checks run with `-P` (or a `sys.path` guard on Python < 3.11) so files in the target folder cannot shadow tools.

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
- `.gate-baseline.json` for `ruff`, `vulture`, `complexipy`, `silenced`, and `secrets` findings (tests are never baselined). Keys avoid line numbers: ruff = path + rule + message + ordinal; vulture = path + name + kind; complexipy = path + function; silenced/secrets = path + kind + ordinal.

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
test_dirs = ["app", "tools"]   # optional: run the tests in each of these folders
```

## Credit
The brief's "smallest complete change" rules, shortcut comments and review rules are adapted from [ponytail](https://github.com/DietrichGebert/ponytail) (MIT, Dietrich Gebert), v5.4.0, 14 Dec 2026.
