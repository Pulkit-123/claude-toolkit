#!/usr/bin/env python3
"""Render specific slides of a .pptx to PNG for visual review (macOS, Windows, Linux).

Cross-platform replacement for render.sh, with the same arguments and output naming.

Usage: python3 scripts/render.py <deck.pptx> <first_slide> <last_slide> [label] [dpi]
  python3 scripts/render.py build/deck.pptx 3 3 stat_slide_check     # one slide, default 150 dpi
  python3 scripts/render.py build/deck.pptx 1 5 first_pass 110       # a range, custom dpi
(On Windows use `py` or `python` in place of `python3`.)

Output: <dir of deck.pptx>/render/<label>-N.png for each slide in range (N zero-padded to the
width of the deck's page count, as pdftoppm does).

Needs LibreOffice, plus either poppler's pdftoppm or the pymupdf package; the lookup logic is in
scripts/_render_common.py and prints an install hint for macOS and Windows if something is missing.

Because of font and LibreOffice differences, this is a MACRO-layout check (is the chart on the right,
did the accent color apply, is there gross overlap), never a reason to micro-nudge coordinates to
make a LibreOffice render look pixel-perfect. qa/geometry_check.py should already have caught
overlap and overflow before this runs.
"""

from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _render_common import convert_to_pdf, font_report, pdf_to_pngs, require_tools  # noqa: E402 - import follows the sys.path setup


def main() -> None:
    ap = argparse.ArgumentParser(description="Render slides of a .pptx to PNG.")
    ap.add_argument("deck")
    ap.add_argument("first_slide", type=int)
    ap.add_argument("last_slide", type=int)
    ap.add_argument("label", nargs="?", default="review")
    ap.add_argument("dpi", nargs="?", type=int, default=150)
    args = ap.parse_args()

    deck = Path(args.deck).resolve()
    if not deck.is_file():
        sys.exit(f"deck not found: {deck}")
    out_dir = deck.parent / "render"
    out_dir.mkdir(parents=True, exist_ok=True)

    soffice, backend = require_tools()

    fonts = font_report()
    if fonts:
        print("-- font resolution check --")
        print("\n".join(fonts))

    print("-- converting to pdf --")
    with tempfile.TemporaryDirectory(prefix="slidecraft_render_") as tmp:
        pdf = convert_to_pdf(deck, Path(tmp), soffice)
        print(f"-- rasterizing slides {args.first_slide}-{args.last_slide} at {args.dpi}dpi ({backend}) --")
        pdf_to_pngs(pdf, out_dir, args.label, args.dpi, args.first_slide, args.last_slide)

    print("-- output --")
    for p in sorted(out_dir.glob(f"{args.label}-*.png")):
        print(p)


if __name__ == "__main__":
    main()
