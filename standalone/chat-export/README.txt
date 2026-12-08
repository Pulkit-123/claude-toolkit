CLAUDE CHAT EXPORT
Turn your Claude Code chats into PDFs that look like the Claude app,
with the option to edit them first. Works on Windows and Mac.


WHAT YOU NEED
- Claude Code (desktop app or terminal) used on this computer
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


HOW TO USE
1. Pick a chat. You can search by title or folder name.
2. Switch on what you want included: timestamps, thinking, tool calls,
   system / other. All are off by default.
3. Edit if needed: click into a message to change or delete text, hover a
   paragraph, table or code block and click the red x to remove it, or use
   "Delete message". "Undo delete" brings deleted blocks back.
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
- Only Claude Code chats are listed, not chats from the claude.ai website.


IF SOMETHING GOES WRONG
- "No sessions found": use Claude Code on this computer at least once. If
  you run Claude Code inside WSL, or moved its settings folder, set the
  CLAUDE_CONFIG_DIR environment variable to your ".claude" folder.
- Fonts look different: the Claude desktop app's fonts are used when the app
  can be found; otherwise Georgia and a system font are used.
- PDF export fails: use "Print..." and choose "Save as PDF".
