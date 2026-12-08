CLAUDE CHAT EXPORT
Turn your Claude Code chats, and your Claude Chat conversations, into
PDFs that look like the Claude app, with the option to edit them first.
For Windows and Mac.


WHAT YOU NEED
- Claude Code (desktop app or terminal) used on this computer, or a
  data export of your Claude chats (see below)
- Python 3.11 or newer (free; the Windows launcher offers to install it)
- Google Chrome, Microsoft Edge or Brave (Windows already has Edge)


START ON WINDOWS
1. Right-click the zip > Properties > tick "Unblock" if you see it > OK.
2. Right-click the zip > Extract All.
3. Open the folder and double-click "Start - Windows".
   If Windows shows "Windows protected your PC", click "More info" and
   then "Run anyway". Only do this if you trust whoever sent you the file.
4. A black window opens, then the tool opens in your browser.

START ON MAC
1. Double-click the zip to extract it.
2. Double-click "Start - Mac.command".
3. The first time, macOS may block it. Open System Settings >
   Privacy & Security, scroll down and click "Open Anyway", then try again.
   Only do this if you trust whoever sent you the file.


CHATS FROM THE CLAUDE APP (the "Chat" tab or claude.ai)
These are kept online, not on your computer, so they are not listed at
first. To add them:
1. In Claude (web or desktop): Settings > Privacy > Export data.
2. Download the zip from the email. The link expires after 24 hours.
3. In this tool press "Open Claude Chat export..." and choose the zip
   (no need to unzip it).
The export has your messages and Claude's replies. It does not include
the files you uploaded, and artifacts appear only as links.
If you edited or retried a message, only the newest version is shown.
Opened chats are forgotten when you close the tool.


HOW TO USE
1. Pick a chat. You can search by title or folder name.
2. Switch on what you want included: timestamps, thinking, tool calls,
   system / other. All are off by default.
3. Edit if needed:
   - Click into a message and type. Enter adds a line, Backspace
     removes one.
   - Hover a line, bullet, table row or block: + adds a line below,
     x removes it. "Delete message" removes a whole turn.
   - Find / Replace / Replace all change a word across the chat.
   - "Shorten file paths" turns long paths into just the file or
     folder name.
   - "Undo" (Ctrl+Z, or Cmd+Z on Mac) reverses changes. No redo.
4. Click "Export PDF". The file is saved in the "PDFs" folder next to this
   README. "Print..." is the backup option (choose "Save as PDF").

When finished, close the black window (or press Ctrl+C in it).


GOOD TO KNOW
- Start it yourself with the files above. If you ask Claude to run it, that
  request gets recorded in your chat.
- Everything runs on your own computer. Nothing is uploaded.
- Your original chats are only read, never changed.
- Edits are kept only while the editor is open.
- Check the PDF before sharing it: chats can contain file paths, names and
  other private details, especially with tool calls switched on.
- Formatting is kept; any other web code inside a chat is shown as text,
  never run.


IF SOMETHING GOES WRONG
- "No Claude Code sessions": use Claude Code on this computer at least once,
  or open a Claude Chat export. If
  you run Claude Code inside WSL, or moved its settings folder, set the
  CLAUDE_CONFIG_DIR environment variable to your ".claude" folder.
- Fonts look different: the Claude desktop app's fonts are used when the app
  can be found; otherwise Georgia and a system font are used.
- PDF export fails: use "Print..." and choose "Save as PDF".
