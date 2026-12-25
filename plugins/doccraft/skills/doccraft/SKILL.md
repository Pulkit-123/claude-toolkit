---
name: doccraft
description: Use when the user wants an actual Word document (.docx) built from content - a report, memo, decision memo, whitepaper, academic or technical report - with a real table of contents, page numbers, numbered captions, cross-references, a page-limit check and page previews. Not for deciding what the document should argue, and not for editing a Word file that already exists.
---

# doccraft

A Python engine that renders already-written content into a structured, validated `.docx`.

## Where the engine is

The plugin folder is `${CLAUDE_PLUGIN_ROOT}`. If that text was not replaced with a real
path, use the folder two levels above this file (it contains `dsl/`, `scripts/` and
`requirements.txt`). Call it ROOT. Never write documents inside ROOT; write them in the
user's own project.

## Set up once (ask before installing)

Python 3.10 or newer. Use a virtual environment outside ROOT, so plugin updates keep it.

macOS / Linux:

    python3 -m venv "$HOME/.venvs/doccraft"
    "$HOME/.venvs/doccraft/bin/python" -m pip install -r "ROOT/requirements.txt"

Windows (PowerShell):

    py -m venv "$env:USERPROFILE\.venvs\doccraft"
    & "$env:USERPROFILE\.venvs\doccraft\Scripts\python.exe" -m pip install -r "ROOT\requirements.txt"

Below, PY means that environment's python. Page previews also need LibreOffice (optional,
free): `brew install --cask libreoffice` or `winget install TheDocumentFoundation.LibreOffice`.

## Before building

1. Is a rendered file wanted at all? If the user only wants text, give text.
2. Does a Word file already exist (hand-edited, shared, already submitted)? Do not
   regenerate it. Edit a copy, match its formatting, change only what was asked, and list
   the changes in chat, never inside the document.
3. Agree the content, and any numbers, before turning them into a document.
4. Ask for what is unknown: page limit and what counts toward it, required cover sheet or
   template, page size (A4 or Letter).
5. If `~/.claude/doccraft-preferences.md` exists, read it and follow it (template:
   `preferences.template.md` beside this file).

## Build

Read `references/content-ir.md`, write the content in that format as a `.md` file, then:

    PY "ROOT/scripts/build.py" "report.md" --max-pages 3 --cover-pages 1

This writes `report.docx`, validates it, renders a PDF and page images into
`report_preview/`, counts pages and checks the font. Leave out `--max-pages` if there is
no limit. Exit code 1 means it failed, 2 means over the limit. `--no-word` (macOS) stops
it from driving Microsoft Word.

For anything the format cannot express, write Python against the builder:

```python
import sys
sys.path.insert(0, r"ROOT")
from dsl.document import DocumentBuilder
doc = DocumentBuilder(page_size="a4")
doc.add_cover_page("Title", author="...", date="...")
doc.set_running_header_footer(title="")          # page numbers only
doc.add_toc()
doc.add_summary_block("...")
doc.start_body_section()
doc.add_heading("Findings", level=1)
doc.add_table_block([["A", "B"], ["1", "2"]], col_widths_in=[3, 3])
doc.add_figure("chart.png", "What it shows.", width_in=5.5)
doc.add_panel("Watch out", "...")
doc.save("report.docx")
```

Also available: `add_list`, `add_exhibit`, `add_cross_reference`, `add_list_of`,
`add_memo_header`, `add_document_control_block`, `add_approval_block`,
`add_landscape_table`, `add_references`, `start_appendix`, `add_equation`, `add_footnote`, `add_comment`.

## Equations, footnotes, comments

- Equations become native Word math: `$...$` inline and `$$...$$` on their own line. Supported:
  fractions, sub/superscripts, roots, `\sum` / `\prod` / `\int` with limits, Greek letters, common
  operators, `\text{...}`, `\left...\right`. An unsupported command is an error.
- Footnotes: inline `<!-- footnote: ... -->`. Word comments: inline `<!-- comment: ... -->`
  (optional `author="..."`).
- Windows with Microsoft Word: `scripts/refresh_and_export.ps1` updates fields and the table of
  contents and exports the PDF. Not tested on Windows.

## Check before calling it done

- Look at every page image: no split table or callout, no stranded heading, no empty page,
  nothing off the margin. Fix and rebuild, then look again.
- Page limit met. Say whether the preview came from Word or LibreOffice; LibreOffice is
  close to Word, not identical.
- A table of contents stays a placeholder until fields are updated in Word (it asks on
  open; or select all and press F9). Tell the user.
- Nothing about how the document was made (checks, drafts, change notes) is inside it.

## Default look

Times New Roman 11 pt, 1.15 spacing, no colour, bordered tables, captions 11 pt, the same as
body text, US Letter. This is the default, not a fixed rule: the front matter or the user's request can
change it. Front-matter keys: `body_font: <font name>`, `body_size: <pt>` (6 to 24),
`line_spacing: <1.0 to 3.0>`, `caption_size: <pt>` (6 to 24) and `page_size: a4`. Prefer headings, short paragraphs, lists and
tables over blocks of text. To change the theme itself, edit
`scripts/build_default_theme.py`, run it, then run `scripts/normalize_theme.py
build/default.docx <name>` and set `theme: <name>`; pass `--font` to `build.py`.

## Not supported (say so; do not fake it)

Decimal heading numbering, tracked changes, live citations, editing an existing document.
