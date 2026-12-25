#!/usr/bin/env python3
"""One sample slide per theme, rendered to a labelled contact sheet, so a theme can be judged by eye.

Usage (on Windows use `py` or `python` in place of `python3`):
  python3 scripts/theme_gallery.py                      # every theme: built-in, extra (tf-) and yours
  python3 scripts/theme_gallery.py --prefix tf-         # only ids starting with tf-
  python3 scripts/theme_gallery.py --themes acme,bain-red
  python3 scripts/theme_gallery.py --covers             # add a cover slide before each sample
Options: --out DIR (default demo/out/theme_gallery), --no-render (build the .pptx only).
Writes theme_gallery.pptx and sheet0.png, sheet1.png ... into DIR (rendering needs LibreOffice, see
scripts/contact_sheet.py). The slide label shows the theme id; the deck is also run through the
geometry check and any finding is printed.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dsl.core import SPACE_4_IN, SlideCraftDeck, SlideMeta  # noqa: E402 - import follows the sys.path setup
from dsl.primitives import (  # noqa: E402 - import follows the sys.path setup
    add_callout_box, add_chart, add_comparison_cards, add_stat_callout, add_table,
)
from dsl.theme import list_themes, load_theme  # noqa: E402 - import follows the sys.path setup


def add_sample_slide(deck: SlideCraftDeck, theme_id: str) -> None:
    t = deck.theme
    s = deck.add_slide(SlideMeta(action_title=f"{t.display_name}: how this theme looks on a working slide",
                                 category_badge=theme_id, source="Illustrative data",
                                 confidentiality_note=f"Fonts: {t.font_display} / {t.font_body}"))
    top = deck.body_top_in
    h = add_callout_box(s, 1, 12, top, "The point", "Cards, tables and charts take their colours and fonts from the theme.")
    r1 = top + h + SPACE_4_IN
    ch = add_comparison_cards(s, r1, [
        {"title": "Muted card", "variant": "muted", "body": ["**Neutral** fill for supporting facts."]},
        {"title": "Highlight card", "variant": "highlight", "body": ["**Accent** fill for the one thing that matters."]},
    ], weights=[1, 1], col_start=1, col_span=8)
    add_stat_callout(s, 9, 4, r1, "42%", "Headline number", bordered=True, height_in=ch)
    r2 = r1 + ch + SPACE_4_IN
    th = add_table(s, r2, ["Item", "2024", "2025"], [["Revenue", "120", "148"], ["Margin", "18%", "21%"]])
    add_chart(s, r2 + th + SPACE_4_IN, "bar", ["A", "B", "C", "D"], {"Series 1": [4, 7, 5, 9], "Series 2": [3, 5, 6, 8]},
              height_in=1.6, col_start=1, col_span=6)


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Contact sheet with one sample slide per theme.")
    ap.add_argument("--themes", help="comma-separated theme ids")
    ap.add_argument("--prefix", help="only theme ids starting with this")
    ap.add_argument("--covers", action="store_true")
    ap.add_argument("--out", default=str(ROOT / "demo" / "out" / "theme_gallery"))
    ap.add_argument("--no-render", action="store_true")
    args = ap.parse_args()

    ids = sorted(list_themes())
    if args.themes:
        ids = [i.strip() for i in args.themes.split(",") if i.strip()]
    if args.prefix:
        ids = [i for i in ids if i.startswith(args.prefix)]
    if not ids:
        sys.exit("no themes selected")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    deck = SlideCraftDeck(theme=ids[0])
    for tid in ids:
        deck.theme = load_theme(tid)  # one deck, one slide per theme: a slide takes the theme current when it is added
        if args.covers:
            deck.add_title_slide(deck.theme.display_name, subtitle=tid)
        add_sample_slide(deck, tid)
    pptx = out / "theme_gallery.pptx"
    deck.save(pptx)
    print(f"{len(ids)} themes -> {pptx}")
    res = subprocess.run([sys.executable, str(ROOT / "qa" / "geometry_check.py"), str(pptx)],
                         capture_output=True, text=True, encoding="utf-8", errors="replace")
    print(res.stdout.strip() or "geometry check: no output")
    if not args.no_render:
        cols = "3"
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "contact_sheet.py"), str(pptx), str(out), "55", cols],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        print(r.stdout.strip() or r.stderr.strip())


if __name__ == "__main__":
    main()
