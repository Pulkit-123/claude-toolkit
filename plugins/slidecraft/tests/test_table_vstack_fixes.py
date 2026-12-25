"""Regression tests for add_table row heights and VStack + add_footer_banner."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from pptx.util import Inches

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dsl.core import SlideCraftDeck, SlideMeta, estimate_text_block_height_in
from dsl.primitives import (
    VStack,
    _table_row_heights_in,
    add_callout_box,
    add_footer_banner,
    add_table,
)


def test_add_table_applies_computed_row_heights():
    deck = SlideCraftDeck()
    sb = deck.add_slide(SlideMeta(action_title="Variable row height table"))
    headers = ["ID", "Description", "Owner"]
    rows = [
        [
            "1",
            "Long wrapped description that spans multiple lines in the middle column so it needs extra vertical height to fit all of the detailed operational context, edge cases, and handoff notes without clipping or overflowing the cell boundary.",
            "Ops",
        ],
        ["2", "Short", "Eng"],
    ]
    add_table(sb, deck.body_top_in, headers, rows, col_widths=[1, 4, 1], font_size_pt=10.0)
    tbl_shape = next(s for s in sb.slide.shapes if getattr(s, "has_table", False))
    row_heights = [r.height for r in tbl_shape.table.rows]
    assert sum(row_heights) == tbl_shape.height
    assert row_heights[1] > row_heights[2]


def test_vstack_add_footer_banner():
    deck = SlideCraftDeck()
    sb = deck.add_slide(SlideMeta(action_title="Footer banner in VStack"))
    stack = VStack(sb, gap_in=0.25)
    start_top = stack.top
    h = stack.add(add_footer_banner, 0.35, "So what", "Key takeaway for the slide.")
    assert h == 0.35
    assert stack.top == start_top + 0.35 + 0.25


def test_vstack_add_keyword_only_top_in():
    def custom_prim(sb, col_start, *, top_in, height=0.4):
        assert top_in >= 0
        return height

    deck = SlideCraftDeck()
    sb = deck.add_slide(SlideMeta(action_title="Keyword-only top_in"))
    stack = VStack(sb, gap_in=0.2)
    start_top = stack.top
    h = stack.add(custom_prim, 1, height=0.4)
    assert h == 0.4
    assert stack.top == start_top + 0.4 + 0.2


def test_vstack_add_overflow_leaves_no_orphaned_shapes():
    deck = SlideCraftDeck()
    sb = deck.add_slide(SlideMeta(action_title="Overflow rollback"))
    stack = VStack(sb, top_in=1.5, bottom_in=2.5, gap_in=0.2)
    stack.add(add_callout_box, 1, 12, "Point", "Short summary")
    shapes_before = len(sb.slide.shapes)
    elements_before = len(sb._elements)
    top_before = stack.top
    assert shapes_before > 0
    assert elements_before > 0

    with pytest.raises(ValueError, match="exceeds body bottom"):
        stack.add(add_table, ["Col A", "Col B"], [[str(i), str(i)] for i in range(10)])

    assert len(sb.slide.shapes) == shapes_before
    assert len(sb._elements) == elements_before
    assert stack.top == top_before


def test_table_row_heights_narrow_column_not_clamped():
    headers = ["ID", "Name"]
    rows = [["ABCDEF", "Ok"]]
    heights = _table_row_heights_in(headers, rows, [0.25, 5.0], header_pt=10.5, body_pt=10.0)
    expected_row_h = estimate_text_block_height_in("ABCDEF", 10.0, 0.25 - 0.15) + 0.10
    assert heights[1] == pytest.approx(expected_row_h)
    clamped_row_h = estimate_text_block_height_in("ABCDEF", 10.0, 0.25) + 0.10
    assert heights[1] > clamped_row_h


def test_add_table_explicit_height_weights_rows_by_content():
    deck = SlideCraftDeck()
    sb = deck.add_slide(SlideMeta(action_title="Explicit height weighted rows"))
    headers = ["ID", "Description", "Owner"]
    rows = [
        [
            "1",
            "Long wrapped description that spans multiple lines in the middle column so it needs extra vertical height to fit all of the detailed operational context, edge cases, and handoff notes without clipping.",
            "Ops",
        ],
        ["2", "Short", "Eng"],
    ]
    used_h = add_table(
        sb, deck.body_top_in, headers, rows, height_in=3.0, col_widths=[1, 4, 1], font_size_pt=10.0
    )
    assert used_h == pytest.approx(3.0)
    tbl_shape = next(s for s in sb.slide.shapes if getattr(s, "has_table", False))
    assert tbl_shape.height == Inches(3.0)
    row_heights = [r.height for r in tbl_shape.table.rows]
    assert sum(row_heights) == tbl_shape.height
    assert row_heights[1] > row_heights[2]
