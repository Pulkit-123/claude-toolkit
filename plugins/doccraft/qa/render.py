"""QA rendering: turn a .docx into a PDF (and PNGs) for visual inspection, and report
what the PDF actually contains (page count, embedded fonts, unbuilt fields).

Two PDF paths:
  1. macOS (osascript) & Windows (PowerShell Word COM, untested on macOS): drive
     Microsoft Word itself. Most accurate (Word IS the target consumer) but best-effort.
     Skipped on Linux, when Word is not installed, when Word is already open (so a
     failed run can never close your work), when the files sit in a temp folder (Word's
     sandbox asks "Grant File Access" there and hangs), or when DOCCRAFT_NO_WORD=1.
  2. Everywhere: headless LibreOffice with a throwaway profile, timeout-wrapped. It does
     NOT build a table of contents -- use its PDF to check layout, not the TOC.

Environment variables: DOCCRAFT_SOFFICE (path to soffice), DOCCRAFT_NO_WORD,
DOCCRAFT_FORCE_PYMUPDF (skip pdftoppm).
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent.parent / "scripts"
WORD_REFRESH_SCRIPT = SCRIPT_DIR / "refresh_and_export.applescript"
WORD_REFRESH_PS1 = SCRIPT_DIR / "refresh_and_export.ps1"
WORD_APP = Path("/Applications/Microsoft Word.app")

WORD_TIMEOUT_SECONDS = 45
SOFFICE_TIMEOUT_SECONDS = 120

# cached text of a TOC / list-of field that nothing has built yet (see dsl/fields.py)
UNBUILT_MARKER = 'choose "Update Field"'

SOFFICE_HINT = (
    "LibreOffice (soffice) not found, so no PDF preview. The .docx itself is fine. Install:\n"
    "  macOS:   brew install --cask libreoffice\n"
    "  Windows: winget install TheDocumentFoundation.LibreOffice\n"
    "  Linux:   sudo apt install libreoffice\n"
    "  (or set DOCCRAFT_SOFFICE to the full path of soffice)"
)
PNG_HINT = (
    "No PDF-to-image tool found. Install one:\n"
    "  any system: python -m pip install pymupdf   (inside the virtual environment)\n"
    "  macOS:      brew install poppler"
)


@dataclass
class RenderResult:
    pdf_path: Path | None
    fields_resolved: bool
    method: str  # "word" | "soffice" | "none"
    warning: str | None = None


# -- locating tools ------------------------------------------------------------------

def _soffice_locations() -> list[str]:
    locations = [
        "/Applications/LibreOffice.app/Contents/MacOS/soffice",
        str(Path.home() / "Applications/LibreOffice.app/Contents/MacOS/soffice"),
        "/opt/homebrew/bin/soffice",
        "/usr/local/bin/soffice",
    ]
    for var, default in (("ProgramFiles", r"C:\Program Files"), ("ProgramFiles(x86)", r"C:\Program Files (x86)")):
        root = os.environ.get(var) or default
        locations.append(os.path.join(root, "LibreOffice", "program", "soffice.exe"))
    return locations


def find_soffice() -> str | None:
    override = os.environ.get("DOCCRAFT_SOFFICE")
    if override:
        return override if Path(override).is_file() else None
    for name in ("soffice", "libreoffice"):
        found = shutil.which(name)
        if found:
            return found
    return next((c for c in _soffice_locations() if Path(c).is_file()), None)


def _pymupdf():
    """The PyMuPDF module, or None. Newer releases import as `pymupdf`, older as `fitz`."""
    for name in ("pymupdf", "fitz"):
        try:
            return __import__(name)
        except ImportError:
            continue
    return None


# -- Microsoft Word (macOS osascript / Windows COM) ---------------------------------

def _find_windows_word() -> str | None:
    if os.name == "nt":
        found = shutil.which("winword")
        if found:
            return found
    for var, default in (("ProgramFiles", r"C:\Program Files"), ("ProgramFiles(x86)", r"C:\Program Files (x86)")):
        root = Path(os.environ.get(var) or default)
        for sub in ("Microsoft Office/root/Office16/WINWORD.EXE", "Microsoft Office/Office16/WINWORD.EXE"):
            candidate = root / sub
            if candidate.is_file():
                return str(candidate)
    return None


def _find_powershell() -> str | None:
    if os.name == "nt":
        found = shutil.which("powershell")
        if found:
            return found
    sys_root = Path(os.environ.get("SystemRoot") or r"C:\Windows")
    candidate = sys_root / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    return str(candidate) if candidate.is_file() else None


def _word_is_running() -> bool:
    if sys.platform == "win32":
        res = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq WINWORD.EXE"],
            capture_output=True, text=True, errors="replace", check=False,
        )
        return "WINWORD.EXE" in res.stdout.upper()
    return subprocess.run(["pgrep", "-x", "Microsoft Word"], capture_output=True).returncode == 0


def _kill_word() -> None:
    """Only ever called for a Word instance this module itself started."""
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/F", "/IM", "WINWORD.EXE"], capture_output=True, check=False)
        return
    subprocess.run(["pkill", "-9", "-x", "Microsoft Word"], capture_output=True)


def _in_temp_folder(path: Path) -> bool:
    roots = {str(Path(tempfile.gettempdir()).resolve()), "/tmp", "/private/tmp", "/private/var/folders"}
    return any(str(path).startswith(root.rstrip("/") + "/") for root in roots)


def _word_available() -> bool:
    if sys.platform == "darwin":
        return WORD_APP.exists()
    if sys.platform == "win32":
        return bool(_find_powershell() and _find_windows_word())
    return False


def _word_skip_reason(docx_path: Path, pdf_path: Path) -> tuple[bool, str | None]:
    """(skip?, note for the user). Silent where Word automation simply does not apply."""
    if os.environ.get("DOCCRAFT_NO_WORD") or not _word_available():
        return True, None
    if _in_temp_folder(docx_path) or _in_temp_folder(pdf_path):
        return True, "Word skipped: files are in a temporary folder, where Word asks for file access and hangs."
    if _word_is_running():
        return True, "Word skipped: it is already open, and automation must never touch your open documents."
    return False, None


def _word_command(docx_path: Path, pdf_path: Path) -> list[str]:
    if sys.platform == "win32":
        ps = _find_powershell() or "powershell"
        return [ps, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(WORD_REFRESH_PS1),
                str(docx_path), str(pdf_path)]
    return ["osascript", str(WORD_REFRESH_SCRIPT), str(docx_path), str(pdf_path)]


def _try_word_render(docx_path: Path, pdf_path: Path) -> RenderResult:
    try:
        subprocess.run(
            _word_command(docx_path, pdf_path),
            timeout=WORD_TIMEOUT_SECONDS,
            capture_output=True,
            text=True,
            errors="replace",
            check=True,
        )
    except (subprocess.TimeoutExpired, subprocess.CalledProcessError, OSError) as exc:
        _kill_word()
        detail = getattr(exc, "stderr", None) or str(exc)
        return RenderResult(None, False, "word", f"Word automation failed/timed out, falling back to LibreOffice: {detail}")

    if pdf_path.exists():
        return RenderResult(pdf_path, True, "word")
    return RenderResult(None, False, "word", "Word script exited cleanly but no PDF was produced.")


# -- LibreOffice ---------------------------------------------------------------------

def _soffice_attempt(soffice: str, docx_path: Path, out_dir: Path) -> tuple[bool, str]:
    """One soffice invocation. A throwaway profile under the system temp dir means an
    already-open LibreOffice window cannot swallow the job; as_uri() builds a correct
    file URI on Windows and escapes spaces."""
    profile_root = Path(tempfile.mkdtemp(prefix="doccraft_lo_"))
    try:
        result = subprocess.run(
            [
                soffice,
                f"-env:UserInstallation={profile_root.resolve().as_uri()}",
                "--headless",
                "--norestore",
                "--convert-to",
                "pdf",
                "--outdir",
                str(out_dir),
                str(docx_path),
            ],
            timeout=SOFFICE_TIMEOUT_SECONDS,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        detail = result.stderr.strip() or result.stdout.strip()
        return result.returncode == 0, detail
    except (subprocess.TimeoutExpired, OSError) as exc:
        return False, str(exc)
    finally:
        shutil.rmtree(profile_root, ignore_errors=True)


def _try_soffice_render(docx_path: Path, out_dir: Path, *, attempts: int = 2) -> RenderResult:
    soffice = find_soffice()
    if soffice is None:
        return RenderResult(None, False, "none", SOFFICE_HINT)

    pdf_path = out_dir / (docx_path.stem + ".pdf")
    last_detail = ""
    for attempt in range(1, attempts + 1):
        ok, detail = _soffice_attempt(soffice, docx_path, out_dir)
        last_detail = detail
        if ok and pdf_path.exists():
            note = "Rendered via LibreOffice: good for checking layout; it does not build a table of contents."
            if attempt > 1:
                note = f"(succeeded on retry {attempt}/{attempts}) " + note
            return RenderResult(pdf_path, False, "soffice", note)
        if attempt < attempts:
            time.sleep(2)

    return RenderResult(None, False, "soffice", f"soffice failed after {attempts} attempt(s): {last_detail}")


def render_qa_pdf(docx_path: str | Path, out_dir: str | Path, *, use_word: bool = True) -> RenderResult:
    docx_path = Path(docx_path).resolve()
    out_dir = Path(out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = out_dir / (docx_path.stem + ".pdf")

    # a PDF left over from an earlier run must never pass for this run's result
    try:
        pdf_path.unlink(missing_ok=True)
    except PermissionError:
        return RenderResult(None, False, "none", f"close {pdf_path} (it is open in a viewer) and render again")

    notes: list[str] = []
    result = None
    skip, reason = _word_skip_reason(docx_path, pdf_path) if use_word else (True, None)
    if reason:
        notes.append(reason)
    if not skip:
        word_result = _try_word_render(docx_path, pdf_path)
        if word_result.pdf_path is not None:
            result = word_result
        elif word_result.warning:
            notes.append(word_result.warning)

    if result is None:
        result = _try_soffice_render(docx_path, out_dir)

    if result.pdf_path is not None:
        info = inspect_pdf(result.pdf_path)
        if info is not None and info["unbuilt_fields"]:
            result.fields_resolved = False
            notes.append("The table of contents is still a placeholder: open the .docx in Word and update fields.")
    if result.warning:
        notes.append(result.warning)
    result.warning = " | ".join(notes) or None
    return result


# -- looking at the PDF --------------------------------------------------------------

def inspect_pdf(pdf_path: str | Path) -> dict | None:
    """{"pages": int, "fonts": [names], "unbuilt_fields": bool}, or None without PyMuPDF."""
    mu = _pymupdf()
    if mu is None:
        return None
    fonts: set[str] = set()
    unbuilt = False
    with mu.open(str(pdf_path)) as doc:
        for page in doc:
            for font in page.get_fonts():
                fonts.add(re.sub(r"^[A-Z]{6}\+", "", font[3]))  # drop the subset prefix
            text = " ".join(page.get_text().split())
            unbuilt = unbuilt or UNBUILT_MARKER in text.replace("\u201c", '"').replace("\u201d", '"')
        pages = doc.page_count
    return {"pages": pages, "fonts": sorted(fonts), "unbuilt_fields": unbuilt}


def font_was_used(fonts: list[str], expected: str) -> bool:
    """Whether `expected` (e.g. "Times New Roman") is among the PDF's embedded fonts.
    Renderers silently substitute a missing font, which also shifts page breaks."""
    def norm(name: str) -> str:
        return re.sub(r"[^a-z0-9]", "", name.lower())

    return any(norm(f).startswith(norm(expected)) for f in fonts)


# open fonts with identical character widths: same line and page breaks as the original
METRIC_COMPATIBLE = {
    "Times New Roman": "Liberation Serif",
    "Arial": "Liberation Sans",
    "Courier New": "Liberation Mono",
    "Calibri": "Carlito",
    "Cambria": "Caladea",
}


def font_note(fonts: list[str], expected: str) -> str | None:
    """None when the PDF uses `expected`; otherwise one line saying how much it matters."""
    if font_was_used(fonts, expected):
        return None
    twin = METRIC_COMPATIBLE.get(expected)
    if twin and font_was_used(fonts, twin):
        return f"note: the preview used {twin} for {expected} (same widths, so page breaks hold)"
    return f"WARNING: '{expected}' is not in the PDF (substituted?). Fonts used: {', '.join(fonts)}"


def _page_number(path: Path) -> int:
    return int(path.stem.rsplit("-", 1)[-1])


def pdf_to_pngs(pdf_path: str | Path, out_dir: str | Path, dpi: int = 150) -> list[Path]:
    """One <stem>-N.png per page, via pdftoppm if present, else PyMuPDF."""
    pdf_path = Path(pdf_path)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    pattern = re.compile(re.escape(pdf_path.stem) + r"-\d+\.png$")

    def pages() -> list[Path]:
        return sorted((p for p in out_dir.iterdir() if pattern.match(p.name)), key=_page_number)

    for stale in pages():  # images of pages that no longer exist would mislead the check
        stale.unlink()

    pdftoppm = None if os.environ.get("DOCCRAFT_FORCE_PYMUPDF") else shutil.which("pdftoppm")
    mu = _pymupdf()
    if pdftoppm:
        try:
            subprocess.run(
                [pdftoppm, "-png", "-r", str(dpi), str(pdf_path), str(out_dir / pdf_path.stem)],
                timeout=120,
                check=True,
                capture_output=True,
            )
            return pages()
        except (subprocess.SubprocessError, OSError):
            if mu is None:
                raise
    if mu is None:
        raise RuntimeError(PNG_HINT)
    with mu.open(str(pdf_path)) as doc:
        width = len(str(doc.page_count))
        for number, page in enumerate(doc, start=1):
            page.get_pixmap(dpi=dpi).save(str(out_dir / f"{pdf_path.stem}-{str(number).zfill(width)}.png"))
    return pages()
