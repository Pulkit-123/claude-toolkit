"""Shared helpers for scripts/render.py and scripts/contact_sheet.py (macOS, Windows, Linux).

Locates LibreOffice, converts a deck to PDF, and turns PDF pages into PNGs with either poppler's
`pdftoppm` (preferred) or the PyMuPDF package (fallback). No shell, no bash-isms: every external
program is run with a list of arguments through subprocess.

Set the environment variable SLIDECRAFT_FORCE_PYMUPDF=1 to skip pdftoppm even when it is
installed (used to test the fallback path).
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

INSTALL_SOFFICE = (
    "LibreOffice (soffice) not found. Install it:\n"
    "  macOS:   brew install --cask libreoffice\n"
    "  Windows: winget install TheDocumentFoundation.LibreOffice   (or download from libreoffice.org)"
)
INSTALL_PNG_TOOL = (
    "No PDF-to-PNG tool found (need poppler's pdftoppm or the pymupdf package). Install one:\n"
    "  macOS:   brew install poppler      (or: python3 -m pip install pymupdf)\n"
    "  Windows: py -m pip install pymupdf (or: scoop install poppler)"
)

_SOFFICE_PATHS = (
    "/Applications/LibreOffice.app/Contents/MacOS/soffice",
    "/opt/homebrew/bin/soffice",
    "/usr/local/bin/soffice",
    r"C:\Program Files\LibreOffice\program\soffice.exe",
    r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
)


def find_soffice() -> str | None:
    """Path to the LibreOffice launcher, or None. PATH first, then the usual install locations."""
    for name in ("soffice", "libreoffice"):
        found = shutil.which(name)
        if found:
            return found
    for candidate in _SOFFICE_PATHS:
        if Path(candidate).is_file():
            return candidate
    return None


def find_pdftoppm() -> str | None:
    if os.environ.get("SLIDECRAFT_FORCE_PYMUPDF"):
        return None
    return shutil.which("pdftoppm")


def _import_pymupdf():
    """The pymupdf module, or None. Newer releases are `pymupdf`; older ones only expose `fitz`."""
    for name in ("pymupdf", "fitz"):
        try:
            return __import__(name)
        except ImportError:
            continue
    return None


def require_tools() -> tuple[str, str]:
    """(soffice path, png backend name). Exits with a one-screen install hint when something is missing."""
    soffice = find_soffice()
    if not soffice:
        sys.exit(INSTALL_SOFFICE)
    if find_pdftoppm():
        return soffice, "pdftoppm"
    if _import_pymupdf() is not None:
        return soffice, "pymupdf"
    sys.exit(INSTALL_PNG_TOOL)


def convert_to_pdf(deck: Path, out_dir: Path, soffice: str, timeout: int = 300) -> Path:
    """Convert a .pptx to PDF with headless LibreOffice; returns the PDF path or exits with the error.

    Uses a throwaway LibreOffice profile so a LibreOffice window that is already open (which owns
    the default profile) cannot make the headless conversion silently do nothing."""
    with tempfile.TemporaryDirectory(prefix="slidecraft_lo_profile_") as profile:
        cmd = [soffice, f"-env:UserInstallation={Path(profile).resolve().as_uri()}",
               "--headless", "--convert-to", "pdf", "--outdir", str(out_dir), str(deck)]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                                  errors="replace", timeout=timeout)
        except subprocess.TimeoutExpired:
            sys.exit(f"LibreOffice did not finish within {timeout}s converting {deck}")
    pdf = Path(out_dir) / (Path(deck).stem + ".pdf")
    if not pdf.is_file():
        tail = "\n".join((proc.stdout + proc.stderr).strip().splitlines()[-3:])
        sys.exit(f"expected {pdf} after LibreOffice conversion, not found\n{tail}")
    return pdf


def pdf_to_pngs(pdf: Path, out_dir: Path, prefix: str, dpi: int, first: int | None = None,
                last: int | None = None) -> list[Path]:
    """Rasterize pages first..last (1-indexed, inclusive; default all) to <out_dir>/<prefix>-N.png.

    The page number is zero-padded to the width of the page count, the same naming pdftoppm uses
    (deck of 12 pages -> -01 ... -12), for both backends. Returns the PNG paths in page order."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    pdftoppm = find_pdftoppm()
    if pdftoppm:
        cmd = [pdftoppm, "-png", "-r", str(dpi)]
        if first is not None:
            cmd += ["-f", str(first)]
        if last is not None:
            cmd += ["-l", str(last)]
        cmd += [str(pdf), str(out_dir / prefix)]
        subprocess.run(cmd, check=True)
    else:
        mu = _import_pymupdf()
        if mu is None:
            sys.exit(INSTALL_PNG_TOOL)
        with mu.open(str(pdf)) as doc:
            n = doc.page_count
            width = len(str(n))
            lo = max(1, first or 1)
            hi = min(n, last or n)
            for page_no in range(lo, hi + 1):
                pix = doc[page_no - 1].get_pixmap(dpi=dpi)
                pix.save(str(out_dir / f"{prefix}-{str(page_no).zfill(width)}.png"))
    return sorted(out_dir.glob(f"{prefix}-*.png"), key=_page_key)


def _page_key(p: Path):
    stem = p.stem
    tail = stem.rsplit("-", 1)[-1]
    return int(tail) if tail.isdigit() else 0


def font_report(names=("Inter", "Arial", "Georgia")) -> list[str]:
    """Lines describing how fontconfig resolves each font. Empty when fc-match is unavailable
    (Windows and stock macOS): LibreOffice then substitutes silently, so check renders by eye."""
    fc = shutil.which("fc-match")
    if not fc:
        return []
    lines = []
    for name in names:
        try:
            res = subprocess.run([fc, name], capture_output=True, text=True, encoding="utf-8",
                                 errors="replace", timeout=20)
            lines.append(f"  {name} -> {res.stdout.strip() or 'unresolved'}")
        except (OSError, subprocess.SubprocessError):
            lines.append(f"  {name} -> unresolved")
    return lines
