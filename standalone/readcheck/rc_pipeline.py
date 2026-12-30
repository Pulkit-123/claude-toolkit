"""Check one file: convert if needed, test every word's visibility, and write the outputs."""
import os
import sys
import tempfile
from dataclasses import dataclass, field

from rc_convert import office_to_pdf
from rc_core import CheckError, Finding
from rc_ocr import found_by_ocr, ocr_boxes, worth_checking
from rc_office_xml import scan_office
from rc_output import write_outputs
from rc_pdf import check_encryption, pixel_box, read_pages, word_problem
from rc_render import render_ppm, save_png

OFFICE = (".docx", ".pptx", ".xlsx")
PDF = ".pdf"
PROGRESS_OVER = 200  # pages; above this, progress is written to stderr every 20 pages


@dataclass
class Result:
    source: str
    out_dir: str
    pages: int = 0
    scanned: bool = False
    ocr_ran: bool = False
    outside_checked: bool = False
    findings: list = field(default_factory=list)


def check_file(src, out_dir):
    """Check one file, write visible.txt, hidden.txt and pages/, and return a Result."""
    ext = os.path.splitext(src)[1].lower()
    if ext not in OFFICE + (PDF,):
        raise CheckError(f"unsupported file type '{ext or '(none)'}'; readcheck reads PDF, DOCX, PPTX and XLSX")
    if not os.path.isfile(src):
        raise CheckError("file not found")
    pages_dir = os.path.join(out_dir, "pages")
    os.makedirs(pages_dir, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="readcheck-work-") as work:
        findings = []
        if ext == PDF:
            pdf = src
        else:
            findings = scan_office(src, ext)
            pdf = office_to_pdf(src, work)
        check_encryption(pdf)
        pages, outside_checked = read_pages(pdf, work)
        scanned = not any(pages)
        page_findings, visible, ocr_ran = check_pages(pdf, pages, work, pages_dir, not scanned)
    findings += page_findings
    write_outputs(out_dir, visible, findings, scanned)
    return Result(src, out_dir, len(pages), scanned, ocr_ran, outside_checked, findings)


def check_pages(pdf, pages, work, pages_dir, use_ocr):
    """Render each page, test its words, and return (findings, visible words per page, ocr_ran)."""
    findings, visible, ocr_ran = [], [], False
    for number, words in enumerate(pages, 1):
        if len(pages) > PROGRESS_OVER and number % 20 == 0:
            sys.stderr.write(f"readcheck: page {number}/{len(pages)}\n")
        png = save_png(pdf, number, pages_dir)
        if not words:
            visible.append([])
            continue
        img = render_ppm(pdf, number, work)
        boxes = ocr_boxes(png) if use_ocr else None
        ocr_ran = ocr_ran or boxes is not None
        kept, page_findings = test_words(words, img, boxes, number)
        findings += page_findings
        visible.append(kept)
    return findings, visible, ocr_ran


def test_words(words, img, boxes, number):
    """Split one page's words into visible words and findings."""
    kept, findings = [], []
    for word in words:
        reason = word_problem(word, img)
        if reason:
            findings.append(Finding("hidden", f"page {number}", reason, word.text))
            continue
        kept.append(word)
        if boxes is not None and worth_checking(word.text) and not found_by_ocr(pixel_box(word, img), boxes):
            findings.append(Finding("uncertain", f"page {number}",
                                    "visible in the page image, but OCR did not find it; check the page image",
                                    word.text))
    return kept, findings
