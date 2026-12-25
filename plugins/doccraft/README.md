# doccraft

**Turns text you have already written into a finished Word document, then checks the result for you.**

![The cover page and the contents-page placeholder of the doccraft example report, side by side.](../../docs/assets/doccraft/doccraft-cover-and-contents.png)

| At a glance | |
|---|---|
| For | Anyone who wants Claude to produce a real `.docx` report, memo or whitepaper |
| Type | Plugin (install with /plugin) |
| Works on | macOS: tested · Windows: fixed for Windows, not tested on Windows |
| Needs | Python 3.10+ and a few Python packages; LibreOffice optional for previews |
| Version | 0.3.0 |

## What it does

- Builds styles, a table of contents, page numbers, numbered captions and cross-references.
- Adds lists, tables, callout boxes, landscape pages and appendices.
- Writes footnotes and native Word equations (`$...$`, `$$...$$`).
- Validates the file, renders page previews, and checks the page count and font.
- Lets you set the caption size in the front matter: `caption_size`, 6 to 24 pt, default 11 (same as body text).
- Does not write the content for you and does not edit existing Word files.

## See it work

You write Markdown with a short front matter. doccraft turns it into a Word file.

![The first 18 lines of the Markdown source on the left, an arrow, and the resulting cover page on the right.](../../docs/assets/doccraft/doccraft-input-vs-output.png)

Look for: the title and details in the source appear on the cover page.

![Two body pages of the example report showing a captioned table, a bar chart figure, a callout box and numbered steps.](../../docs/assets/doccraft/doccraft-body-pages.png)

Look for: numbered captions, the figure, the callout box and the numbered steps.

![Terminal output of the demo build showing validation OK, 7 pages and the page-preview notes.](../../docs/assets/doccraft/doccraft-checks.png)

Look for: `validation: OK`, a page count, and the notes at the end. The contents page in these previews is a placeholder, because LibreOffice does not build a table of contents. Opening the `.docx` in Word fills it in.

## How it works

1. You and Claude agree the content, page limit and page size.
2. Claude writes the content as a Markdown file (format in `skills/doccraft/references/content-ir.md`).
3. `scripts/build.py` writes the `.docx` and validates it.
4. It renders a PDF and page images into a `_preview` folder (needs LibreOffice).
5. It counts pages and checks the font. Exit code 1 means failure, 2 means over the page limit.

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

## Quick reference

| Item | What it is |
|---|---|
| `scripts/build.py report.md` | Build, validate and preview a document |
| `--max-pages N` | Fail with exit code 2 if over N pages |
| `--cover-pages N` | Cover pages that do not count toward the limit |
| `--no-word` | macOS: do not drive Microsoft Word |
| `caption_size: <pt>` | Front matter, 6 to 24, default 11 |
| `page_size: a4` | Front matter; US Letter is the default |
| `skills/doccraft/references/content-ir.md` | The Markdown content format |
| `demo/build_demo.py` | Builds the example report |

## If something breaks

See [../../CLAUDE.md](../../CLAUDE.md): fix small things and send a pull request, or open an issue.

---

Third-party material: the default theme derives from python-docx's template (MIT), see
`themes/default/LICENSE-python-docx.txt`.
