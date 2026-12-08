import pytest
from docx import Document

from dsl import panels


def test_add_panel_rows_have_cantsplit():
    from docx.oxml.ns import qn

    doc = Document()
    table = panels.add_panel(doc, "Watch Out", "body")
    for row in table.rows:
        tr_pr = row._tr.find(qn("w:trPr"))
        assert tr_pr is not None and tr_pr.find(qn("w:cantSplit")) is not None


def test_add_panel_creates_two_row_one_col_table():
    doc = Document()
    table = panels.add_panel(doc, "Watch Out", "Something to be careful about.")
    assert len(table.rows) == 2
    assert len(table.columns) == 1
    assert table.style.name == "Table Grid"


def test_add_panel_header_is_bold_and_uppercased():
    doc = Document()
    table = panels.add_panel(doc, "watch out", "body")
    header_run = table.cell(0, 0).paragraphs[0].runs[0]
    assert header_run.text == "WATCH OUT"
    assert header_run.bold is True


def test_add_panel_body_multiple_lines():
    doc = Document()
    table = panels.add_panel(doc, "Rule", ["First point.", "Second point."])
    body_cell = table.cell(1, 0)
    assert len(body_cell.paragraphs) == 2
    assert body_cell.paragraphs[0].text == "First point."
    assert body_cell.paragraphs[1].text == "Second point."


def test_add_panel_empty_body_list_produces_one_empty_paragraph():
    doc = Document()
    table = panels.add_panel(doc, "Info", [])
    body_cell = table.cell(1, 0)
    assert len(body_cell.paragraphs) == 1
    assert body_cell.paragraphs[0].text == ""


def test_add_variant_panel_rejects_unknown_variant():
    doc = Document()
    with pytest.raises(ValueError):
        panels.add_variant_panel(doc, "not_a_real_variant", "body")


def test_add_variant_panel_uses_custom_label_when_given():
    doc = Document()
    table = panels.add_variant_panel(doc, "info", "body", custom_label="Heads Up")
    assert table.cell(0, 0).paragraphs[0].runs[0].text == "HEADS UP"
