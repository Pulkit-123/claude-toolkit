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


def repeat_header_row(row: _Row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    existing = tr_pr.find(qn("w:tblHeader"))
    if existing is None:
        existing = OxmlElement("w:tblHeader")
        tr_pr.append(existing)
    existing.set(qn("w:val"), "true")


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


def prevent_row_split(row: _Row) -> None:
    """Set w:cantSplit so this row is never broken across a page boundary mid-row --
    used for panels.py's callout boxes (built as small 2-row tables), where a row
    splitting awkwardly across a page would look broken in a way a real data table's
    row-per-page-split usually doesn't."""
    tr_pr = row._tr.get_or_add_trPr()
    existing = tr_pr.find(qn("w:cantSplit"))
    if existing is None:
        existing = OxmlElement("w:cantSplit")
        tr_pr.append(existing)
    existing.set(qn("w:val"), "true")
