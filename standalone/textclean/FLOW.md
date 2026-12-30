# textclean: flow and spec

## Frame
- Person: the owner, about to share a text, Markdown or Word file.
- Starts: a file on this Mac. Ends: a clean copy plus a report of what was removed.
- Cost: one command, seconds. No network, no installs (Python standard library only).
- Constraint: never damage or overwrite the original; never claim more than was checked.

## References
mat2 and ExifTool (scan, then strip). Not searched live for this build.

## Chunks
1. Choose file. 2. Scan (read only). 3. Decide from report. 4. Clean to a copy. 5. Verify copy by re-scan.

## Commands
| Command | Does |
|---|---|
| `textclean` / `-h` | what it does, 2 examples |
| `textclean scan FILE...` | report only, writes nothing |
| `textclean clean FILE...` | writes `name.clean.ext` beside it, re-scans, reports |
| `--force` | replace an existing `.clean` copy (never the original) |
| `--json` | machine-readable report |
| `clean -` / `scan -` | stdin text; cleaned text to stdout, report to stderr |

Exit: 0 nothing left to remove, 1 `scan` found removable items, 2 error.

## Hidden characters (txt, md, and text inside docx)
- Remove: U+200B, U+2060, U+FEFF, U+00AD, U+180E, U+2061-2064, bidi controls (U+200E, 200F, 202A-202E, 2066-2069), Unicode tags U+E0000-E007F.
- Turn into a normal space: U+00A0, U+202F, U+2000-200A, U+205F.
- U+200C / U+200D: keep between two non-ASCII characters (Hindi and other Indic scripts, emoji); remove otherwise.
- Tag characters that form an emoji flag (after U+1F3F4) are kept.
- `--keep-spaces` leaves the special spaces (French punctuation, units).
- Report each kind with its code, name and count.

## Word metadata (.docx)
- `docProps/core.xml`: clear creator, lastModifiedBy, title, subject, keywords, description, category, revision, created, modified, lastPrinted.
- `docProps/app.xml`: clear Company, Manager, Application, AppVersion, Template, TotalTime.
- `docProps/custom.xml`: remove all properties.
- Remove `w:rsid*` attributes in every `word/*.xml` and the `w:rsids` block in settings.
- Comment and tracked-change authors and dates: replace author with "Author", remove dates. Keep the comment and change text, and say in the report that they are still in the file.
- Everything else in the package stays byte for byte. Output must still be a valid package: keep namespace declarations and `mc:Ignorable` prefixes intact (do not re-serialise XML with ElementTree).

## States
- Unsupported type (PDF etc.): "PDF is not supported yet", exit 2.
- Missing, unreadable, not UTF-8, corrupt or encrypted docx: say which, exit 2, write nothing.
- Empty file / nothing found: "Nothing to remove", exit 0.
- Target exists: refuse, name `--force`. Input already named `.clean.`: allowed, output gets `.clean` again.
- Interrupted: write to a temp file, then rename, so no half-written copy.
- Several files: one failure does not stop the others; exit 2 at end.

## Names
| Thing | Word | Not |
|---|---|---|
| read-only check | scan | check, inspect |
| removal | clean | strip, sanitise |
| output | clean copy | output file |
| invisible or odd characters | hidden characters | watermarks |

## Honesty line (every report ends with it)
"Not checked: statistical watermarks in the wording. This tool cannot detect or remove them."

## PDF (added later)
- Needs pikepdf, installed in textclean/.venv only. Plain `python3 textclean.py file.pdf` re-runs itself under that venv once. A missing venv gives a clear error, exit 2.
- scan (read only): docinfo fields (names only), XMP metadata packets (catalog and any other object), PieceInfo entries, page thumbnails, annotation authors and dates, embedded files (report only), digital signatures (report only), hidden characters in the pdftotext text layer (report only).
- Hidden characters in a PDF cannot be removed; they are reported with action `reported` and never count as removable, so a cleaned copy is not made to look unclean.
- clean: writes name.clean.pdf as a full rewrite (never incremental; unreferenced objects dropped). Removes docinfo, all XMP, PieceInfo, page thumbnails; sets annotation authors to "Author" (widgets and links keep their field names), removes annotation dates, sets a new trailer /ID.
- Encrypted or corrupt: error, exit 2, nothing written. Digitally signed: refused, explained; `--force-signed` cleans anyway and breaks the signature.
- Same rules as Word: no overwrite without --force, temp file then rename, re-scan of the copy.
- Not changed: page content, visible text, fonts, images. White or hidden text is not detected as such.

## Assumptions
Command-line first (no window). Word (.docx) and PDF only; no pptx or xlsx.
