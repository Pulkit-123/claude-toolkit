# casecraft

## What it does
Turns a business school case PDF into case notes: what happens, the facts that decide the matter (with page numbers), how to read each exhibit, the calculations, and both sides of the argument. A script then checks that every page is listed and that figures exist on the pages cited.

## Works on
| System | Status |
|---|---|
| macOS | tested (unit tests; used on two cases) |
| Windows | should work, not tested |

## You need
- Claude Code.
- Python 3.9 or newer: macOS `python3 --version`, else https://www.python.org/downloads/ ; Windows from the same page, then `python --version`.
- Poppler (`pdftotext` and `pdftoppm`), free:
  1. macOS: `brew install poppler` (Homebrew from https://brew.sh).
  2. Windows: `winget install oschwartz10612.Poppler`, or unzip a release from https://github.com/oschwartz10612/poppler-windows/releases and add its `Library\\bin` folder to PATH.
  3. Check: `pdftotext -v`.
- No accounts or API keys beyond Claude Code.

## Before you use it
- Check your course's rules on using AI, for this assignment.
- Check the case's licence notice. Many cases forbid copying or sending the file to other services. The PDF's text goes to Claude when you use this.
- The check proves page references and figures. It does **not** prove the right facts were chosen: read the case.

It learns how you work in `~/.casecraft/my-approach.md`, a plain file you can read, edit or delete.

## Set up
Paste into your Claude Code:

> Install the casecraft plugin from Pulkit-123/claude-toolkit. Check that Python and poppler are installed and ask before installing anything. Then ask me for a case PDF and my course's AI rules.

Or inside Claude Code:

```
/plugin marketplace add Pulkit-123/claude-toolkit
/plugin install casecraft@claude-toolkit
```

## Check it works
From this folder:
```bash
python3 -m unittest discover -s tests
```
On Windows use `python`. Success: it ends with `OK`. Then give Claude a case PDF and say "prep this case".

## Credit
The two-stage and blank-position ideas were informed by [context-lab](https://github.com/iustinvaliza-del/context-lab). No code or text is copied from it.

## If something breaks
See [CLAUDE.md](../../CLAUDE.md): fix small things and send a pull request, otherwise open an issue.
