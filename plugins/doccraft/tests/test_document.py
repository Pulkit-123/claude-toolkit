import pytest
from docx.enum.section import WD_ORIENT
from docx.oxml.ns import qn
from dsl.document import DocumentBuilder
from qa.validate import validate_docx


def test_empty_document_still_saves_and_validates(tmp_path):
    doc = DocumentBuilder()
    out = doc.save(tmp_path / "empty.docx")
    result = validate_docx(str(out))
    assert result.ok


def test_cover_page_sets_different_first_page(tmp_path):
    doc = DocumentBuilder()
    doc.add_cover_page("My Report", subtitle="A subtitle", author="A", date="2026")
    assert doc._front_matter_section.different_first_page_header_footer is True


def test_cover_page_title_uses_title_style():
    doc = DocumentBuilder()
    doc.add_cover_page("My Report")
    title_paragraphs = [p for p in doc.document.paragraphs if p.style.name == "Title"]
    assert len(title_paragraphs) == 1
    assert title_paragraphs[0].text == "My Report"


def test_toc_adds_heading_and_field():
    doc = DocumentBuilder()
    doc.add_toc()
    headings = [p for p in doc.document.paragraphs if p.style.name == "Heading 1"]
    assert any(h.text == "Table of Contents" for h in headings)
    toc_paragraph = doc.document.paragraphs[-2]  # heading, toc-field-paragraph, page break
    instr_texts = [el.text for el in toc_paragraph._p.iter(qn("w:instrText"))]
    assert any("TOC" in (t or "") for t in instr_texts)


def test_summary_block_rejects_invalid_mode():
    doc = DocumentBuilder()
    with pytest.raises(ValueError):
        doc.add_summary_block("text", mode="not_a_real_mode")


def test_summary_block_abstract_vs_executive_summary_headings():
    doc = DocumentBuilder()
    doc.add_summary_block("summary text", mode="abstract")
    doc2 = DocumentBuilder()
    doc2.add_summary_block("summary text", mode="executive_summary")
    assert any(p.text == "Abstract" for p in doc.document.paragraphs)
    assert any(p.text == "Executive Summary" for p in doc2.document.paragraphs)


def test_memo_header_fields_present():
    doc = DocumentBuilder()
    doc.add_memo_header(to="Team", from_="Sender", date="2026-09-15", subject="Status")
    all_text = "\n".join(p.text for p in doc.document.paragraphs)
    assert "To: Team" in all_text
    assert "From: Sender" in all_text
    assert "Date: 2026-09-15" in all_text
    assert "Subject: Status" in all_text


def test_start_body_section_sets_roman_front_matter_and_arabic_restart():
    doc = DocumentBuilder()
    doc.start_body_section()
    front_pg = doc._front_matter_section._sectPr.find(qn("w:pgNumType"))
    body_pg = doc._body_section._sectPr.find(qn("w:pgNumType"))
    assert front_pg.get(qn("w:fmt")) == "lowerRoman"
    assert body_pg.get(qn("w:fmt")) == "decimal"
    assert body_pg.get(qn("w:start")) == "1"


def test_start_body_section_does_not_inherit_cover_pages_titlepg():
    """Regression test for a real bug found via the landscape-header stress test
    (2026-09-16): the cover page's different_first_page_header_footer=True leaked into
    the body section via add_section()'s clone-the-trailing-sectPr behavior, causing
    the running header to render blank on every page after the cover, not just the
    landscape one."""
    doc = DocumentBuilder()
    doc.add_cover_page("Title")
    assert doc._front_matter_section.different_first_page_header_footer is True
    doc.start_body_section()
    assert doc._body_section.different_first_page_header_footer is False


def test_landscape_table_does_not_reset_page_numbering():
    doc = DocumentBuilder()
    doc.add_cover_page("Title")
    doc.start_body_section()
    doc.add_landscape_table([["a", "b"], ["c", "d"]])
    for section in doc.document.sections[2:]:  # landscape + post-landscape sections
        pg_num_type = section._sectPr.find(qn("w:pgNumType"))
        assert pg_num_type is None or qn("w:start") not in pg_num_type.attrib


def test_landscape_table_section_does_not_inherit_titlepg():
    doc = DocumentBuilder()
    doc.add_cover_page("Title")
    doc.start_body_section()
    doc.add_landscape_table([["a", "b"], ["c", "d"]])
    for section in doc.document.sections[1:]:  # [0] is the cover section -- titlePg=True there is correct
        assert section.different_first_page_header_footer is False


def test_table_block_bolds_header_row_only():
    doc = DocumentBuilder()
    table = doc.add_table_block([["H1", "H2"], ["a", "b"]])
    assert table.cell(0, 0).paragraphs[0].runs[0].bold is True
    assert table.cell(1, 0).paragraphs[0].runs[0].bold in (None, False)


def test_table_block_single_row_header_only():
    doc = DocumentBuilder()
    table = doc.add_table_block([["Only", "Header"]])
    assert len(table.rows) == 1


def test_table_block_ragged_rows_raise_clear_error():
    doc = DocumentBuilder()
    with pytest.raises(ValueError, match="ragged"):
        doc.add_table_block([["a", "b", "c"], ["d", "e"]])


def test_table_block_empty_rows_list_raises():
    doc = DocumentBuilder()
    with pytest.raises(ValueError):
        doc.add_table_block([])


def test_table_block_col_width_mismatch_propagates_clear_error():
    doc = DocumentBuilder()
    with pytest.raises(ValueError):
        doc.add_table_block([["a", "b", "c"]], col_widths_in=[1.0, 2.0])


def test_exhibit_caption_has_no_duplicate_numbering():
    """Regression test for the double-numbering bug found via visual QA
    (demo/build_demo.py, 2026-09-15): the caption text must not contain the SEQ
    number written out twice (once by hand, once by the field)."""
    doc = DocumentBuilder()
    doc.add_exhibit(lambda: doc.add_paragraph("content"), "A description.", track="Table")
    caption_paragraphs = [p for p in doc.document.paragraphs if p.style.name == "Caption"]
    assert len(caption_paragraphs) == 1
    text = caption_paragraphs[0].text
    assert text.count("1") <= 1  # SEQ field displays as literal "1" in un-rendered XML text extraction... see below
    assert text.startswith("Table ")
    assert ": A description." in text


def test_exhibit_bookmark_wraps_only_label_not_full_caption():
    """Regression test for the cross-reference bug found via visual QA: REF must
    resolve to 'Table 1', not the entire caption sentence."""
    doc = DocumentBuilder()
    doc.add_exhibit(
        lambda: doc.add_paragraph("content"),
        "A long descriptive sentence that must not leak into the bookmark.",
        track="Table",
        bookmark_name="tbl_test",
    )
    caption_paragraphs = [p for p in doc.document.paragraphs if p.style.name == "Caption"]
    p = caption_paragraphs[0]
    children = list(p._p)
    start_idx = next(i for i, c in enumerate(children) if c.tag == qn("w:bookmarkStart"))
    end_idx = next(i for i, c in enumerate(children) if c.tag == qn("w:bookmarkEnd"))
    bookmarked_runs = [c for c in children[start_idx + 1 : end_idx] if c.tag == qn("w:r")]
    bookmarked_text = "".join(
        (t.text or "") for run in bookmarked_runs for t in run.iter(qn("w:t"))
    )
    assert "long descriptive sentence" not in bookmarked_text


def test_add_cross_reference_targets_given_bookmark():
    doc = DocumentBuilder()
    p = doc.add_paragraph("see ")
    doc.add_cross_reference(p, "some_bookmark")
    instr_texts = [el.text for el in p._p.iter(qn("w:instrText"))]
    assert any("REF some_bookmark" in (t or "") for t in instr_texts)


def test_add_figure_shrinks_oversized_image_to_printable_width(tmp_path):
    """Regression test for a real bug found via the document-types battery
    (2026-09-16): an unconstrained image ran off the right margin because its native
    pixel size, with no width_in given, was never checked against the page's
    printable width."""
    from PIL import Image as PILImage

    oversized = tmp_path / "big.png"
    PILImage.new("RGB", (3000, 1000), "white").save(oversized)

    doc = DocumentBuilder()
    doc.add_figure(str(oversized), "An oversized test image.")
    section = doc.document.sections[-1]
    printable_width = section.page_width - section.left_margin - section.right_margin

    shape = doc.document.inline_shapes[0]
    assert shape.width <= printable_width
    # aspect ratio preserved (3:1 source -> allow small rounding slack)
    assert abs((shape.width / shape.height) - 3.0) < 0.05


def test_add_figure_does_not_enlarge_small_image(tmp_path):
    from PIL import Image as PILImage

    small = tmp_path / "small.png"
    PILImage.new("RGB", (100, 50), "white").save(small)

    doc = DocumentBuilder()
    doc.add_figure(str(small), "A small test image.")
    shape = doc.document.inline_shapes[0]
    section = doc.document.sections[-1]
    printable_width = section.page_width - section.left_margin - section.right_margin
    assert shape.width < printable_width


def test_add_landscape_table_creates_landscape_section():
    doc = DocumentBuilder()
    doc.add_landscape_table([["a", "b"], ["c", "d"]])
    orientations = [s.orientation for s in doc.document.sections]
    assert WD_ORIENT.LANDSCAPE in orientations


def test_add_landscape_table_reverts_to_portrait_afterward():
    doc = DocumentBuilder()
    doc.add_landscape_table([["a", "b"], ["c", "d"]])
    assert doc.document.sections[-1].orientation == WD_ORIENT.PORTRAIT


def test_add_landscape_table_content_lands_in_the_landscape_section_not_after_it():
    """Regression test for the blank-landscape-page bug found via visual QA
    (demo/build_demo.py, 2026-09-15): the table must be a body element that falls
    structurally BEFORE the landscape-orientation sectPr marker that closes its
    section -- in OOXML, an embedded sectPr describes the section ENDING at that
    point, not the one that follows (a real gotcha, confirmed by dumping the actual
    body structure during debugging: content sits between one sectPr-marker and the
    next, and belongs to whichever marker comes AFTER it, not before)."""
    from docx.oxml.ns import qn

    doc = DocumentBuilder()
    doc.add_paragraph("before")
    table = doc.add_landscape_table([["a", "b"], ["c", "d"]])
    doc.add_paragraph("after")

    body_children = list(doc.document.element.body)
    table_idx = body_children.index(table._tbl)

    next_sectPr_orientation = None
    for child in body_children[table_idx + 1 :]:
        sect_pr = child.find(f"{qn('w:pPr')}/{qn('w:sectPr')}") if child.tag == qn("w:p") else None
        if sect_pr is not None:
            orient_el = sect_pr.find(qn("w:pgSz"))
            next_sectPr_orientation = orient_el.get(qn("w:orient")) if orient_el is not None else None
            break

    assert next_sectPr_orientation == "landscape"


def test_running_header_footer_sets_page_field_in_footer():
    doc = DocumentBuilder()
    doc.set_running_header_footer(title="My Doc")
    footer_p = doc._front_matter_section.footer.paragraphs[0]
    instr_texts = [el.text for el in footer_p._p.iter(qn("w:instrText"))]
    assert any("PAGE" in (t or "") for t in instr_texts)


def test_save_sets_update_fields_fallback_only_when_a_toc_needs_it(tmp_path):
    """updateFields makes Word prompt the reader, so it is set only for documents with a
    table of contents; every other field carries a correct cached value."""
    from docx import Document

    plain = DocumentBuilder()
    plain.add_paragraph("content")
    with_toc = DocumentBuilder()
    with_toc.add_toc()
    for name, doc, expected in (("plain", plain, "false"), ("toc", with_toc, "true")):
        out = doc.save(tmp_path / f"{name}.docx")
        el = Document(str(out)).settings.element.find(qn("w:updateFields"))
        assert el is not None and el.get(qn("w:val")) == expected


def test_save_creates_parent_directories(tmp_path):
    doc = DocumentBuilder()
    nested = tmp_path / "a" / "b" / "c" / "out.docx"
    out = doc.save(nested)
    assert out.exists()


def test_add_list_of_figures_adds_heading_and_field():
    doc = DocumentBuilder()
    doc.add_list_of("Figure")
    headings = [p.text for p in doc.document.paragraphs if p.style.name == "Heading 1"]
    assert "List of Figures" in headings
    field_paragraph = doc.document.paragraphs[-2]  # last is the page-break paragraph
    instr_texts = [el.text for el in field_paragraph._p.iter(qn("w:instrText"))]
    assert any('TOC \\c "Figure"' in (t or "") for t in instr_texts)


def test_document_control_block_builds_table_from_entries():
    doc = DocumentBuilder()
    table = doc.add_document_control_block(
        [{"Version": "1.0", "Date": "2026-09-16", "Author": "PA", "Summary": "Initial draft"}]
    )
    assert table.cell(0, 0).paragraphs[0].runs[0].text == "Version"
    assert table.cell(1, 0).paragraphs[0].runs[0].text == "1.0"
    assert any(p.text == "Document Revisions" for p in doc.document.paragraphs)


def test_approval_block_leaves_signature_blank_by_default():
    doc = DocumentBuilder()
    table = doc.add_approval_block([{"Name": "A. Author", "Role": "Engagement Lead"}])
    assert table.cell(1, 0).paragraphs[0].runs[0].text == "A. Author"
    assert table.cell(1, 2).paragraphs[0].runs == []  # Signature cell left blank


def test_unicode_and_emoji_content_survives_save_and_validate(tmp_path):
    doc = DocumentBuilder()
    doc.add_heading("Ünïcödé Hëadîng — 日本語 — 🎉", level=1)
    doc.add_paragraph("Body with emoji 🚀 and accents café, naïve, façade.")
    out = doc.save(tmp_path / "unicode.docx")
    result = validate_docx(str(out))
    assert result.ok

    from docx import Document

    reopened = Document(str(out))
    assert "🎉" in reopened.paragraphs[0].text
    assert "🚀" in reopened.paragraphs[1].text


def test_running_header_without_title_has_no_leading_separator():
    doc = DocumentBuilder()
    doc.set_running_header_footer(title="", category_label="Confidential")
    assert doc._front_matter_section.header.paragraphs[0].text == "Confidential"


def test_caption_size_default_and_override():
    from docx.shared import Pt

    default = DocumentBuilder()
    assert default.document.styles["Caption"].font.size == Pt(11)
    custom = DocumentBuilder(caption_size_pt=9)
    assert custom.document.styles["Caption"].font.size == Pt(9)
    with pytest.raises(ValueError):
        DocumentBuilder(caption_size_pt=2)


def test_ending_with_landscape_table_drops_empty_portrait_section(tmp_path):
    doc_end = DocumentBuilder()
    doc_end.add_landscape_table([["a", "b"], ["c", "d"]])
    out = doc_end.save(tmp_path / "end_land.docx")
    assert validate_docx(str(out)).ok
    assert doc_end.document.sections[-1].orientation == WD_ORIENT.LANDSCAPE

    doc_more = DocumentBuilder()
    doc_more.add_landscape_table([["a", "b"], ["c", "d"]])
    doc_more.add_paragraph("back in portrait")
    doc_more.save(tmp_path / "more_port.docx")
    assert doc_more.document.sections[-1].orientation == WD_ORIENT.PORTRAIT


def _comment_anchored_elements(paragraph) -> list:
    children = list(paragraph._p)
    start_idx = next(i for i, c in enumerate(children) if c.tag == qn("w:commentRangeStart"))
    end_idx = next(i for i, c in enumerate(children) if c.tag == qn("w:commentRangeEnd"))
    return children[start_idx + 1 : end_idx]


def test_comment_after_equation_anchors_to_omath(tmp_path):
    from dsl.equations import MATH_NS

    doc = DocumentBuilder()
    p = doc.add_rich_paragraph([{"text": "Before "}, {"equation": "x^2"}, {"comment": "check eq"}])
    anchored = _comment_anchored_elements(p)
    assert len(anchored) == 1
    assert anchored[0].tag == f"{{{MATH_NS}}}oMath"
    assert validate_docx(str(doc.save(tmp_path / "eq_comment.docx"))).ok


def test_comment_after_hyperlink_anchors_to_hyperlink(tmp_path):
    doc = DocumentBuilder()
    p = doc.add_rich_paragraph([
        {"text": "See "},
        {"text": "site", "link": "https://example.com"},
        {"comment": "check link"},
    ])
    anchored = _comment_anchored_elements(p)
    assert len(anchored) == 1
    assert anchored[0].tag == qn("w:hyperlink")
    assert validate_docx(str(doc.save(tmp_path / "link_comment.docx"))).ok


def test_comment_after_footnote_anchors_to_preceding_run_not_footnote_ref(tmp_path):
    doc = DocumentBuilder()
    p = doc.add_rich_paragraph([
        {"text": "Claim"},
        {"footnote": "Source A."},
        {"comment": "check claim"},
    ])
    anchored = _comment_anchored_elements(p)
    assert len(anchored) == 1
    assert anchored[0].tag == qn("w:r")
    assert anchored[0].find(qn("w:footnoteReference")) is None
    assert "".join(t.text or "" for t in anchored[0].iter(qn("w:t"))) == "Claim"
    assert validate_docx(str(doc.save(tmp_path / "fn_comment.docx"))).ok


def test_body_settings_default_leaves_house_style_unchanged():
    from docx.shared import Pt

    default = DocumentBuilder()
    normal = default.document.styles["Normal"]
    assert default.body_font == "Times New Roman"
    assert normal.font.name == "Times New Roman"
    assert normal.font.size == Pt(11)
    assert normal.paragraph_format.line_spacing == 1.15


def test_body_settings_apply_to_styles_and_drop_theme_font_refs():
    from docx.shared import Pt

    doc = DocumentBuilder(body_font="Arial", body_size_pt=12, line_spacing=2.0)
    assert doc.body_font == "Arial"
    normal = doc.document.styles["Normal"]
    assert normal.font.name == "Arial"
    assert normal.font.size == Pt(12)
    assert normal.paragraph_format.line_spacing == 2.0
    for name in ("Heading 1", "Title", "Caption"):
        rfonts = doc.document.styles[name].element.rPr.rFonts
        assert rfonts.get(qn("w:ascii")) == "Arial"
        assert rfonts.get(qn("w:asciiTheme")) is None
    # caption keeps its own default unless caption_size is set
    assert doc.document.styles["Caption"].font.size == Pt(11)


@pytest.mark.parametrize("kwargs", [
    {"body_size_pt": 5}, {"body_size_pt": 25},
    {"line_spacing": 0.9}, {"line_spacing": 3.5},
    {"body_font": ""}, {"body_font": 11},
])
def test_body_settings_reject_out_of_range(kwargs):
    with pytest.raises(ValueError):
        DocumentBuilder(**kwargs)
