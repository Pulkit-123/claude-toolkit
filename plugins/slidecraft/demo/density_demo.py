#!/usr/bin/env python3
"""Proof that density is a real, working dimension: the SAME content, rendered through the
SAME primitive, at all three density tiers, with zero overlap or clipping. Built alongside
suggest_layout() (dsl/archetypes.py) as part of the density-as-3-dimensions design.

Run: python3 demo/density_demo.py
Then: python3 qa/geometry_check.py demo/out/density_demo.pptx
Then: python3 scripts/render.py demo/out/density_demo.pptx 1 1 density_demo
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dsl.core import BODY_TOP_IN, SPACE_4_IN, SlideCraftDeck, SlideMeta
from dsl.primitives import add_comparison_cards

CARDS = [
    {"title": "Short term (0-3 months)", "variant": "muted", "body": [
        "**Split the refill clock** into order, packing, dispatch, drop-off.",
        "**Record the reason** behind every late-or-missed refill.",
    ]},
    {"title": "Longer term (6-12 months)", "variant": "highlight", "body": [
        "**Add stock sensors** to machines at high-use sites.",
        "**Redraw delivery routes** around the highest-volume offices.",
    ]},
]


def build(theme_id: str, out_path: str):
    deck = SlideCraftDeck(theme=theme_id)
    s = deck.add_slide(SlideMeta(
        action_title="Density-tier comparison: same content, three densities",
        category_badge="Density test", source="Illustrative demo data",
    ))
    top = BODY_TOP_IN
    for density in ("compact", "standard", "spacious"):
        h = add_comparison_cards(s, top, CARDS, col_start=1, col_span=12, density=density)
        top += h + SPACE_4_IN * 0.6
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    deck.save(out_path)
    print(f"saved {out_path} (theme={theme_id})")


if __name__ == "__main__":
    build("classic-navy", "demo/out/density_demo.pptx")
