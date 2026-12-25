#!/usr/bin/env python3
"""Run qa/geometry_check.py on a deck built in template mode (SlideCraftDeck(template=...)).

Usage: python3 scripts/check_template_deck.py deck.pptx [--slide N] [--json]
(On Windows use `py` or `python` in place of `python3`.)

The checker compares shapes with the built-in 13.333 x 7.5 in slide and body zone. A template deck
has its own, which SlideCraftDeck stores in the file's "comments" property; this wrapper reads it,
points the checker's constants at those values, and then runs the checker unchanged. A deck without
that property is checked with the built-in values, exactly like qa/geometry_check.py.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "qa"))

from pptx import Presentation  # noqa: E402 - import follows the sys.path setup

import geometry_check  # noqa: E402 - import follows the sys.path setup

PREFIX = "slidecraft-geometry "


def main() -> None:
    pptx_args = [a for a in sys.argv[1:] if a.lower().endswith(".pptx")]
    if not pptx_args:
        sys.exit(__doc__)
    as_json = "--json" in sys.argv[1:]
    # keep stdout machine-readable under --json: status lines go to stderr then
    status = sys.stderr if as_json else sys.stdout
    prs = Presentation(pptx_args[0])
    note = prs.core_properties.comments or ""
    if note.startswith(PREFIX):
        g = json.loads(note[len(PREFIX):])
        for key in ("SLIDE_W_IN", "SLIDE_H_IN", "BODY_TOP_IN", "BODY_BOTTOM_IN", "BODY_H_IN"):
            setattr(geometry_check, key, g[key])
        print(f"template geometry: slide {g['SLIDE_W_IN']} x {g['SLIDE_H_IN']} in, body {g['BODY_TOP_IN']} to {g['BODY_BOTTOM_IN']} in", file=status)
    else:
        print("no slidecraft template geometry in this file; using the built-in zone", file=status)
    geometry_check.main()


if __name__ == "__main__":
    main()
