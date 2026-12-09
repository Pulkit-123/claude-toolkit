# reuse-map: a compact index of existing code, so Claude reuses instead of rewriting

> **macOS: works** (the author uses it). **Windows: not tested**; ask your Claude to check it on your computer before relying on it.

## What it does
Prints a short index of the reusable Python code in a folder: each file's one-line description, then each public top-level function and class with its argument names and first docstring line. `--find` searches the index ("is there already something that does X?"). It uses only Python's standard library. No AI tokens, no network. It skips tests, dot-folders, virtual environments, `third_party`, `node_modules` and names starting with an underscore.

## Works on
Python files (`.py`). Output is capped at 6000 characters by default, with a line saying how many entries were left out.

## You need
- Python 3.11 or newer (it reads `reuse-map.toml` with `tomllib`). Nothing else.

## Set up
Paste this into your Claude Code:

> Read standalone/reuse-map, run it on my project folder, and show me the first 25 lines. Do not change my code.

Usage:

```bash
python3 reuse_map.py <folder> [--out FILE] [--max-chars N] [--exclude NAME ...] [--find WORDS ...] [--private]
```

Optional `reuse-map.toml` in the folder: `exclude = ["generated", "old_script.py"]`.

## How Claude should use it
1. Before writing a new function or class, run `python3 reuse_map.py <project folder>` and read the output.
2. Then run `python3 reuse_map.py <project folder> --find <words for the thing you are about to write>`.
3. If a match exists, read that file and reuse or extend it instead of writing a copy.
4. If the output says entries were omitted, use `--find` rather than raising `--max-chars`.
5. Do not paste the map into instruction files; generate it fresh each time.

## Check it works
`python3 -m unittest discover -s . -p "test_*.py"` inside this folder ends with `OK`; `python3 reuse_map.py .` prints `reuse_map.py - Print a compact index...` followed by its functions.

## If something breaks
See [CLAUDE.md](../../CLAUDE.md): fix small things and send a pull request, otherwise open an issue.
