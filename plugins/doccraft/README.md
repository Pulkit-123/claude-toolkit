# doccraft

## What it does

Turns written content into a properly built Word document: styles, table of contents, page
numbers, numbered captions and cross-references, lists, tables, callout boxes, landscape
pages and appendices. It then validates the file, renders page previews and checks page
count and font. It does not write the content for you or edit existing Word files.

## Works on

| System | Status |
|---|---|
| macOS | Tested: tests, demo and LibreOffice previews (Python 3.14 and 3.13). The optional Microsoft Word preview is not tested |
| Windows | Fixed for Windows, not tested on Windows |

Linux should work, not tested.

## You need

All free except Microsoft Word, which is optional. No accounts, API keys or sign-ins.

**1. Python 3.10 or newer** (required)
- macOS: 1. Download from https://www.python.org/downloads/ (or `brew install python`). 2. Check `python3 --version`.
- Windows: 1. Install the "Python install manager" from https://www.python.org/downloads/ or the Microsoft Store. 2. Check `py --version`.

**2. Python packages** (required): `python-docx`, `lxml`, `mistune`, `pyyaml`, `pymupdf`
(page previews and checks; AGPL or commercial licence), plus `pytest` and `pillow` for the
tests. Install them into a virtual environment from `requirements.txt`; the commands are
in "Set up once" in [the skill](skills/doccraft/SKILL.md).

**3. LibreOffice** (optional, for page previews, page count and font check)
- macOS: `brew install --cask libreoffice`, or download from https://www.libreoffice.org/download/
- Windows: `winget install TheDocumentFoundation.LibreOffice`, or the same download page.
- Without it you still get the `.docx`; nothing about layout is checked.

**4. poppler** (optional): `brew install poppler` on macOS. Without it, `pymupdf` makes the page images.

**5. Microsoft Word** (optional, paid). Opening the document in Word fills in the table of
contents. On macOS doccraft may also drive Word for the preview: macOS can ask permission
to control Word and to access the file. Use `--no-word` to switch that off.

The default look uses Times New Roman. Where it is missing, LibreOffice uses a substitute and the build says so.

## Set up

Add the marketplace and install the plugin:

```
/plugin marketplace add Pulkit-123/claude-toolkit
/plugin install doccraft@claude-toolkit
```

Then paste this into Claude Code:

> Set up the doccraft plugin for me. Read its README.md and skills/doccraft/SKILL.md.
> Check which of Python 3.10+ and LibreOffice I already have, tell me what is missing and
> what each is for, and ask me before installing anything or changing any setting. Create
> the virtual environment described in the skill and install requirements.txt into it.
> Then run the tests and the demo from a copy of the plugin folder, show me the page
> images, and tell me plainly anything that did not work on my system. If something needs
> a click or a password, tell me what to do and let me do it myself.

Optional: copy `skills/doccraft/preferences.template.md` to `~/.claude/doccraft-preferences.md` and fill it in.

## Check it works

Run from a copy of this folder (the demo writes into `demo/out/`). Use the virtual
environment's Python.

macOS:

```
"$HOME/.venvs/doccraft/bin/python" -m pytest -q
"$HOME/.venvs/doccraft/bin/python" demo/build_demo.py --no-word
```

Windows (PowerShell):

```
& "$env:USERPROFILE\.venvs\doccraft\Scripts\python.exe" -m pytest -q
& "$env:USERPROFILE\.venvs\doccraft\Scripts\python.exe" demo\build_demo.py
```

Success: all tests pass; the demo prints `validation: OK`, a `pdf` line and a page count,
and `demo/out/example_report_preview/pages/` holds readable pages. A note that the table
of contents is still a placeholder is expected. Without LibreOffice the demo stops after
`validation: OK` and prints how to install it.

## If something breaks

See [../../CLAUDE.md](../../CLAUDE.md): fix small things and send a pull request, or open an issue.

---

Third-party material: the default theme derives from python-docx's template (MIT), see
`themes/default/LICENSE-python-docx.txt`.
