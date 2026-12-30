#!/usr/bin/env python3
"""readcheck: render course files to page images and visible text, and list text a reader cannot see.

Hidden means: white or same-colour text, text under a solid shape, invisible text mode, text under 4 pt,
text off the page, Word hidden text, hidden slides, off-slide shapes, hidden sheets, rows and columns.
"""
import argparse
import importlib.util
import json
import os
import sys
import tempfile
import time
from collections import Counter

from rc_core import LIMITS, CheckError, require_tools
from rc_pipeline import OFFICE, Result, check_file

EXIT_CLEAN, EXIT_HIDDEN, EXIT_ERROR = 0, 1, 2
TEXTCLEAN_PYTHON = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "textclean", ".venv", "bin", "python"
)
DESCRIPTION = ("readcheck: renders each file to page images, writes the visible text, and lists text "
               "a reader cannot see. Input files are never changed.")
EXAMPLES = ("examples:\n"
            "  readcheck.py lecture.pdf\n"
            "  readcheck.py slides.pptx notes.docx --out ~/Desktop/checked --json\n"
            "exit codes: 0 no hidden text, 1 hidden text found, 2 could not check")


def build_parser():
    parser = argparse.ArgumentParser(description=DESCRIPTION, epilog=EXAMPLES,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("files", nargs="*", help="PDF, DOCX, PPTX or XLSX files (read only)")
    parser.add_argument("--out", help="output folder (default: a new temporary folder)")
    parser.add_argument("--json", action="store_true", help="print a JSON summary (never the hidden text)")
    return parser


def needed_tools(files):
    names = ["pdfinfo", "pdftotext", "pdftoppm"]
    if any(os.path.splitext(name)[1].lower() in OFFICE for name in files):
        names.append("soffice")
    return names


def folder_for(base, src, multiple, used=None):
    """One folder per file when several are given, so outputs never collide."""
    if not multiple:
        return base
    stem, ext = os.path.splitext(os.path.basename(src))
    slug = f"{stem}-{ext.lstrip('.').lower()}"
    name = slug
    if used is not None:
        n = 2
        while name in used:
            name = f"{slug}-{n}"
            n += 1
        used.add(name)
    return os.path.join(base, name)


def check_one(src, out_dir):
    try:
        return file_summary(src, check_file(src, out_dir))
    except CheckError as err:
        return {"file": src, "status": "error", "message": str(err)}


def file_summary(src, result: Result):
    counts = Counter(f.kind for f in result.findings)
    reasons = Counter(f.reason for f in result.findings if f.kind == "hidden")
    return {
        "file": src,
        "status": "hidden text found" if counts["hidden"] else "no hidden text found",
        "pages": result.pages,
        "scanned": result.scanned,
        "ocr_ran": result.ocr_ran,
        "outside_checked": result.outside_checked,
        "hidden": counts["hidden"],
        "uncertain": counts["uncertain"],
        "notes": counts["note"] + counts["info"],
        "reasons": dict(reasons),
        "output": result.out_dir,
    }


def exit_code(summaries):
    if any(s["status"] == "error" for s in summaries):
        return EXIT_ERROR
    if any(s.get("hidden") for s in summaries):
        return EXIT_HIDDEN
    return EXIT_CLEAN


def print_text(summaries, seconds):
    for s in summaries:
        if s["status"] == "error":
            print(f"ERROR {s['file']}: {s['message']}")
            continue
        print(f"{s['file']}: {s['pages']} pages, {s['status']}")
        print(f"  hidden: {s['hidden']}  uncertain: {s['uncertain']}  not visible on the page: {s['notes']}")
        for reason, count in s["reasons"].items():
            print(f"    {count} x {reason}")
        if s["scanned"]:
            print("  no text layer; read the page images")
        if not s["outside_checked"]:
            print("  text off the page not checked (page boxes could not be widened)")
        if not s["ocr_ran"] and s["pages"]:
            print("  OCR cross-check did not run (tesseract missing or failed)")
        print(f"  output: {s['output']}")
    print(f"time: {seconds:.1f} s")
    for line in LIMITS:
        print(line)


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.files:
        parser.print_help()
        return EXIT_CLEAN
    try:
        require_tools(needed_tools(args.files))
    except CheckError as err:
        print(f"ERROR: {err}")
        return EXIT_ERROR
    started = time.monotonic()
    base = args.out or tempfile.mkdtemp(prefix="readcheck-")
    used = set()
    summaries = [
        check_one(src, folder_for(base, src, len(args.files) > 1, used))
        for src in args.files
    ]
    code = exit_code(summaries)
    if args.json:
        print(json.dumps({"exit": code, "files": summaries, "limits": list(LIMITS)}, indent=2))
    else:
        print_text(summaries, time.monotonic() - started)
    return code


def ensure_pikepdf(argv):
    """Re-run once under the textclean venv if this Python has no pikepdf. Without the venv, the off-page check is skipped and reported."""
    if importlib.util.find_spec("pikepdf") is not None or os.environ.get("READCHECK_REEXEC"):
        return
    if not os.path.exists(TEXTCLEAN_PYTHON):
        return
    env = dict(os.environ, READCHECK_REEXEC="1")
    os.execve(TEXTCLEAN_PYTHON, [TEXTCLEAN_PYTHON, os.path.abspath(__file__), *argv], env)


if __name__ == "__main__":
    ensure_pikepdf(sys.argv[1:])
    sys.exit(main())
