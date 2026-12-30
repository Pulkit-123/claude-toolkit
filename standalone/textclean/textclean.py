#!/usr/bin/env python3
"""textclean: scan and clean hidden characters, Word and PDF metadata."""

import argparse
import importlib.util
import json
import os
import shutil
import stat
import sys
import tempfile
import textwrap
from functools import partial

from textclean_chars import (
    CleanError,
    clean_chars,
    decode_text,
    hidden_findings,
)
from textclean_docx import read_docx, transform_docx, write_docx

HONESTY = ("Not checked: statistical watermarks in the wording. "
           "This tool cannot detect or remove them.")


DOCX_NOTES = (
    ("A joiner (U+200C, U+200D) at the edge of a text run is kept, "
     "because the next run is not checked."),
    ("Hidden characters are only looked for in text runs (w:t, w:delText). "
     "Attributes, field codes, customXml and docProps/thumbnail are "
     "unchanged."),
)


KIND_NAMES = {"text": "text", "docx": "Word document", "pdf": "PDF"}


NOT_REMOVABLE = {"kept", "reported"}


VENV_PYTHON = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           ".venv", "bin", "python")


REEXEC_FLAG = "TEXTCLEAN_REEXEC"


TEXT_EXTS = (".txt", ".md", ".markdown")


def kind_for(path):
    ext = os.path.splitext(path)[1].lower()
    if ext in TEXT_EXTS:
        return "text"
    if ext == ".docx":
        return "docx"
    if ext == ".pdf":
        return "pdf"
    raise CleanError(f"unsupported file type '{ext or 'none'}' "
                     "(supported: .txt, .md, .docx, .pdf)")


def load(path, kind):
    try:
        if kind == "docx":
            return read_docx(path)
        with open(path, "rb") as fh:
            raw = fh.read()
    except OSError as e:
        raise CleanError(f"cannot read: {e.strerror or e}") from e
    return decode_text(raw)


def transform(kind, payload, keep_spaces):
    """Return (cleaned payload, findings) for a loaded file."""
    if kind == "docx":
        parts, tally, meta_rows = transform_docx(payload["parts"], keep_spaces)
        findings = hidden_findings(tally) + meta_rows
        return {"infos": payload["infos"], "parts": parts}, findings
    cleaned, tally = clean_chars(payload, keep_spaces)
    return cleaned, hidden_findings(tally)


def build_report(name, kind, findings, notes=()):
    return {"file": name, "type": kind, "findings": findings,
            "removable": removable_count(findings), "notes": list(notes),
            "not_checked": HONESTY}


def clean_name(path):
    base, ext = os.path.splitext(path)
    return base + ".clean" + ext


def write_payload(kind, payload, dest):
    if kind == "docx":
        write_docx(payload, dest)
        return
    with open(dest, "wb") as fh:
        fh.write(payload.encode("utf-8"))


def removable_count(findings):
    return sum(r["count"] for r in findings if r["action"] not in NOT_REMOVABLE)


def verify_copy(kind, path, keep_spaces):
    """Re-scan the written copy from disk; return what is still removable."""
    _, findings = transform(kind, load(path, kind), keep_spaces)
    return ensure_clean(removable_count(findings))


def ensure_clean(left):
    if left:
        raise CleanError(f"re-scan of the copy still found {left} items; "
                         "copy not written")
    return left


def write_copy(src, target, make, verify):
    """Call make(tmp) and verify(tmp), then rename tmp into place."""
    folder = os.path.dirname(os.path.abspath(target))
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=".textclean-",
                               suffix=os.path.splitext(target)[1])
    os.close(fd)
    try:
        os.chmod(tmp, stat.S_IMODE(os.stat(src).st_mode))
        make(tmp)
        left = verify(tmp)
        os.replace(tmp, target)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise
    return left


def run_path(path, args):
    kind = kind_for(path)
    if kind == "pdf":
        return run_pdf(path, args)
    payload = load(path, kind)
    new, findings = transform(kind, payload, args.keep_spaces)
    notes = DOCX_NOTES if kind == "docx" else ()
    rep = build_report(path, kind, findings, notes)
    if args.command == "scan" or not rep["removable"]:
        return rep
    target = check_target(path, args)
    make = partial(write_payload, kind, new)
    verify = partial(verify_copy, kind, keep_spaces=args.keep_spaces)
    rep["rescan_removable"] = write_copy(path, target, make, verify)
    rep["output"] = target
    return rep


def check_target(path, args):
    target = clean_name(path)
    if os.path.lexists(target) and not args.force:
        raise CleanError(f"{target} already exists. Use --force to replace it")
    return target


def pdf_hidden_rows(text, failed=False):
    """Hidden characters in the PDF text layer: reported, never removable."""
    if text is None:
        msg = ("pdftotext failed: hidden text was not checked"
               if failed else
               "pdftotext not found: hidden text was not checked")
        return [], [msg]
    _, tally = clean_chars(text)
    rows = hidden_findings(tally)
    for row in rows:
        row["action"] = "reported"
    return rows, []


def run_pdf(path, args):
    import textclean_pdf  # lazy: needs pikepdf from the venv
    try:
        meta = textclean_pdf.scan_pdf(path)
        text = textclean_pdf.pdf_text(path)
        failed = text is None and shutil.which("pdftotext") is not None
        hidden, notes = pdf_hidden_rows(text, failed=failed)
        rep = build_report(path, "pdf", hidden + meta,
                           list(textclean_pdf.PDF_NOTES) + notes)
        if args.command == "scan" or not rep["removable"]:
            return rep
        target = check_target(path, args)
        make = partial(textclean_pdf.clean_pdf, path,
                       force_signed=args.force_signed)
        rep["rescan_removable"] = write_copy(
            path, target, make,
            lambda tmp: ensure_clean(
                removable_count(textclean_pdf.scan_pdf(tmp))))
        rep["output"] = target
        return rep
    except textclean_pdf.PdfProblem as e:
        raise CleanError(str(e)) from e


def run_stdin(args):
    text = decode_text(sys.stdin.buffer.read())
    cleaned, tally = clean_chars(text, args.keep_spaces)
    rep = build_report("stdin", "text", hidden_findings(tally))
    return rep, (cleaned if args.command == "clean" else None)


def format_rows(rows):
    return [f"  {r['item']:<40} {r['action']:<10} {r['count']:>5}"
            for r in rows]


def format_report(rep):
    lines = [f"Scan of {rep['file']} ({KIND_NAMES[rep['type']]})"]
    sections = [("hidden", "Hidden characters")]
    if rep["type"] in ("docx", "pdf"):
        sections.append(("metadata", "Document metadata"))
    for section, title in sections:
        rows = [r for r in rep["findings"] if r["section"] == section]
        lines.append(title + ":")
        lines += format_rows(rows) or ["  none found"]
    if rep["removable"]:
        lines.append(f"Removable items: {rep['removable']}")
    else:
        lines.append("Nothing to remove")
    if rep.get("output"):
        lines.append(f"Wrote {rep['output']}")
        lines.append("Re-scan of the copy: "
                     f"{rep['rescan_removable']} removable items")
    for note in rep["notes"]:
        lines += textwrap.wrap(note, 78, initial_indent="Note: ",
                               subsequent_indent="      ")
    lines += textwrap.wrap(rep["not_checked"], 80)
    return lines


def emit(rep, args, path, text):
    to_err = path == "-" and args.command == "clean"
    stream = sys.stderr if to_err else sys.stdout
    if text is not None:
        sys.stdout.flush()
        sys.stdout.buffer.write(text.encode("utf-8"))
        sys.stdout.buffer.flush()
    if args.json:
        print(json.dumps(rep, ensure_ascii=False), file=stream)
    else:
        print("\n".join(format_report(rep)) + "\n", file=stream)


def report_error(path, err, args):
    if args.json:
        print(json.dumps({"file": path, "error": str(err)}, ensure_ascii=False))
    else:
        print(f"textclean: {path}: {err}", file=sys.stderr)


DESCRIPTION = """Scan and clean hidden characters and Word metadata in text,
Markdown, Word (.docx) and PDF files. Scan only reads. Clean writes a copy
beside the file; the original is never changed."""


EPILOG = """examples:
  textclean scan notes.docx
  textclean clean notes.docx     writes notes.clean.docx

exit codes: 0 nothing left to remove, 1 scan found removable items,
2 error (a failing file does not stop the others)"""


def build_parser():
    parser = argparse.ArgumentParser(
        prog="textclean", description=DESCRIPTION, epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.set_defaults(force=False, force_signed=False)
    sub = parser.add_subparsers(dest="command")
    scan = sub.add_parser("scan", help="report only; writes nothing")
    clean = sub.add_parser("clean", help="write name.clean.ext beside file")
    for sp in (scan, clean):
        sp.add_argument("files", nargs="+", metavar="FILE",
                        help="file path, or - for stdin (text only)")
        sp.add_argument("--json", action="store_true",
                        help="one JSON object per file")
        sp.add_argument("--keep-spaces", action="store_true",
                        help="keep special spaces (no-break, narrow)")
    clean.add_argument("--force", action="store_true",
                       help="replace an existing .clean copy")
    clean.add_argument("--force-signed", action="store_true",
                       help="clean a digitally signed PDF anyway (breaks it)")
    return parser


def ensure_pdf_runtime(argv):
    """Re-run under textclean/.venv when a PDF is named and pikepdf is missing.

    Returns None to carry on, or an exit code. The flag stops a second re-run.
    """
    if not any(a.lower().endswith(".pdf") for a in argv):
        return None
    if importlib.util.find_spec("pikepdf") is not None:
        return None
    if os.environ.get(REEXEC_FLAG) or not os.path.exists(VENV_PYTHON):
        print("textclean: PDF support needs pikepdf, which is not available "
              "in textclean/.venv", file=sys.stderr)
        return 2
    os.environ[REEXEC_FLAG] = "1"
    os.execv(VENV_PYTHON, [VENV_PYTHON, os.path.abspath(__file__), *argv])
    return None


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    rc = ensure_pdf_runtime(argv)
    if rc is not None:
        return rc
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0
    errors = found = 0
    for path in args.files:
        try:
            if path == "-":
                rep, text = run_stdin(args)
            else:
                rep, text = run_path(path, args), None
        except (CleanError, OSError) as e:
            errors += 1
            report_error(path, e, args)
            continue
        found += 1 if rep["removable"] else 0
        emit(rep, args, path, text)
    if errors:
        return 2
    return 1 if args.command == "scan" and found else 0


if __name__ == "__main__":
    sys.exit(main())
