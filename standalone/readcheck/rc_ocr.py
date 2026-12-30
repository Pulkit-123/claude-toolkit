"""Optional tesseract cross-check. A word the page image shows but OCR cannot find is reported as 'uncertain'."""
import re
import shutil

from rc_core import run

OCR_TIMEOUT = 120
# shortcut: words with fewer than 3 letters or digits (bullets, "a", "1") are not cross-checked; OCR misses them too often
MIN_CHECK_CHARS = 3


def worth_checking(text):
    return len(re.findall(r"[A-Za-z0-9]", text)) >= MIN_CHECK_CHARS


def ocr_boxes(png):
    """Word boxes (x0, y0, x1, y1) in image pixels, or None when tesseract is missing or fails."""
    if shutil.which("tesseract") is None:
        return None
    proc = run(["tesseract", png, "stdout", "tsv"], OCR_TIMEOUT)
    if proc.returncode != 0:
        return None
    boxes = []
    for line in proc.stdout.decode("utf-8", "replace").splitlines()[1:]:
        cols = line.split("\t")
        if len(cols) < 12 or cols[0] != "5" or not cols[11].strip():
            continue
        left, top, width, height = (int(value) for value in cols[6:10])
        boxes.append((left, top, left + width, top + height))
    return boxes


def found_by_ocr(box, boxes):
    """True when an OCR box covers at least 30 % of the word's box."""
    x0, y0, x1, y1 = box
    area = (x1 - x0) * (y1 - y0)
    for ox0, oy0, ox1, oy1 in boxes:
        overlap_w = min(x1, ox1) - max(x0, ox0)
        overlap_h = min(y1, oy1) - max(y0, oy0)
        if overlap_w > 0 and overlap_h > 0 and overlap_w * overlap_h >= 0.3 * area:
            return True
    return False
