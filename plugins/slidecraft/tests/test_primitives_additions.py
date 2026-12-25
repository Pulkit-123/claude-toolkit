"""Tests for add_table(col_widths, font_size_pt) and VStack in dsl/primitives.py."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dsl.core import SlideCraftDeck, SlideMeta, set_geometry
from dsl.primitives import VStack, add_callout_box, add_table, estimate_table_height


def test_add_table_col_widths_and_font_size():
    deck = SlideCraftDeck()
    sb = deck.add_slide(SlideMeta(action_title="Table test"))
    headers = ["Item", "Description", "Note"]
    rows = [["Long item name that wraps in a narrow column", "Detail", "OK"]]
    h_narrow = estimate_table_height(rows, headers=headers, col_widths=[1, 4, 4], font_size_pt=10.0)
    h_wide = estimate_table_height(rows, headers=headers, col_widths=[4, 1, 1], font_size_pt=10.0)
    assert h_narrow > h_wide
    assert estimate_table_height(rows, headers=headers, font_size_pt=8.0) < estimate_table_height(
        rows, headers=headers, font_size_pt=12.0
    )

    add_table(sb, deck.body_top_in, headers, rows, col_start=2, col_span=8, col_widths=[1, 3, 2], font_size_pt=8.0)
    tbl_shape = next(s for s in sb.slide.shapes if getattr(s, "has_table", False))
    cols = tbl_shape.table.columns
    assert sum(c.width for c in cols) == tbl_shape.width
    assert cols[1].width > cols[2].width > cols[0].width
    assert tbl_shape.table.cell(1, 0).text_frame.paragraphs[0].runs[0].font.size.pt == pytest.approx(8.0)


def test_vstack_places_and_overflows_with_template_geometry():
    custom = {
        "SLIDE_W_IN": 13.333, "SLIDE_H_IN": 7.5, "MARGIN_IN": 0.5, "CONTENT_W_IN": 12.333,
        "TITLE_ZONE_H_IN": 1.0, "FOOTER_ZONE_H_IN": 0.5,
        "BODY_TOP_IN": 1.2, "BODY_BOTTOM_IN": 4.0, "BODY_H_IN": 2.8,
    }
    try:
        deck = SlideCraftDeck()
        sb = deck.add_slide(SlideMeta(action_title="Stack test"))
        set_geometry(custom)
        stack = VStack(sb, gap_in=0.2)
        assert stack.top == pytest.approx(1.2)
        h1 = stack.add(add_callout_box, 1, 12, "Point", "Short summary")
        assert stack.top == pytest.approx(1.2 + h1 + 0.2)
        h2 = stack.add(add_table, ["Col A", "Col B"], [["1", "2"]])
        assert stack.top == pytest.approx(1.2 + h1 + 0.2 + h2 + 0.2)
        with pytest.raises(ValueError, match="exceeds body bottom"):
            stack.add(add_table, ["Col A", "Col B"], [[str(i), str(i)] for i in range(10)])
    finally:
        set_geometry(None)
