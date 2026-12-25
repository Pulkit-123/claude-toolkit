# Token saver

**Cut how many tokens Claude Code uses, without switching to a weaker model or lower effort.**

![Three places tokens go (re-reading, storing again after idle, loaded at the start), each with the settings and habits that reduce them](../../docs/assets/token-saver/token-saver-where-tokens-go.png)

| At a glance | |
|---|---|
| For | Claude Code users who hit usage limits or want to see where their tokens go |
| Type | standalone (plain files, no `/plugin` install) |
| Works on | macOS: works · Windows: fixed, not tested on Windows |
| Needs | Claude Code and Python 3.9 or newer, no accounts or API keys |
| Version | current |

## What it does
- Reports where your own tokens go, offline, using none.
- Adds a light helper agent (`lean-worker`) so long jobs run in a side agent.
- Adds rules for `CLAUDE.md` so Claude batches calls, reads less and delegates long work.
- Guides you to set auto-compact and to switch off unused connectors and plugins.
- Offers an optional idle guard: a hook that warns once before you wake a large session after an hour away.
- Offers an optional add-on (compact-on-return) that compacts a big session when you return after a break.

Full details, habits and undo steps are in [GUIDE.md](GUIDE.md).

## See it work
![Three places tokens go and what reduces each](../../docs/assets/token-saver/token-saver-where-tokens-go.png)

The picture shows the three places tokens go. Look for the matching fix under each one.

Expected output of the report help (`python3 tools/usage_report.py --help`):

```text
usage_report.py                    last 30 days
usage_report.py --days 7
usage_report.py --split 2026-12-05 compare before and after a change
```

Look for the `--split` option: run it a week or two after setup to compare before and after.

## How it works
Every request re-reads the whole conversation. After about an hour idle, the next request also has to store all of it again. So the savings come from smaller conversations, fewer requests and less loaded at the start.

1. Run the usage report to get a baseline.
2. Set the auto-compact window (`/autocompact 400k`).
3. Switch off connectors and plugins you did not use.
4. Copy `lean-worker` to `~/.claude/agents/` and append the rules to `~/.claude/CLAUDE.md`.
5. Optionally install compact-on-return.
6. Run the report again with `--split` to compare.

The guide says the numbers in it are estimates from replaying one heavy user's last month, not measured results. In that replay, a 400k window brought use to about 74 from 100, and unused connectors off to about 71. Adding lean helpers brought it to about 56 to 62. If your sessions are already short, expect much less. compact-on-return added only about 1.5% in the replay without lean helpers, and with them it came out 2% to 5% worse, so skip it unless you often return to very large sessions.

## Works on
| macOS | Windows |
|---|---|
| works | fixed for Windows, not tested on Windows |

Ask your Claude to check it on your computer before relying on it on Windows.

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
```bash
python3 tools/usage_report.py
```
On Windows: `python tools\usage_report.py`. Success: it prints a report of your own usage.

Self-test: `python3 tools/test_usage_report.py` ends with `OK`.

## Quick reference
| Item | What it is |
|---|---|
| `tools/usage_report.py` | Usage report; options `--days N` and `--split YYYY-MM-DD` |
| `tools/test_usage_report.py` | Self-test |
| `tools/idle_guard.py` | Optional hook: warns before waking a large idle session (SETUP.md step 8) |
| `tools/test_idle_guard.py` | Self-test for the guard and the report |
| `agents/lean-worker.md` | Light helper agent |
| `agents/quick-worker.md` | Cheap Haiku helper for simple, checkable jobs |
| [MODEL-ROUTING.md](MODEL-ROUTING.md) | Which model gets which job, and when to move up |
| `rules/CLAUDE-token-rules.md` | Rules to append to `CLAUDE.md` |
| `mods/compact-on-return` | Optional add-on |
| [SETUP.md](SETUP.md) | Steps Claude follows, with a yes before each |
| [GUIDE.md](GUIDE.md) | Full guide, habits, limits, undo |

## If something breaks
See [CLAUDE.md](../../CLAUDE.md): fix small things and send a pull request, otherwise open an issue.
