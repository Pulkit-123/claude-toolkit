"""Word positions from the PDF text layer (pdftotext -bbox) and the visibility test for each word."""
import html
import os
import re
from dataclasses import dataclass

from rc_core import CONTRAST_MIN, PAGE_DPI, TINY_PT, CheckError, run
from rc_render import ink_contrast
from rc_widen import WIDEN, widened_copy

PAGE_RE = re.compile(r'<page width="([\d.]+)" height="([\d.]+)">(.*?)</page>', re.DOTALL)
WORD_RE = re.compile(r'<word xMin="([-\d.]+)" yMin="([-\d.]+)" xMax="([-\d.]+)" yMax="([-\d.]+)">(.*?)</word>', re.DOTALL)
NO_INK = "no visible ink: white on white, same colour as the background, under a solid shape, or invisible text mode"


@dataclass
class Word:
    x0: float
    y0: float
    x1: float
    y1: float
    text: str


def check_encryption(pdf):
    """Stop early on a PDF that cannot be read at all."""
    proc = run(["pdfinfo", pdf], 60)
    text = proc.stdout.decode("utf-8", "replace")
    if proc.returncode != 0 or "Pages:" not in text:
        raise CheckError("cannot open this PDF; it may be corrupt. Ask for a new copy.")
    if re.search(r"^Encrypted:\s+yes", text, re.MULTILINE):
        raise CheckError("PDF is password-protected; readcheck cannot read it. Ask for an unlocked copy.")


def pdftotext_pages(pdf, work, tag):
    """(width, height, words) per page from pdftotext -bbox, for the given PDF."""
    out = os.path.join(work, f"boxes-{tag}.html")
    proc = run(["pdftotext", "-bbox", pdf, out], 300)
    if proc.returncode != 0 or not os.path.exists(out):
        raise CheckError("cannot extract text from this PDF; it may be corrupt or damaged")
    with open(out, encoding="utf-8", errors="replace") as handle:
        doc = handle.read()
    return [(float(w), float(h), parse_words(body)) for w, h, body in PAGE_RE.findall(doc)]


def parse_words(body):
    words = []
    for x0, y0, x1, y1, raw in WORD_RE.findall(body):
        text = html.unescape(raw).strip()
        if text:
            words.append(Word(float(x0), float(y0), float(x1), float(y1), text))
    return words


def read_pages(pdf, work):
    """(pages, outside_checked). pages: one list of Word per page. outside_checked: wholly-off-page text was looked for."""
    pages = [words for _w, _h, words in pdftotext_pages(pdf, work, "visible")]
    wide = widened_copy(pdf, work)
    if wide is None:
        return pages, False
    try:
        wide_pages = pdftotext_pages(wide, work, "wide")
    except CheckError:
        return pages, False
    if len(wide_pages) != len(pages):
        return pages, False
    for index, (width, height, words) in enumerate(wide_pages):
        page_w, page_h = width - 2 * WIDEN, height - 2 * WIDEN
        for word in words:
            moved = Word(word.x0 - WIDEN, word.y0 - WIDEN, word.x1 - WIDEN, word.y1 - WIDEN, word.text)
            if wholly_outside(moved, page_w, page_h):
                pages[index].append(moved)
    return pages, True


def wholly_outside(word, page_w, page_h):
    return word.x1 <= 0 or word.y1 <= 0 or word.x0 >= page_w or word.y0 >= page_h


def pixel_box(word, img):
    """The word's box in page-image pixels, clipped to the image. Empty when the word is off the page."""
    scale = PAGE_DPI / 72
    width, height, _ = img
    x0 = max(0, int(word.x0 * scale))
    y0 = max(0, int(word.y0 * scale))
    x1 = min(width, int(word.x1 * scale) + 1)
    y1 = min(height, int(word.y1 * scale) + 1)
    return x0, y0, x1, y1


def word_problem(word, img):
    """Why a word is hidden, or None when it looks visible."""
    if word.y1 - word.y0 < TINY_PT:
        return f"text under {TINY_PT:g} pt tall (too small to read)"
    box = pixel_box(word, img)
    if box[2] <= box[0] or box[3] <= box[1]:
        return "text outside the page"
    if ink_contrast(img, box) < CONTRAST_MIN:
        return NO_INK
    return None
