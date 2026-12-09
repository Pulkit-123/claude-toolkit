# reuse-map

**A short index of the code you already have, so Claude reuses a function instead of writing a copy.**

![Terminal showing reuse_map.py printing a compact index of files and public functions in a sample project.](../../docs/assets/reuse-map/reuse-map-output.png)

| At a glance | |
|---|---|
| For | Anyone letting Claude add code to a Python project |
| Type | Standalone (plain files) |
| Works on | macOS: works (the author uses it) · Windows: not tested |
| Needs | Python 3.11 or newer, nothing else |
| Version | current |

## What it does
- Prints each Python file's one-line description, then each public top-level function and class with its argument names and first docstring line.
- Searches the index with `--find` ("is there already something that does X?").
- Skips tests, dot-folders, virtual environments, `third_party`, `node_modules` and names starting with an underscore.
- Uses only Python's standard library: no AI tokens, no network.

## See it work
The index: files, then their public functions. Look for the one-line descriptions.

![Terminal showing reuse_map.py printing a compact index of files and public functions in a sample project.](../../docs/assets/reuse-map/reuse-map-output.png)

Searching for `tax price` returns the matching function.

![Terminal showing reuse_map.py --find tax price returning the matching function.](../../docs/assets/reuse-map/reuse-map-find.png)

Run on this tool's own folder, the output starts with:

```
reuse_map.py - Print a compact index...
```

## How it works
1. Before writing a new function or class, run `python3 reuse_map.py <project folder>` and read the output.
2. Run `python3 reuse_map.py <project folder> --find <words for the thing you are about to write>`.
3. If a match exists, read that file and reuse or extend it instead of writing a copy.
4. If the output says entries were omitted, use `--find` rather than raising `--max-chars`.
5. Do not paste the map into instruction files; generate it fresh each time.

## Works on
Python files (`.py`) only. Output is capped at 6000 characters by default, with a line saying how many entries were left out.

| System | Status |
|---|---|
| macOS | works (the author uses it) |
| Windows | not tested; ask your Claude to check it on your computer before relying on it |

## You need
- Python 3.11 or newer (it reads `reuse-map.toml` with `tomllib`). Nothing else.

## Set up
Paste this into your Claude Code:

> Read standalone/reuse-map, run it on my project folder, and show me the first 25 lines. Do not change my code.

## Check it works
Inside this folder:

```bash
python3 -m unittest discover -s . -p "test_*.py"
python3 reuse_map.py .
```

Success: the first ends with `OK`; the second prints `reuse_map.py - Print a compact index...` followed by its functions.

## Quick reference

```bash
python3 reuse_map.py <folder> [--out FILE] [--max-chars N] [--exclude NAME ...] [--find WORDS ...] [--private]
```

| Option | Meaning |
|---|---|
| `--out FILE` | write the index to a file |
| `--max-chars N` | output cap (default 6000) |
| `--exclude NAME ...` | skip these names |
| `--find WORDS ...` | search the index |
| `--private` | include private (underscore) names |

Optional `reuse-map.toml` in the folder: `exclude = ["generated", "old_script.py"]`.

## If something breaks
See [CLAUDE.md](../../CLAUDE.md): fix small things and send a pull request, otherwise open an issue.
