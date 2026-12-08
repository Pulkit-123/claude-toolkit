#!/usr/bin/env python3
"""Worked examples of suggest_layout() (dsl/archetypes.py) — the "ask what fits before you
commit" query. Not a full deck; just prints ranked options for a few realistic content
shapes so the ranking/fit logic is easy to sanity-check without rendering anything.

Run: python3 demo/suggest_layout_demo.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dsl.archetypes import best_layout, suggest_layout
from dsl.core import BODY_H_IN, SlideCraftDeck, SlideMeta


def show(title, kind, content, available_height_in):
    print(f"\n=== {title} (available: {available_height_in:.2f}in) ===")
    for o in suggest_layout(_S, kind, content, available_height_in):
        flag = "FITS" if o.fits else "overflow"
        note = f"  [{o.note}]" if o.note else ""
        print(f"  {o.archetype:18s} {o.density:9s} {o.estimated_height_in:5.2f}in  {flag}{note}")
    best = best_layout(_S, kind, content, available_height_in)
    print(f"  -> best_layout(): {best.archetype}/{best.density}" if best else "  -> best_layout(): NONE FIT (shorten content or split the slide)")


if __name__ == "__main__":
    deck = SlideCraftDeck(theme="classic-navy")
    _S = deck.add_slide(SlideMeta(action_title="suggest_layout worked examples", category_badge="Demo"))

    show("A tight comparison row", "comparison", {"cards": [
        {"title": "Doing now", "body": ["**Track stock levels** across every site.",
                                          "**Standardize the delay log** before rerouting.",
                                          "**Plan driver capacity** against real availability."]},
        {"title": "Not doing yet", "body": ["**Expanding the delivery fleet** before it's measured.",
                                              "**Building a forecast model** the data can't support yet."]},
    ]}, available_height_in=1.4)

    show("A single stat, plenty of room", "stat",
         {"label": "Cancellations after a missed refill", "caption": "Made-up exit survey, for illustration.",
          "bordered": True}, available_height_in=2.0)

    show("A 7-item comparison (over the recommended range)", "comparison", {"cards": [
        {"title": f"Item {i}", "body": ["One short line."]} for i in range(7)
    ]}, available_height_in=BODY_H_IN)

    show("Content too long for any density", "comparison", {"cards": [
        {"title": "Doing now", "body": ["**Track stock levels** at every site and machine type, including resellers' machines."] * 4},
        {"title": "Not doing yet", "body": ["**Expanding the delivery fleet** before the current one is fully measured and audited."] * 4},
    ]}, available_height_in=0.8)
