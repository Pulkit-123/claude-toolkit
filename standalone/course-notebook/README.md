# NotebookLM course sync

> **macOS: works** (the author uses it). **Windows: fixed, not tested on Windows**; ask your Claude to check it on your computer before relying on it.

## What it does
Keeps one Google NotebookLM notebook per course folder (a folder holding both `Moodle/` and `Claude/`). It only creates notebooks and adds files, and skips files that look private. Written for ISB course folders.

## Works on
| macOS | Windows |
|---|---|
| works | fixed for Windows, not tested on Windows |

## You need
- Python 3.10 or newer, free, from [python.org](https://www.python.org/downloads/).
- The unofficial, free `notebooklm` command from [notebooklm-py](https://github.com/teng-lin/notebooklm-py) (it uses undocumented Google interfaces and can break; checked against its 0.8.6 command options):
  1. Install `uv` if you do not have it. macOS: `brew install uv`. Windows: `winget install astral-sh.uv`.
  2. `uv tool install "notebooklm-py[browser]"`, then open a new terminal.
  3. Run `notebooklm login` yourself and sign in in the window that opens (never give Claude your password). The first run downloads a browser, about 170 MB.
- Your own Google account with NotebookLM.
- To privacy-check PDFs: `pdftotext`, or `python -m pip install pypdf` (macOS: `python3`; use the same Python that runs this script). Without either, PDFs are skipped.
- For spreadsheets: `python -m pip install openpyxl`. Without it they are skipped.
- Only upload material you are allowed to upload.

## Set up
Paste this into your Claude Code:

> Read standalone/course-notebook/course_nb.py, help me install notebooklm-py, tell me when to run `notebooklm login` myself, then show me the plan for one course folder before uploading anything.

## Check it works
Inside a course folder, `python3 course_nb.py plan` (Windows: `python`) lists what would upload and what is skipped, without uploading.
Self-test on a made-up folder, which never contacts NotebookLM: `python3 test_course_nb.py` ends with `OK`.

## If something breaks
See [CLAUDE.md](../../CLAUDE.md): fix small things and send a pull request, otherwise open an issue.
