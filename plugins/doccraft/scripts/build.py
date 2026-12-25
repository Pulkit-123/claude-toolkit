"""One command: content IR (.md) -> .docx, validate, render, check.

    python scripts/build.py report.md                      writes report.docx beside it
    python scripts/build.py report.md -o out/report.docx --max-pages 3 --cover-pages 1
    python scripts/build.py --check existing.docx          validate and render only

Exit code: 0 fine, 1 could not build or invalid, 2 over the page limit.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dsl.content_ir import build_document_from_ir
from dsl.document import DEFAULT_BODY_FONT
from qa.render import PNG_HINT, font_note, inspect_pdf, pdf_to_pngs, render_qa_pdf
from qa.validate import validate_docx

BODY_FONT = DEFAULT_BODY_FONT  # the default theme's font, unless the document sets body_font


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("input", help="content IR (.md), or a .docx with --check")
    parser.add_argument("-o", "--output", help="the .docx to write")
    parser.add_argument("--check", action="store_true", help="input is an existing .docx: do not build")
    parser.add_argument("--preview-dir", help="where the PDF and page images go (default: <output>_preview)")
    parser.add_argument("--no-render", action="store_true")
    parser.add_argument("--no-word", action="store_true", help="macOS: do not drive Microsoft Word")
    parser.add_argument("--max-pages", type=int, help="fail (exit 2) when the PDF is longer than this")
    parser.add_argument("--cover-pages", type=int, default=0, help="leading pages not counted by --max-pages")
    parser.add_argument("--font", help="font the PDF is expected to use (default: the document's body_font)")
    args = parser.parse_args(argv)

    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")  # Windows consoles are not always UTF-8

    source = Path(args.input).resolve()
    expected_font = BODY_FONT  # --check has no builder: it checks Times New Roman unless --font is given
    try:
        if args.check:
            docx_path = source
        else:
            builder = build_document_from_ir(source.read_text(encoding="utf-8-sig"), base_dir=source.parent)
            expected_font = builder.body_font
            docx_path = builder.save(Path(args.output).resolve() if args.output else source.with_suffix(".docx"))
            print(f"built: {docx_path}")
    except (ValueError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    validation = validate_docx(str(docx_path))
    for message in validation.warnings:
        print(f"WARNING: {message}")
    for message in validation.errors:
        print(f"ERROR: {message}")
    print("validation:", "OK" if validation.ok else "FAILED")
    if not validation.ok:
        return 1
    if args.no_render:
        if args.max_pages is not None:
            print("ERROR: --no-render cannot be used with --max-pages (page count not checked)", file=sys.stderr)
            return 1
        return 0

    preview = Path(args.preview_dir) if args.preview_dir else docx_path.parent / f"{docx_path.stem}_preview"
    result = render_qa_pdf(docx_path, preview, use_word=not args.no_word)
    if result.warning:
        print(f"render note: {result.warning}")
    if result.pdf_path is None:
        print("no PDF produced; page count and layout NOT checked")
        return 1 if args.max_pages else 0
    print(f"pdf ({result.method}): {result.pdf_path}")

    try:
        images = pdf_to_pngs(result.pdf_path, preview / "pages", dpi=90)
        print(f"page images: {len(images)} in {preview / 'pages'} -- look at every one")
    except RuntimeError as exc:
        print(exc)

    info = inspect_pdf(result.pdf_path)
    if info is None:
        print("page count and fonts NOT checked. " + PNG_HINT)
        return 1 if args.max_pages else 0
    print(f"pages: {info['pages']}")
    note = font_note(info["fonts"], args.font or expected_font)
    if note:
        print(note)
    if args.max_pages is not None:
        counted = info["pages"] - args.cover_pages
        if counted > args.max_pages:
            print(f"OVER LIMIT: {counted} counted pages, limit {args.max_pages}")
            return 2
        print(f"page limit: {counted} of {args.max_pages}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
