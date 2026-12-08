# Add-on switcher

> **macOS: works** (the author uses it). **Windows: fixed, not tested on Windows**; ask your Claude to check it on your computer before relying on it.

## What it does
Finds, switches on and switches off the Claude Code plugins you have installed, one project at a time, so unused ones cost no tokens. Plugins with hooks or local programs need your approval.

## Works on
| macOS | Windows |
|---|---|
| works | fixed for Windows, not tested on Windows |

## You need
- The `claude` command in a terminal (the desktop app alone does not add it). [Official steps](https://code.claude.com/docs/en/setup):
  1. macOS: `curl -fsSL https://claude.ai/install.sh | bash`
  2. Windows, in PowerShell: `irm https://claude.ai/install.ps1 | iex`
  3. Open a new terminal and run `claude --version`.
- Python 3.9 or newer, free, from [python.org](https://www.python.org/downloads/) (Windows: add it to PATH if the installer offers it).
- Some installed plugins to manage. No accounts or API keys beyond your Claude Code sign-in.

## Set up
Paste this into your Claude Code:

> Read the code in standalone/addon-switcher, then set it up for me: run index.py to index my installed plugins, tell me what is on in this folder, and ask before switching anything.

## Check it works
Run `python3 index.py` once, then `python3 plug.py status` (Windows: `python`). Self-test, which changes nothing:
`python3 test_plug.py` ends with `OK`. `plug.py profiles` lists the author's bundles; names you do not have are skipped.

## If something breaks
See [CLAUDE.md](../../CLAUDE.md): fix small things and send a pull request, otherwise open an issue.
