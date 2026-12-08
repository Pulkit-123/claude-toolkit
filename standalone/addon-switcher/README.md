# Add-on switcher

> **macOS: works** (the author uses it). **Windows: experimental** — ask your Claude to check it on your computer before relying on it.

## What it does
Finds, switches on and switches off the Claude Code plugins you have installed, one project at a time, so unused ones cost no tokens. Plugins with hooks or local programs need your approval.

## Works on
| macOS | Windows |
|---|---|
| works | should work, not tested (it calls `claude` by name, which may need a change on Windows) |

## You need
- Claude Code with the `claude` command available in a terminal.
- Python 3.
- Some installed plugins to manage. No accounts or API keys.

## Set up
Paste this into your Claude Code:

> Read the code in standalone/addon-switcher, then set it up for me: run index.py to index my installed plugins, tell me what is on in this folder, and ask before switching anything.

## Check it works
Run `python3 index.py` once, then `python3 plug.py status` (Windows: `python`).

## If something breaks
See [CLAUDE.md](../../CLAUDE.md): fix small things and send a pull request, otherwise open an issue.
