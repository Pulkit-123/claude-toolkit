"""Temporary copy of a PDF with wider page boxes (pikepdf), so pdftotext also returns text off the page."""
import os

WIDEN = 2000  # points added around each page box in the temporary copy


def widened_copy(pdf, work):
    """Path of a copy with widened MediaBox and CropBox, or None when the file cannot be copied this way."""
    try:
        import pikepdf  # lazy: the CLI may re-run itself under a Python that has it
    except ImportError:
        return None
    path = os.path.join(work, "widened.pdf")
    try:
        with pikepdf.open(pdf) as doc:  # opened read only; the copy is saved elsewhere
            for page in doc.pages:
                x0, y0, x1, y1 = (float(v) for v in page.mediabox)
                wide = [x0 - WIDEN, y0 - WIDEN, x1 + WIDEN, y1 + WIDEN]
                page.obj.MediaBox = wide
                if "/CropBox" in page.obj:
                    page.obj.CropBox = wide
            doc.save(path)
    except (pikepdf.PdfError, OSError):
        return None
    return path
