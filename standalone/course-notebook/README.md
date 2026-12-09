# NotebookLM course sync

**Keeps one Google NotebookLM notebook per course folder, and skips files that look private.**

![A course folder is planned offline, passes a privacy filter that skips sensitive files, then syncs to a NotebookLM notebook.](../../docs/assets/course-notebook/course-notebook-flow.png)

| At a glance | |
|---|---|
| For | Students who keep course files in a folder and want them in NotebookLM |
| Type | Standalone (plain files, no /plugin install) |
| Works on | macOS: works (the author uses it) · Windows: fixed, not tested on Windows |
| Needs | Python 3.10+, the unofficial `notebooklm` command, a Google account |
| Version | current |

Written for course folders (one notebook per folder). On Windows, ask your Claude to check it on your computer before relying on it.

## What it does

- Finds a course folder: any folder holding both `Moodle/` and `Claude/`.
- Shows a plan of what would upload and what is skipped, without uploading (`plan`).
- Creates the notebook if needed and adds new files (`sync`).
- Skips files that look private.
- Only creates notebooks and adds files. It never deletes or shares anything.

## See it work

The flow picture above shows the order: plan offline, privacy filter, then sync. Run `plan` first and look at the two lists: what would upload, and what is skipped.

## How it works

1. Run it inside a course folder, or give the folder as an argument.
2. `plan` lists files to upload and files skipped, without contacting NotebookLM.
3. The privacy filter skips sensitive files.
4. `sync` creates the notebook if needed and adds new files. A changed file is added again as a newer dated copy.
5. A record is kept in `.notebooklm-sync.json` in the course folder.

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

## Quick reference

| Command | What it does |
|---|---|
| `course_nb.py plan [FOLDER]` | Show what would upload and what is skipped (offline) |
| `course_nb.py sync [FOLDER] --asked` | Create the notebook if needed and upload new files |
| `course_nb.py info [FOLDER]` | Notebook name, id and what has been uploaded |
| `.notebooklm-sync.json` | Record in the course folder; lists `extra`, `skip` and `allow` can be edited by hand |

`sync` needs `--asked`: pass it only when you have asked for NotebookLM in the current session. The `allow` list (upload despite a privacy skip) needs your say-so.

## If something breaks

See [../../CLAUDE.md](../../CLAUDE.md): fix small things and send a pull request, otherwise open an issue.
