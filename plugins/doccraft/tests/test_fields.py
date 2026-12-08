from docx import Document
from docx.oxml.ns import qn

from dsl import fields


def _field_instr_texts(paragraph):
    return [
        el.text
        for el in paragraph._p.iter(qn("w:instrText"))
    ]


def test_toc_field_has_correct_instruction():
    doc = Document()
    p = doc.add_paragraph()
    fields.add_toc_field(p, levels="1-4")
    instr = _field_instr_texts(p)
    assert len(instr) == 1
    assert 'TOC \\o "1-4" \\h \\z \\u' in instr[0]


def test_toc_field_has_dirty_flag_on_begin():
    doc = Document()
    p = doc.add_paragraph()
    fields.add_toc_field(p)
    begin = p._p.find(f".//{qn('w:fldChar')}[@{qn('w:fldCharType')}='begin']")
    assert begin is not None
    assert begin.get(qn("w:dirty")) == "true"


def test_page_field_structure():
    doc = Document()
    p = doc.add_paragraph()
    fields.add_page_field(p)
    instr = _field_instr_texts(p)
    assert instr == [" PAGE "]


def test_page_of_pages_produces_page_and_numpages_fields():
    doc = Document()
    p = doc.add_paragraph()
    fields.add_page_of_pages(p)
    instr = _field_instr_texts(p)
    assert instr == [" PAGE ", " NUMPAGES "]
    assert p.text.startswith("Page ")
    assert " of " in p.text


def test_list_of_seq_field_uses_c_switch():
    doc = Document()
    p = doc.add_paragraph()
    fields.add_list_of_seq_field(p, "Figure")
    instr = _field_instr_texts(p)
    assert instr == [' TOC \\c "Figure" ']


def test_seq_field_uses_given_name_and_format():
    doc = Document()
    p = doc.add_paragraph()
    fields.add_seq_field(p, "Exhibit")
    instr = _field_instr_texts(p)
    assert instr == [" SEQ Exhibit \\* ARABIC "]


def test_ref_field_default_hyperlink_switch():
    doc = Document()
    p = doc.add_paragraph()
    fields.add_ref_field(p, "my_bookmark")
    instr = _field_instr_texts(p)
    assert instr == [" REF my_bookmark \\h "]


def test_ref_field_without_hyperlink():
    doc = Document()
    p = doc.add_paragraph()
    fields.add_ref_field(p, "my_bookmark", hyperlink=False)
    instr = _field_instr_texts(p)
    assert instr == [" REF my_bookmark "]


def test_next_bookmark_id_empty_document_returns_zero():
    doc = Document()
    assert fields.next_bookmark_id(doc) == 0


def test_next_bookmark_id_increments_past_existing():
    doc = Document()
    p1 = doc.add_paragraph("one")
    fields.add_bookmark(p1, "bm_a", 5)
    p2 = doc.add_paragraph("two")
    fields.add_bookmark(p2, "bm_b", 12)
    assert fields.next_bookmark_id(doc) == 13


def test_add_bookmark_wraps_whole_paragraph():
    doc = Document()
    p = doc.add_paragraph("hello world")
    fields.add_bookmark(p, "greeting", 0)
    starts = p._p.findall(qn("w:bookmarkStart"))
    ends = p._p.findall(qn("w:bookmarkEnd"))
    assert len(starts) == 1 and len(ends) == 1
    assert starts[0].get(qn("w:name")) == "greeting"


def test_add_bookmark_around_new_content_excludes_earlier_and_later_text():
    doc = Document()
    p = doc.add_paragraph("prefix ")
    since = len(p._p)
    p.add_run("LABEL")
    fields.add_bookmark_around_new_content(p, "label_only", 0, since)
    p.add_run(" suffix")

    children = list(p._p)
    start_idx = next(i for i, c in enumerate(children) if c.tag == qn("w:bookmarkStart"))
    end_idx = next(i for i, c in enumerate(children) if c.tag == qn("w:bookmarkEnd"))
    assert start_idx < end_idx
    # exactly one run element (LABEL) sits strictly between start and end
    between = [c for c in children[start_idx + 1 : end_idx] if c.tag == qn("w:r")]
    assert len(between) == 1
    assert between[0].find(f".//{qn('w:t')}").text == "LABEL"


def test_set_update_fields_on_open_sets_and_unsets():
    doc = Document()
    fields.set_update_fields_on_open(doc, True)
    el = doc.settings.element.find(qn("w:updateFields"))
    assert el.get(qn("w:val")) == "true"

    fields.set_update_fields_on_open(doc, False)
    el = doc.settings.element.find(qn("w:updateFields"))
    assert el.get(qn("w:val")) == "false"


def test_illegal_xml_control_char_fails_loudly_not_silently():
    """Raw control characters are a silent-corruption risk in OOXML. Confirms python-docx actually fails fast instead --
    a real finding worth locking in as a regression test, not just a doc note."""
    doc = Document()
    import pytest

    with pytest.raises(ValueError):
        doc.add_paragraph("bad: " + chr(0x08))
