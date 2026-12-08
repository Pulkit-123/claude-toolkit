# Token saver

> **macOS: works** (the author uses it). **Windows: fixed, not tested on Windows**; ask your Claude to check it on your computer before relying on it.

## What it does
Settings and habits that cut Claude Code token use without a weaker model: a usage report, a light helper agent, rules for `CLAUDE.md` and an optional auto-compact add-on. Full details in [GUIDE.md](GUIDE.md).

## Works on
| macOS | Windows |
|---|---|
| works | fixed for Windows, not tested on Windows |

## You need
- Claude Code (the optional compact-on-return add-on needs 2.1.334 or newer).
- Python 3.9 or newer for the usage report, free:
  1. macOS: run `python3 --version`; if missing, install from [python.org](https://www.python.org/downloads/).
  2. Windows: install from [python.org](https://www.python.org/downloads/windows/) and, if the installer offers it, add Python to PATH. Then `python --version`.
- No accounts or API keys.

## Set up
Paste this into your Claude Code:

> Read SETUP.md in standalone/token-saver and set this up for me. Check my operating system first, show me each change, and ask before making it.

## Check it works
`python3 tools/usage_report.py` (Windows: `python tools\usage_report.py`) prints a report of your own usage.
Self-test: `python3 tools/test_usage_report.py` ends with `OK`.

## If something breaks
See [CLAUDE.md](../../CLAUDE.md): fix small things and send a pull request, otherwise open an issue.
