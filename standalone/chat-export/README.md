# Chat to PDF

> **macOS: works.** **Windows:** exporting Claude Code chats was tested by the author; the newest features have not been tried there.

## What it does
Turns your chats into PDFs styled like the Claude app, with editing first (find and replace, add or remove lines, shorten file paths). Takes Claude Code sessions, and Claude Chat conversations from Claude's data export. Runs on your computer; nothing is uploaded. How to use it: [README.txt](README.txt).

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

## If something breaks
See [CLAUDE.md](../../CLAUDE.md): fix small things and send a pull request, otherwise open an issue.
