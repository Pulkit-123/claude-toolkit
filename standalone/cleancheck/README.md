# cleancheck

**A code quality checker for Python and JavaScript that finds long, complex, duplicated or tangled code, with no AI and no installs.**

![Terminal showing cleancheck listing eight findings (import cycle, bare except, duplicate function, long function, deep nesting) on a sample project.](../../docs/assets/cleancheck/cleancheck-findings.png)

| At a glance | |
|---|---|
| For | Anyone who writes or reviews Python or JS/TS code, including code written by AI |
| Type | Standalone (plain files) |
| Works on | macOS: works (the author uses it) · Windows: not tested |
| Needs | Python 3.11 or newer, nothing else |
| Version | current |

## What it does
- Flags files and functions that are too long, too complex or nested too deeply.
- Flags functions with too many arguments and identical function bodies across folders.
- Finds import cycles, layer breaks, dead private names and broad excepts.
- Uses only Python's standard library: no AI tokens, no network.
- Lets old code pass through a baseline file, while new code is held to the bar.

## See it work
Findings on a sample project: one line per problem as `path:line  RULE  message`, then per-rule counts. Look for the rule name in the second column.

![Terminal showing cleancheck listing eight findings (import cycle, bare except, duplicate function, long function, deep nesting) on a sample project.](../../docs/assets/cleancheck/cleancheck-findings.png)

Baselines: a baseline is written, a clean run passes, then a new bare `except` fails with exit 1.

![Terminal showing a baseline being written, a clean run passing, then a new bare except failing with exit 1.](../../docs/assets/cleancheck/cleancheck-baseline.png)

On this tool's own folder a clean run reports:

```
Total: 0
```

## How it works
1. It scans the folder for Python and JS/TS files (skipping anything in `exclude`).
2. It applies each rule with its limit from the defaults or from `cleancheck.toml`.
3. It drops findings recorded in the baseline file, if you pass one.
4. It prints the findings and exits `0` if there are no new ones, `1` otherwise.

## Works on

| System | Status |
|---|---|
| macOS | works (the author uses it) |
| Windows | not tested; ask your Claude to check it on your computer before relying on it |

## You need
- Python 3.11 or newer (it reads config with `tomllib`). Nothing else.

## Set up
Paste this into your Claude Code:

> Read standalone/cleancheck, run it on my project folder, and tell me the top findings. Do not change my code.

## Check it works
Inside this folder:

```bash
python3 -m unittest discover -s . -p "test_*.py"
python3 cleancheck.py .
```

Success: the first ends with `OK`; the second reports `Total: 0`.

## Quick reference

```bash
python3 cleancheck.py <folder> [--json] [--baseline FILE] [--write-baseline FILE] [--config FILE]
```

Exits `0` if no new findings, `1` otherwise.

| Rule | Default | Description |
| --- | --- | --- |
| `FILE_LONG` | 500 lines | File exceeds line limit (Python and approximate JS/TS) |
| `FUNC_LONG` | 60 lines | Function exceeds line limit (Python and approximate JS/TS) |
| `FUNC_COMPLEX` | 12 | Cyclomatic complexity (`if`/`for`/`while`/`except`/`with`/bool ops/comprehension `if`s) |
| `NEST_DEEP` | 4 | Control-flow nesting depth (`elif` does not add depth) |
| `ARGS_MANY` | 7 | Function parameter count (excludes leading `self`/`cls` on methods) |
| `DUP_BODY` | 8+ lines | Identical normalised function bodies across 2+ locations |
| `IMPORT_CYCLE` | none | Circular local module imports (relative and absolute) |
| `LAYER_BREAK` | none | Cross-layer imports disallowed by `[layers]` |
| `DEAD_PRIVATE` | none | Module-level `_name` never referenced locally or imported elsewhere |
| `BROAD_EXCEPT` | none | Bare `except:` or `except Exception: pass` |

Configuration: put `cleancheck.toml` in the root folder (or in subfolders for per-folder overrides):

```toml
file_long = 500
func_long = 60
func_complex = 12
nest_deep = 4
args_many = 7
dup_min_lines = 8
exclude = ["generated"]

[layers]
shared = []
features = ["shared"]
```

Suppression and baselines:
- Inline: `# cleancheck: ignore RULE` (or `// cleancheck: ignore RULE` in JS/TS) on the offending line or `def` line.
- Baselines: `--write-baseline baseline.json` records findings by `(path, rule, name)`, independent of line numbers. Pass `--baseline baseline.json` on later runs to report only new findings.

## If something breaks
See [CLAUDE.md](../../CLAUDE.md): fix small things and send a pull request, otherwise open an issue.
