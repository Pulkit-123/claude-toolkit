# textclean

Scan and clean hidden characters and Word metadata before sharing a
text, Markdown, Word (.docx) or PDF file. No network. Text and Word need
only the standard library; PDF needs pikepdf, installed in `.venv`.

Agent-agnostic CLI: works from any shell or coding agent (Claude Code,
Antigravity, Codex, Cursor, etc.) via `--json` and exit codes 0/1/2.

## Usage

    python3 textclean.py scan notes.docx          # report only
    python3 textclean.py clean notes.docx         # writes notes.clean.docx
    python3 textclean.py clean --force notes.docx # replace an old copy
    python3 textclean.py scan form.pdf            # PDF: same commands
    cat draft.md | python3 textclean.py clean -
      # text to stdout, report to stderr

Options: `--json` (one JSON object per file), `--keep-spaces` (leave
no-break and narrow spaces alone), `--force-signed` (clean a signed PDF
anyway; this breaks its signature).

Exit codes: 0 nothing left to remove, 1 `scan` found removable items,
2 error. One failing file does not stop the others.

The original file is never changed. A copy is written to a temp file,
re-scanned, then renamed into place.

## What it removes

- Hidden characters: zero-width space, word joiner, BOM, soft hyphen,
  bidi controls, Unicode tag characters (except inside emoji flags).
- Special spaces become a normal space (unless `--keep-spaces`).
- Joiners (U+200C, U+200D) are kept between two non-ASCII characters
  (Hindi, emoji ZWJ sequences), removed otherwise.
- Word: core, app and custom document properties, rsid attributes and
  the rsids block, comment and tracked-change authors (set to "Author")
  and dates.

## PDF

- Removes: document info fields, all XMP metadata, PieceInfo, page
  thumbnails, annotation dates, annotation authors (set to "Author";
  form field names kept). New trailer /ID. Full rewrite, so old values
  from incremental updates are gone.
- Reports only (never removed, never counted as removable): hidden
  characters in the text layer (pdftotext), embedded files, signatures.
- Refuses encrypted, corrupt and signed files (signed needs --force-signed).
- Tests: `.venv/bin/python test_textclean_pdf.py` (plain python3 skips them).

## Limits

- Word (.docx) and PDF only.
- PDF: page content, visible text, fonts and images are not changed. White
  or hidden text is not detected. A PDF's hidden characters cannot be
  removed by this tool.
- Text runs only (w:t, w:delText). Hidden characters in attributes,
  field codes, customXml or docProps/thumbnail are not changed. A
  thumbnail image is not checked.
- A joiner at the edge of a text run is kept, because the next run is
  not checked. A joiner split across two runs is not handled.
- Comment and change text is kept and still in the file.
- Statistical watermarks in the wording are not detected or removed.
