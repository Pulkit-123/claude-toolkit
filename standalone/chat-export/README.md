# Chat to PDF

**Turns your Claude chats into PDFs that look like the Claude app, with editing first.**

![A page of a PDF made by the tool from a made-up chat with a list, table and code block.](../../docs/assets/chat-export/chat-export-sample-page.png)

| At a glance | |
|---|---|
| For | Anyone who wants to share or keep a Claude chat as a tidy PDF |
| Type | Standalone (plain files, no /plugin install) |
| Works on | macOS: works · Windows: Claude Code chats tested by the author; newest features not tried there |
| Needs | Python 3.11+, Chrome, Edge or Brave |
| Version | current |

## What it does

- Exports Claude Code sessions, and Claude Chat conversations from Claude's data export.
- Lets you edit first: find and replace, add or remove lines, shorten file paths.
- Runs on your computer; nothing is uploaded.
- Never changes your original chats.
- Full how-to: [README.txt](README.txt).

## See it work

The page above comes from a made-up chat. Look for: the list, table and code block keep their formatting.

## How it works

![Claude Code chats or a Claude Chat export are picked, edited, and exported to PDF locally.](../../docs/assets/chat-export/chat-export-flow.png)

1. Start the tool with `Start - Mac.command` or `Start - Windows.bat`.
2. Pick a chat from the list (search by title or folder name).
3. Switch on what to include: timestamps, thinking, tool calls, system or other. All are off by default.
4. Edit if needed. Edits are kept only while the editor is open.
5. Click "Export PDF". Check the PDF before sharing: chats can contain file paths and names.

## Works on

| | macOS | Windows |
|---|---|---|
| Claude Code chats to PDF | tested | tested by the author (earlier build) |
| New editing features | tested, on made-up chats | should work, not tested |
| Claude Chat export file | tested on a made-up file only | should work, not tested |

## You need

- Claude Code chats: Claude Code used on this computer.
- Claude Chat conversations (the Chat tab or claude.ai) are not stored on your computer. Get them once per export:
  1. In Claude on the web or desktop: Settings > Privacy > **Export data** (not available in the phone apps).
  2. Download the zip from the email link soon; it expires after 24 hours.
  3. In the tool, press **Open Claude Chat export…** and choose the zip. If it came in several parts, choose them all.
  Team and Enterprise accounts need an owner to allow member exports. [Anthropic's steps](https://support.claude.com/en/articles/9450526-export-your-claude-data).
- Python 3.11 or newer.
- Google Chrome, Microsoft Edge or Brave.
- No accounts or API keys.

## Set up

Paste this into your Claude Code:

> Read the code in standalone/chat-export and check it will run on my computer. Do not run it for me; tell me how to start it myself.

## Check it works

Double-click `Start - Mac.command` or `Start - Windows.bat`; a page opens listing your chats.

Self-test on made-up chats (Python 3.11+): `python3 app/test_export_chat.py` ends with `OK`.

## Quick reference

| Item | What it is |
|---|---|
| `Start - Mac.command` | Start on macOS |
| `Start - Windows.bat` | Start on Windows |
| `app/test_export_chat.py` | Self-test on made-up chats |
| "Shorten file paths" | Turns long paths into the file or folder name |
| "Print..." | Backup if PDF export fails: choose "Save as PDF" |
| `CLAUDE_CONFIG_DIR` | Set to your `.claude` folder if no sessions are found (for example under WSL) |
| [README.txt](README.txt) | Step-by-step usage guide |

## If something breaks

See [../../CLAUDE.md](../../CLAUDE.md): fix small things and send a pull request, otherwise open an issue.
