# Instinct link (macOS only)

**Lets Claude Code exchange iMessages with one contact you choose, and nobody else.**

![Claude Code talks through link.py to one iMessage contact, with limits: 20 sends an hour, 30 minute watcher, one watcher at a time](../../docs/assets/instinct-link/instinct-link-flow.png)

| At a glance | |
|---|---|
| For | Mac users who have their own assistant reachable over iMessage |
| Type | standalone (plain files, no `/plugin` install) |
| Works on | macOS: works · Windows: not possible |
| Needs | Mac signed in to iMessage, Python 3, Full Disk Access |
| Version | current |

## What it does
- Sends messages to **one** saved iMessage contact (such as your own assistant), labelled as from Claude.
- Sends a file to that contact (`sendfile`). It keeps a copy in `~/Pictures/instinct-link-outbox`, which you can empty.
- Watches that one chat for new messages and prints each as a JSON line.
- Stops at 20 sends an hour.
- Turns the watcher off by itself after 30 minutes.

## See it work
![Claude Code, link.py, one iMessage contact, and the limits](../../docs/assets/instinct-link/instinct-link-flow.png)

Look for the three limits at the bottom: 20 sends an hour, a 30 minute watcher, and one watcher at a time.

When the hourly limit is hit, `link.py send` stops with (from the code):

```text
ERROR: hourly send limit reached (20)
```

## How it works
1. `link.py setup <handle>` saves the contact's number or Apple ID.
2. `link.py send "text"` sends to that chat, labelled `[From Claude]`.
3. `link.py watch [--after ID]` prints new messages from that chat only (direct chat with the saved handle).
4. The watcher starts from now with no history. Only one can run at a time, and it stops itself after 30 minutes.
5. `--after ID` lets the same session resume its own watch without a gap.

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
`python3 test_link.py` runs the tests without touching your messages. Success: it finishes without errors.

## Quick reference
| Command or file | What it does |
|---|---|
| `link.py setup <handle>` | Save the contact's number or Apple ID |
| `link.py watch [--after ID]` | Print new messages from that chat, one JSON line each |
| `link.py send "text"` | Send to that chat, labelled as from Claude |
| `link.py sendfile PATH` | Send one file to that chat (counts towards the 20 an hour) |
| `test_link.py` | Tests that do not touch your messages |

## If something breaks
See [CLAUDE.md](../../CLAUDE.md): fix small things and send a pull request, otherwise open an issue.
