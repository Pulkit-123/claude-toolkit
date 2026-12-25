"""Table mechanics python-docx doesn't expose at the high-level API.

Repeating a header row on every printed page (w:tblHeader) has no python-docx API --
a one-line oxml fix. Column widths need setting on both the table grid AND every cell
or Word ignores them.
"""

from __future__ import annotations

from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Emu
from docx.table import Table, _Row

_AFTER_CANT_SPLIT = frozenset({
    qn("w:trHeight"), qn("w:tblHeader"), qn("w:tblCellSpacing"),
    qn("w:jc"), qn("w:hidden"), qn("w:ins"), qn("w:del"), qn("w:trPrChange"),
})
_AFTER_TBL_HEADER = frozenset({
    qn("w:tblCellSpacing"), qn("w:jc"), qn("w:hidden"), qn("w:ins"), qn("w:del"), qn("w:trPrChange"),
})


def _get_or_insert_tr_flag(tr, tag: str, after_tags: frozenset[str]) -> OxmlElement:
    tr_pr = tr.get_or_add_trPr()
    existing = tr_pr.find(qn(tag))
    if existing is None:
        existing = OxmlElement(tag)
        idx = next((i for i, c in enumerate(tr_pr) if c.tag in after_tags), len(tr_pr))
        tr_pr.insert(idx, existing)
    existing.set(qn("w:val"), "true")
    return existing


def repeat_header_row(row: _Row) -> None:
    _get_or_insert_tr_flag(row._tr, "w:tblHeader", _AFTER_TBL_HEADER)


def set_column_widths(table: Table, widths_emu: list[int]) -> None:
    """Set widths on the table grid AND every cell in every column -- both are required
    for Word to honor them; setting only one silently falls back to auto-fit."""
    if len(widths_emu) != len(table.columns):
        raise ValueError(
            f"widths_emu has {len(widths_emu)} entries but table has {len(table.columns)} columns"
        )
    table.autofit = False
    for col, width in zip(table.columns, widths_emu):
        col.width = Emu(width)
        for cell in col.cells:
            cell.width = Emu(width)


def enable_repeat_header(table: Table, header_rows: int = 1) -> None:
    for row in table.rows[:header_rows]:
        repeat_header_row(row)


def prevent_tr_split(tr) -> None:
    _get_or_insert_tr_flag(tr, "w:cantSplit", _AFTER_CANT_SPLIT)


def prevent_row_split(row: _Row) -> None:
    """Set w:cantSplit so this row is never broken across a page boundary mid-row --
    used for panels.py's callout boxes (built as small 2-row tables), where a row
    splitting awkwardly across a page would look broken in a way a real data table's
    row-per-page-split usually doesn't."""
    prevent_tr_split(row._tr)
