# NotebookLM course sync

> **macOS: works** (the author uses it). **Windows: does not run yet**; fix pending.

## What it does
Keeps one Google NotebookLM notebook per course folder (a folder holding both `Moodle/` and `Claude/`). It only creates notebooks and adds files, and skips files that look private. Written for ISB course folders.

## Works on
| macOS | Windows |
|---|---|
| works | **does not run yet**: it uses a Unix-only file lock. Fix pending |

## You need
- Python 3.
- The unofficial `notebooklm` command from [notebooklm-py](https://github.com/teng-lin/notebooklm-py): follow its install steps.
- Your own Google account with NotebookLM. Run `notebooklm login` yourself and sign in in the window that opens (never give Claude your password).
- Optional: `pdftotext` for better privacy checks on PDFs.
- Only upload material you are allowed to upload.

## Set up
Paste this into your Claude Code:

> Read standalone/course-notebook/course_nb.py, help me install notebooklm-py, tell me when to run `notebooklm login` myself, then show me the plan for one course folder before uploading anything.

## Check it works
Inside a course folder, `python3 course_nb.py plan` lists what would upload and what is skipped, without uploading.

## If something breaks
See [CLAUDE.md](../../CLAUDE.md): fix small things and send a pull request, otherwise open an issue.
