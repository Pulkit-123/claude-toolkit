import pytest
from docx import Document
from docx.oxml.ns import qn
from docx.shared import Inches

from dsl import tables


def test_repeat_header_row_sets_tblheader():
    doc = Document()
    table = doc.add_table(rows=2, cols=2)
    tables.repeat_header_row(table.rows[0])
    tr_pr = table.rows[0]._tr.find(qn("w:trPr"))
    tbl_header = tr_pr.find(qn("w:tblHeader"))
    assert tbl_header is not None
    assert tbl_header.get(qn("w:val")) == "true"


def test_repeat_header_row_idempotent():
    doc = Document()
    table = doc.add_table(rows=2, cols=2)
    tables.repeat_header_row(table.rows[0])
    tables.repeat_header_row(table.rows[0])  # must not duplicate the element
    tr_pr = table.rows[0]._tr.find(qn("w:trPr"))
    assert len(tr_pr.findall(qn("w:tblHeader"))) == 1


def test_enable_repeat_header_multiple_rows():
    doc = Document()
    table = doc.add_table(rows=4, cols=2)
    tables.enable_repeat_header(table, header_rows=2)
    for row in table.rows[:2]:
        assert row._tr.find(qn("w:trPr")).find(qn("w:tblHeader")) is not None
    for row in table.rows[2:]:
        tr_pr = row._tr.find(qn("w:trPr"))
        assert tr_pr is None or tr_pr.find(qn("w:tblHeader")) is None


def test_set_column_widths_applies_to_grid_and_cells():
    doc = Document()
    table = doc.add_table(rows=2, cols=3)
    widths = [Inches(1), Inches(2), Inches(1.5)]
    tables.set_column_widths(table, widths)
    for col, expected in zip(table.columns, widths):
        assert col.width == expected
        for cell in col.cells:
            assert cell.width == expected


def test_prevent_row_split_sets_cantsplit():
    doc = Document()
    table = doc.add_table(rows=1, cols=1)
    tables.prevent_row_split(table.rows[0])
    tr_pr = table.rows[0]._tr.find(qn("w:trPr"))
    cant_split = tr_pr.find(qn("w:cantSplit"))
    assert cant_split is not None
    assert cant_split.get(qn("w:val")) == "true"


def test_prevent_row_split_idempotent():
    doc = Document()
    table = doc.add_table(rows=1, cols=1)
    tables.prevent_row_split(table.rows[0])
    tables.prevent_row_split(table.rows[0])
    tr_pr = table.rows[0]._tr.find(qn("w:trPr"))
    assert len(tr_pr.findall(qn("w:cantSplit"))) == 1


def test_set_column_widths_mismatched_length_raises():
    doc = Document()
    table = doc.add_table(rows=2, cols=3)
    with pytest.raises(ValueError):
        tables.set_column_widths(table, [Inches(1), Inches(2)])
