# Add-on switcher

**Switch Claude Code plugins on and off one project at a time, so the ones you are not using cost no tokens.**

![Terminal showing the real output of python3 plug.py --help](../../docs/assets/addon-switcher/addon-switcher-help.png)

| At a glance | |
|---|---|
| For | Claude Code users with many installed plugins |
| Type | standalone (plain files, no `/plugin` install) |
| Works on | macOS: works · Windows: fixed, not tested on Windows |
| Needs | `claude` command, Python 3.9 or newer, some installed plugins |
| Version | current |

## What it does
- Finds installed skills and plugins by keyword, plus plugins not yet installed.
- Switches plugins on or off for the current folder only (add `--everywhere` for all folders).
- Switches a whole bundle of plugins on or off with `use` and `drop`.
- Shows what is on in the current folder.
- Holds back plugins with hooks or local programs until you approve them.

## See it work
![Real output of plug.py --help](../../docs/assets/addon-switcher/addon-switcher-help.png)

This is the real `--help` output. Look for the command list and the note on `--approved`.

![plug.py commands: status, find, on, restart, off, plus profiles with use and drop, and the approval needed for hooks](../../docs/assets/addon-switcher/addon-switcher-flow.png)

The flow: check status, find, switch on, restart the session, switch off when done.

Expected output of a held-back plugin (from `plug.py`):

```text
SKIPPED <plugin>: it <reason>. Ask the user, then add --approved.
```

Look for `SKIPPED`: the plugin was not switched on because it has hooks or starts a local program.

## How it works
1. `index.py` indexes your installed plugins.
2. `plug.py status` shows what is on in this folder.
3. `plug.py find WORD` searches for a plugin, or `plug.py profiles` lists bundles.
4. `plug.py on NAME` (or `use PROFILE`) switches it on in this folder only.
5. Restart the Claude session in that folder.
6. `plug.py off NAME` (or `drop PROFILE`) when it no longer helps.

The "ask first" check is enforced in code: a plugin that has hooks or starts a local program is skipped unless you pass `--approved`, which means you have said yes to that plugin.

## Works on
| macOS | Windows |
|---|---|
| works | fixed for Windows, not tested on Windows |

Ask your Claude to check it on your computer before relying on it on Windows.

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
Run `python3 index.py` once, then `python3 plug.py status` (Windows: `python`). Success: it lists what is on in this folder.

Self-test, which changes nothing: `python3 test_plug.py` ends with `OK`.

`plug.py profiles` lists the author's bundles; names you do not have are skipped.

## Quick reference
| Command | What it does |
|---|---|
| `plug.py status` | What is on in the current folder |
| `plug.py find WORD [WORD...]` | Search installed skills (with file paths), plugins not yet installed, and every claudecowork.im listing |
| `plug.py profiles` | Show the task bundles |
| `plug.py on NAME [NAME...]` | Switch on in the current folder only |
| `plug.py off NAME [NAME...]` | Switch off in the current folder |
| `plug.py use PROFILE` | Switch on a whole bundle |
| `plug.py drop PROFILE` | Switch that bundle off again |
| `--everywhere` | With on/off: change all folders |
| `--approved` | Needed for plugins with hooks or local programs |

NAME is a plugin name (`data`) or full id (`data@knowledge-work-plugins`).

## If something breaks
See [CLAUDE.md](../../CLAUDE.md): fix small things and send a pull request, otherwise open an issue.
