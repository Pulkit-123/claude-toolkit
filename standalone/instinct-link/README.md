# Instinct link (macOS only)

> **macOS only; works** (the author uses it). It cannot work on Windows.

## What it does
Lets Claude Code exchange messages with **one** iMessage contact (such as your Instinct assistant) and nobody else. It stops at 20 messages an hour and the watcher turns itself off after 30 minutes.

## Works on
| macOS | Windows |
|---|---|
| works | **not possible**: it depends on Apple's Messages app |

## You need
- A Mac signed in to iMessage, and Python 3.
- Your own assistant reachable over iMessage, and its number or Apple ID.
- Full Disk Access for the app that runs Claude Code, so it can read Messages: System Settings > Privacy & Security > Full Disk Access. Grant it yourself, understand that it is a broad permission, then restart the app.
- No API keys.

## Set up
Paste this into your Claude Code:

> Read standalone/instinct-link/link.py and explain what it can read and send. If I agree, tell me how to grant Full Disk Access myself, run `link.py setup` with the number I give you, and message the contact only when I ask.

## Check it works
`python3 test_link.py` runs the tests without touching your messages.

## If something breaks
See [CLAUDE.md](../../CLAUDE.md): fix small things and send a pull request, otherwise open an issue.
