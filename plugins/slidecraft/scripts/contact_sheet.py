#!/usr/bin/env python3
"""Render a whole .pptx to contact-sheet PNGs (12 slides per image) for fast visual review.

Usage: python3 scripts/contact_sheet.py <deck.pptx> [out_dir] [dpi] [cols]
(On Windows use `py` or `python` in place of `python3`.)
Needs LibreOffice plus either poppler's pdftoppm or the pymupdf package, and Pillow; the lookup
logic is shared with render.py in scripts/_render_common.py. Writes <out_dir>/sheet0.png,
sheet1.png, ... and prints their paths. Default out_dir is <deck dir>/render. Use it after every
build instead of rendering slides one by one; then open the sheets and look. This is a
macro-layout check only (LibreOffice differs from PowerPoint).
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from PIL import Image  # noqa: E402 - import follows the sys.path setup

from _render_common import convert_to_pdf, pdf_to_pngs, require_tools  # noqa: E402 - import follows the sys.path setup


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    deck = Path(sys.argv[1]).resolve()
    out = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else deck.parent / "render"
    dpi = int(sys.argv[3]) if len(sys.argv) > 3 else 50
    cols = int(sys.argv[4]) if len(sys.argv) > 4 else 4
    if not deck.is_file():
        sys.exit(f"deck not found: {deck}")
    soffice, _ = require_tools()
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="slidecraft_sheet_") as tmp:
        tmp = Path(tmp)
        pdf = convert_to_pdf(deck, tmp, soffice)
        files = pdf_to_pngs(pdf, tmp, "s", dpi)
        if not files:
            sys.exit("no slides were rendered")
        with Image.open(files[0]) as first:
            w, h = first.size
        per = cols * 3
        for k in range(0, len(files), per):
            grp = files[k:k + per]
            rows = (len(grp) + cols - 1) // cols
            sheet = Image.new("RGB", (w * cols, h * rows), "white")
            for i, f in enumerate(grp):
                with Image.open(f) as im:
                    sheet.paste(im, ((i % cols) * w, (i // cols) * h))
            path = out / f"sheet{k // per}.png"
            sheet.save(path)
            print(path)


if __name__ == "__main__":
    main()
