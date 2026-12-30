"""PDF scan and clean for textclean. Needs pikepdf (textclean/.venv).

textclean.py re-runs itself under that venv when a PDF is named. Imports
nothing from textclean.py, so there is no cycle.
"""

import os
import shutil
import subprocess
from collections import Counter

import pikepdf

NAME = pikepdf.Name
AUTHOR = "Author"
PDF_ACTIONS = {
    "docinfo": "cleared",
    "XMP metadata packets": "cleared",
    "PieceInfo entries": "removed",
    "page thumbnails": "removed",
    "annotation authors": "anonymised",
    "annotation dates": "removed",
    "embedded files": "reported",
    "digital signature": "reported",
}
PDF_NOTES = (
    ("Hidden characters in the text layer cannot be removed from a PDF. "
     "They are reported only and are not counted as removable."),
    ("Page content, fonts, images and visible text are not changed. "
     "White or hidden text is not detected as such."),
)


class PdfProblem(Exception):
    """A PDF that cannot be read or cleaned."""


def open_pdf(path):
    try:
        pdf = pikepdf.open(path)
    except pikepdf.PasswordError as e:
        raise PdfProblem("encrypted PDF (needs a password): "
                         "cannot read it") from e
    except pikepdf.PdfError as e:
        raise PdfProblem("corrupt PDF") from e
    if pdf.is_encrypted:
        pdf.close()
        raise PdfProblem("encrypted PDF: cannot read it")
    return pdf


def _dicts(pdf):
    """Every dictionary in the file: plain dicts and stream dictionaries."""
    for obj in pdf.objects:
        if isinstance(obj, pikepdf.Stream):
            yield obj.stream_dict
        elif isinstance(obj, pikepdf.Dictionary):
            yield obj


def _is_annot(d):
    return "/Subtype" in d and "/Rect" in d


def _keeps_name(d):
    """Widgets and links keep their /T: it is a form field name."""
    return d.get("/Subtype") in (NAME.Widget, NAME.Link)


def _is_signed(pdf):
    return any(d.get("/Type") == NAME.Sig for d in _dicts(pdf))


def _count_pdf(pdf):
    counts = Counter()
    if "/Info" in pdf.trailer:
        for key in pdf.trailer["/Info"]:
            counts[f"docinfo field {key}"] += 1
    for d in _dicts(pdf):
        counts["XMP metadata packets"] += d.get("/Type") == NAME.Metadata
        counts["PieceInfo entries"] += "/PieceInfo" in d
        counts["page thumbnails"] += "/Thumb" in d
        counts["embedded files"] += d.get("/Type") == NAME.EmbeddedFile
        counts["digital signature"] += d.get("/Type") == NAME.Sig
        if _is_annot(d):
            counts["annotation authors"] += (
                "/T" in d and not _keeps_name(d)
                and str(d["/T"]) != AUTHOR)
            counts["annotation dates"] += (
                int("/M" in d) + int("/CreationDate" in d))
    return counts


def scan_pdf(path):
    """Return metadata findings (report rows) for a PDF. Reads only."""
    with open_pdf(path) as pdf:
        counts = _count_pdf(pdf)
    rows = []
    for label, n in sorted(counts.items()):
        if not n:
            continue
        action = PDF_ACTIONS.get(label, PDF_ACTIONS["docinfo"])
        if label.startswith("docinfo field"):
            action = PDF_ACTIONS["docinfo"]
        rows.append({"section": "metadata", "item": label, "action": action,
                     "count": n})
    return rows


def pdf_text(path):
    """Text layer via pdftotext, or None if it is not available."""
    exe = shutil.which("pdftotext")
    if exe is None:
        return None
    try:
        r = subprocess.run([exe, "-enc", "UTF-8", path, "-"],
                           capture_output=True, check=False, timeout=300)
    except (subprocess.TimeoutExpired, OSError):
        return None
    if r.returncode != 0:
        return None
    return r.stdout.decode("utf-8", "replace")


def _strip_info(pdf):
    if "/Info" in pdf.trailer:
        del pdf.trailer["/Info"]


def _clean_annot(d):
    if not _is_annot(d):
        return
    if "/T" in d and not _keeps_name(d):
        d["/T"] = pikepdf.String(AUTHOR)
    for key in ("/M", "/CreationDate"):
        if key in d:
            del d[key]


def _strip_dicts(pdf):
    for d in _dicts(pdf):
        for key in ("/Metadata", "/PieceInfo", "/Thumb"):
            if key in d:
                del d[key]
        _clean_annot(d)


def clean_pdf(path, dest, force_signed=False):
    """Write a full rewrite of path to dest with metadata removed."""
    with open_pdf(path) as pdf:
        if _is_signed(pdf) and not force_signed:
            raise PdfProblem("digitally signed: cleaning would break the "
                             "signature. Use --force-signed to clean anyway")
        _strip_info(pdf)
        _strip_dicts(pdf)
        new_id = pikepdf.String(os.urandom(16))
        second = pikepdf.String(os.urandom(16))
        pdf.trailer["/ID"] = pikepdf.Array([new_id, second])
        pdf.save(dest, linearize=False)
