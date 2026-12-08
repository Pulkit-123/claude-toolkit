from docx import Document
from docx.enum.section import WD_ORIENT
from docx.oxml.ns import qn
from docx.shared import Inches

from dsl import sections


def test_set_page_number_format_sets_fmt():
    doc = Document()
    sections.set_page_number_format(doc.sections[0], fmt="lowerRoman")
    pg_num_type = doc.sections[0]._sectPr.find(qn("w:pgNumType"))
    assert pg_num_type is not None
    assert pg_num_type.get(qn("w:fmt")) == "lowerRoman"


def test_set_page_number_format_with_start():
    doc = Document()
    sections.set_page_number_format(doc.sections[0], fmt="decimal", start=1)
    pg_num_type = doc.sections[0]._sectPr.find(qn("w:pgNumType"))
    assert pg_num_type.get(qn("w:start")) == "1"


def test_set_page_number_format_clears_start_when_omitted_on_second_call():
    doc = Document()
    section = doc.sections[0]
    sections.set_page_number_format(section, fmt="decimal", start=1)
    sections.set_page_number_format(section, fmt="decimal")  # start not re-specified
    pg_num_type = section._sectPr.find(qn("w:pgNumType"))
    assert qn("w:start") not in pg_num_type.attrib


def test_set_different_first_page():
    doc = Document()
    section = doc.sections[0]
    sections.set_different_first_page(section, True)
    assert section.different_first_page_header_footer is True
    sections.set_different_first_page(section, False)
    assert section.different_first_page_header_footer is False


def test_reset_non_inheritable_section_properties_clears_titlepg_and_start_but_keeps_fmt():
    doc = Document()
    section = doc.sections[0]
    sections.set_different_first_page(section, True)
    sections.set_page_number_format(section, fmt="lowerRoman", start=5)

    sections.reset_non_inheritable_section_properties(section)

    assert section.different_first_page_header_footer is False
    pg_num_type = section._sectPr.find(qn("w:pgNumType"))
    assert qn("w:start") not in pg_num_type.attrib
    assert pg_num_type.get(qn("w:fmt")) == "lowerRoman"  # fmt is deliberately kept


def test_reset_non_inheritable_section_properties_strips_decorative_elements():
    from docx.oxml import OxmlElement

    doc = Document()
    section = doc.sections[0]
    for tag in ("w:vAlign", "w:pgBorders", "w:lnNumType"):
        section._sectPr.append(OxmlElement(tag))

    sections.reset_non_inheritable_section_properties(section)

    for tag in ("w:vAlign", "w:pgBorders", "w:lnNumType"):
        assert section._sectPr.find(qn(tag)) is None


def test_open_section_clears_inherited_pgnumtype_start():
    """Regression test:
    add_section() clones w:pgNumType/@start from the previous trailing
    sectPr, so every section opened after the body section's deliberate restart
    silently restarted numbering back to 1 too, instead of continuing to count."""
    doc = Document()
    body_section = doc.sections[0]
    sections.set_page_number_format(body_section, fmt="decimal", start=1)

    from docx.enum.section import WD_ORIENT

    landscape_section = sections.open_section(
        doc, orientation=WD_ORIENT.LANDSCAPE, page_width=Inches(11), page_height=Inches(8.5)
    )
    pg_num_type = landscape_section._sectPr.find(qn("w:pgNumType"))
    assert pg_num_type is None or qn("w:start") not in pg_num_type.attrib


def test_insert_landscape_section_swaps_dimensions_and_returns_to_portrait():
    doc = Document()
    original_w, original_h = doc.sections[0].page_width, doc.sections[0].page_height

    landscape = sections.insert_landscape_section(
        doc, page_width=original_h, page_height=original_w
    )
    assert landscape.orientation == WD_ORIENT.LANDSCAPE
    assert landscape.page_width == original_h
    assert landscape.page_height == original_w

    # a portrait-restoring section should have been appended after it
    assert len(doc.sections) == 3  # original + landscape + restored portrait
    restored = doc.sections[-1]
    assert restored.orientation == WD_ORIENT.PORTRAIT
    assert restored.page_width == original_w
    assert restored.page_height == original_h


def test_insert_landscape_section_no_return_leaves_two_sections():
    doc = Document()
    original_w, original_h = doc.sections[0].page_width, doc.sections[0].page_height
    sections.insert_landscape_section(
        doc, page_width=original_h, page_height=original_w, return_to_portrait=False
    )
    assert len(doc.sections) == 2
