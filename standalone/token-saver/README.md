# Token saver

> **macOS: works** (the author uses it). **Windows: experimental** — ask your Claude to check it on your computer before relying on it.

## What it does
Settings and habits that cut Claude Code token use without a weaker model: a usage report, a light helper agent, rules for `CLAUDE.md` and an optional auto-compact add-on. Full details in [GUIDE.md](GUIDE.md).

## Works on
| macOS | Windows |
|---|---|
| works | should work, not tested |

## You need
- Claude Code (the optional compact-on-return add-on needs 2.1.334 or newer).
- Python 3 for the usage report ([python.org](https://www.python.org/downloads/); on Windows tick "Add to PATH").
- No accounts or API keys.

## Set up
Paste this into your Claude Code:

> Read SETUP.md in standalone/token-saver and set this up for me. Check my operating system first, show me each change, and ask before making it.

## Check it works
`python3 tools/usage_report.py` (Windows: `python tools\\usage_report.py`) prints a report of your own usage.

## If something breaks
See [CLAUDE.md](../../CLAUDE.md): fix small things and send a pull request, otherwise open an issue.
