# cleancheck: Python and JavaScript code quality checker (no AI, no installs)

> **macOS: works** (the author uses it). **Windows: not tested**; ask your Claude to check it on your computer before relying on it.

## What it does
Finds code that is too long, too complex, duplicated, tangled or hiding errors, using only Python's standard library. No AI tokens, no network. Rules: file and function length, cyclomatic complexity, nesting depth, argument count, duplicate function bodies across folders, import cycles, layer breaks, dead private names, broad excepts. A baseline file lets old code pass while new code is held to the bar.

## You need
- Python 3.11 or newer (it reads config with `tomllib`). Nothing else.

## Set up
Paste this into your Claude Code:

> Read standalone/cleancheck, run it on my project folder, and tell me the top findings. Do not change my code.

## Check it works
`python3 -m unittest discover -s . -p "test_*.py"` inside this folder ends with `OK`; `python3 cleancheck.py .` reports `Total: 0`.

Zero-dependency Python 3 static code quality checker (standard library only).

## Usage

```bash
python3 cleancheck.py <folder> [--json] [--baseline FILE] [--write-baseline FILE] [--config FILE]
```

- Exits `0` if no new findings, `1` otherwise.
- Text output: `path:line  RULE  message`, followed by per-rule summary counts.

## Rules

| Rule | Default | Description |
| --- | --- | --- |
| `FILE_LONG` | 500 lines | File exceeds line limit (Python & approximate JS/TS) |
| `FUNC_LONG` | 60 lines | Function exceeds line limit (Python & approximate JS/TS) |
| `FUNC_COMPLEX` | 12 | Cyclomatic complexity (`if`/`for`/`while`/`except`/`with`/bool ops/comprehension `if`s) |
| `NEST_DEEP` | 4 | Control-flow nesting depth (`elif` does not add depth) |
| `ARGS_MANY` | 7 | Function parameter count (excludes leading `self`/`cls` on methods) |
| `DUP_BODY` | 8+ lines | Identical normalised function bodies across 2+ locations |
| `IMPORT_CYCLE` | — | Circular local module imports (relative & absolute) |
| `LAYER_BREAK` | — | Cross-layer imports disallowed by `[layers]` |
| `DEAD_PRIVATE` | — | Module-level `_name` never referenced locally or imported elsewhere |
| `BROAD_EXCEPT` | — | Bare `except:` or `except Exception: pass` |

## Configuration (`cleancheck.toml`)

Place `cleancheck.toml` in the root folder (or in subfolders for per-folder overrides):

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

## Suppression & Baselines

- Inline suppression: `# cleancheck: ignore RULE` (or `// cleancheck: ignore RULE` in JS/TS) on the offending line or `def` line.
- Baselines: `--write-baseline baseline.json` records findings by `(path, rule, name)` (independent of line numbers). Pass `--baseline baseline.json` on subsequent runs to report only new findings.

## If something breaks
See [CLAUDE.md](../../CLAUDE.md): fix small things and send a pull request, otherwise open an issue.
