from pathlib import Path

import pytest
from dsl import content_ir
from qa.validate import validate_docx

FIXTURE = (Path(__file__).parent / "fixtures" / "consulting_report_example.md").read_text(encoding="utf-8")
STATUS_MEMO_FIXTURE = (Path(__file__).parent / "fixtures" / "status_memo_example.md").read_text(encoding="utf-8")


def test_full_fixture_builds_and_validates(tmp_path):
    builder = content_ir.build_document_from_ir(FIXTURE)
    out = builder.save(tmp_path / "out.docx")
    result = validate_docx(str(out))
    assert result.ok


def test_decision_memo_with_body_marker_builds_without_cover_page(tmp_path):
    builder = content_ir.build_document_from_ir(STATUS_MEMO_FIXTURE)
    out = builder.save(tmp_path / "status_memo.docx")
    result = validate_docx(str(out))
    assert result.ok
    title_paragraphs = [p for p in builder.document.paragraphs if p.style.name == "Title"]
    assert title_paragraphs == []  # decision_memo without memo_to: no cover page


def test_missing_frontmatter_raises():
    with pytest.raises(content_ir.ContentIRError, match="frontmatter"):
        content_ir.build_document_from_ir("# Just a heading\n\nNo frontmatter here.\n")


def test_missing_required_field_raises():
    text = "---\narchetype: consulting_report\n---\nbody\n"
    with pytest.raises(content_ir.ContentIRError, match="title"):
        content_ir.build_document_from_ir(text)


def test_unknown_archetype_raises():
    text = '---\narchetype: not_a_real_archetype\ntitle: "X"\n---\nbody\n'
    with pytest.raises(content_ir.ContentIRError, match="unknown archetype"):
        content_ir.build_document_from_ir(text)


def test_decimal_heading_numbering_raises_not_yet_supported():
    text = '---\narchetype: academic_report\ntitle: "X"\nheading_numbering: decimal\n---\nbody\n'
    with pytest.raises(content_ir.ContentIRError, match="not yet"):
        content_ir.build_document_from_ir(text)


def test_archetype_defaults_applied():
    metadata = content_ir.apply_archetype_defaults({"archetype": "memo", "title": "X"})
    assert metadata["toc"] is False
    assert metadata["summary_mode"] == "none"


def test_archetype_defaults_overridable():
    metadata = content_ir.apply_archetype_defaults({"archetype": "memo", "title": "X", "toc": True})
    assert metadata["toc"] is True


def test_unclosed_panel_raises():
    text = (
        '---\narchetype: consulting_report\ntitle: "X"\ntoc: false\nsummary_mode: none\n---\n'
        "<!-- body -->\n\n## H\n\n<!-- panel: watch_out -->\n\nUnclosed.\n"
    )
    with pytest.raises(content_ir.ContentIRError, match="panel"):
        content_ir.build_document_from_ir(text)


def test_unknown_panel_variant_raises():
    text = (
        '---\narchetype: consulting_report\ntitle: "X"\ntoc: false\nsummary_mode: none\n---\n'
        "<!-- body -->\n\n## H\n\n<!-- panel: not_a_real_variant -->\n\nBody.\n\n<!-- /panel -->\n"
    )
    with pytest.raises(content_ir.ContentIRError, match="unknown panel variant"):
        content_ir.build_document_from_ir(text)


def test_image_without_alt_text_raises():
    text = (
        '---\narchetype: consulting_report\ntitle: "X"\ntoc: false\nsummary_mode: none\n---\n'
        "<!-- body -->\n\n## H\n\n![](img.png)\n\n<!-- caption: figure id=fig_x -->\ncaption\n<!-- /caption -->\n"
    )
    with pytest.raises(content_ir.ContentIRError, match="alt text"):
        content_ir.build_document_from_ir(text)


def test_image_without_caption_raises():
    text = (
        '---\narchetype: consulting_report\ntitle: "X"\ntoc: false\nsummary_mode: none\n---\n'
        "<!-- body -->\n\n## H\n\n![a description](img.png)\n\nNext paragraph, no caption block.\n"
    )
    with pytest.raises(content_ir.ContentIRError, match="no <!-- caption"):
        content_ir.build_document_from_ir(text)


def test_orphaned_caption_directive_raises():
    text = (
        '---\narchetype: consulting_report\ntitle: "X"\ntoc: false\nsummary_mode: none\n---\n'
        "<!-- body -->\n\n## H\n\nA plain paragraph, not a table or image.\n\n"
        "<!-- caption: table id=x -->\ntext\n<!-- /caption -->\n"
    )
    with pytest.raises(content_ir.ContentIRError, match="caption"):
        content_ir.build_document_from_ir(text)


def test_landscape_without_table_raises():
    text = (
        '---\narchetype: consulting_report\ntitle: "X"\ntoc: false\nsummary_mode: none\n---\n'
        "<!-- body -->\n\n## H\n\n<!-- landscape -->\n\nNot a table.\n\n<!-- /landscape -->\n"
    )
    with pytest.raises(content_ir.ContentIRError, match="landscape"):
        content_ir.build_document_from_ir(text)


def test_inline_ref_becomes_live_cross_reference():
    text = (
        '---\narchetype: consulting_report\ntitle: "X"\ntoc: false\nsummary_mode: none\n---\n'
        "<!-- body -->\n\n## H\n\n| A | B |\n|---|---|\n| 1 | 2 |\n\n"
        "<!-- caption: table id=tbl_x track=Table -->\ncap\n<!-- /caption -->\n\n"
        "See <!-- ref: tbl_x --> for details.\n"
    )
    builder = content_ir.build_document_from_ir(text)
    from docx.oxml.ns import qn

    body_paragraphs = builder.document.paragraphs
    ref_paragraph = next(p for p in body_paragraphs if p.text.startswith("See"))
    instr_texts = [el.text for el in ref_paragraph._p.iter(qn("w:instrText"))]
    assert any("REF tbl_x" in (t or "") for t in instr_texts)


def test_bold_and_italic_preserved_in_paragraph():
    text = (
        '---\narchetype: consulting_report\ntitle: "X"\ntoc: false\nsummary_mode: none\n---\n'
        "<!-- body -->\n\n## H\n\nThis has **bold** and _italic_ text.\n"
    )
    builder = content_ir.build_document_from_ir(text)
    target = next(p for p in builder.document.paragraphs if "bold" in p.text)
    bold_runs = [r for r in target.runs if r.bold]
    italic_runs = [r for r in target.runs if r.italic]
    assert any(r.text == "bold" for r in bold_runs)
    assert any(r.text == "italic" for r in italic_runs)


def test_summary_paragraphs_before_body_become_summary_block():
    text = (
        '---\narchetype: consulting_report\ntitle: "X"\ntoc: false\nsummary_mode: executive_summary\n---\n'
        "This is the summary content.\n\n<!-- body -->\n\n## H\n\nBody text.\n"
    )
    builder = content_ir.build_document_from_ir(text)
    headings = [p.text for p in builder.document.paragraphs if p.style.name == "Heading 1"]
    assert "Executive Summary" in headings
    assert any("This is the summary content." in p.text for p in builder.document.paragraphs)


def test_memo_archetype_has_no_cover_page():
    """Regression test:
    every archetype was unconditionally getting add_cover_page(),
    including memos, which never
    have a cover/title page at all."""
    text = (
        '---\narchetype: memo\ntitle: "Status Update"\nmemo_to: "Team"\n'
        'memo_from: "Alex"\nmemo_subject: "Status"\ndate: "2026-01-16"\n---\n## H\n\nBody.\n'
    )
    builder = content_ir.build_document_from_ir(text)
    title_paragraphs = [p for p in builder.document.paragraphs if p.style.name == "Title"]
    assert title_paragraphs == []


def test_decision_memo_without_header_renders_title_as_heading_not_cover():
    text = '---\narchetype: decision_memo\ntitle: "Should We Approve X?"\n---\n## Context\n\nBody.\n'
    builder = content_ir.build_document_from_ir(text)
    title_paragraphs = [p for p in builder.document.paragraphs if p.style.name == "Title"]
    assert title_paragraphs == []
    headings = [p.text for p in builder.document.paragraphs if p.style.name == "Heading 1"]
    assert "Should We Approve X?" in headings


def test_memo_archetype_emits_memo_header_from_frontmatter():
    text = (
        '---\narchetype: memo\ntitle: "X"\nmemo_to: "Team"\nmemo_from: "Alex"\n'
        'memo_subject: "Status"\ndate: "2026-01-15"\n---\n<!-- body -->\n\n## H\n\nBody.\n'
    )
    builder = content_ir.build_document_from_ir(text)
    all_text = "\n".join(p.text for p in builder.document.paragraphs)
    assert "To: Team" in all_text
    assert "From: Alex" in all_text
    assert "Subject: Status" in all_text


def test_relative_image_path_resolves_against_base_dir(tmp_path):
    """Regression test:
    a relative image path in the IR was passed straight to python-docx
    unresolved, so it broke the moment the parser ran from a different cwd than the
    source .md file."""
    assets_dir = tmp_path / "assets"
    assets_dir.mkdir()
    from PIL import Image

    Image.new("RGB", (10, 10), "white").save(assets_dir / "img.png")

    text = (
        '---\narchetype: consulting_report\ntitle: "X"\ntoc: false\nsummary_mode: none\n---\n'
        "<!-- body -->\n\n## H\n\n![a test image](assets/img.png)\n\n"
        "<!-- caption: figure id=fig_x -->\ncap\n<!-- /caption -->\n"
    )
    builder = content_ir.build_document_from_ir(text, base_dir=tmp_path)
    assert len(builder.document.inline_shapes) == 1


def test_relative_image_path_without_base_dir_uses_literal_path():
    text = (
        '---\narchetype: consulting_report\ntitle: "X"\ntoc: false\nsummary_mode: none\n---\n'
        "<!-- body -->\n\n## H\n\n![a test image](does/not/exist.png)\n\n"
        "<!-- caption: figure id=fig_x -->\ncap\n<!-- /caption -->\n"
    )
    with pytest.raises(FileNotFoundError):
        content_ir.build_document_from_ir(text)


def test_uncaptioned_table_falls_back_to_plain_table_block():
    text = (
        '---\narchetype: consulting_report\ntitle: "X"\ntoc: false\nsummary_mode: none\n---\n'
        "<!-- body -->\n\n## H\n\n| A | B |\n|---|---|\n| 1 | 2 |\n\nNext paragraph, no caption.\n"
    )
    builder = content_ir.build_document_from_ir(text)
    assert len(builder.document.tables) == 1
    captions = [p for p in builder.document.paragraphs if p.style.name == "Caption"]
    assert captions == []


def test_inline_raw_html_raises():
    text = (
        '---\narchetype: consulting_report\ntitle: "X"\ntoc: false\nsummary_mode: none\n---\n'
        "<!-- body -->\n\n## H\n\nWater is H<sub>2</sub>O.\n"
    )
    with pytest.raises(content_ir.ContentIRError, match="raw HTML"):
        content_ir.build_document_from_ir(text)


def test_numbered_list_inside_panel_restarts_numbering():
    text = (
        '---\narchetype: consulting_report\ntitle: "X"\ntoc: false\nsummary_mode: none\n---\n'
        "<!-- body -->\n\n## H\n\n1. First\n2. Second\n\n"
        "<!-- panel: rule -->\n1. Panel first\n2. Panel second\n<!-- /panel -->\n"
    )
    builder = content_ir.build_document_from_ir(text)
    body_list_p = next(p for p in builder.document.paragraphs if p.text == "First")
    panel_list_p = next(p for p in builder.document.tables[0].cell(1, 0).paragraphs if p.text == "Panel first")
    body_num_id = body_list_p._p.pPr.numPr.numId.val
    panel_num_id = panel_list_p._p.pPr.numPr.numId.val
    assert panel_num_id != body_num_id


def test_duplicate_body_marker_raises():
    text = (
        '---\narchetype: consulting_report\ntitle: "X"\ntoc: true\nsummary_mode: none\n---\n'
        "<!-- body -->\n\n## H1\n\nText.\n\n<!-- body -->\n\n## H2\n\nMore.\n"
    )
    with pytest.raises(content_ir.ContentIRError, match="duplicate"):
        content_ir.build_document_from_ir(text)


def test_remote_image_url_raises_content_ir_error():
    text = (
        '---\narchetype: consulting_report\ntitle: "X"\ntoc: false\nsummary_mode: none\n---\n'
        "<!-- body -->\n\n## H\n\n![chart](https://example.com/chart.png)\n\n"
        "<!-- caption: figure id=fig_remote -->\nRemote chart.\n<!-- /caption -->\n"
    )
    with pytest.raises(content_ir.ContentIRError, match="remote image"):
        content_ir.build_document_from_ir(text)


def test_image_inside_heading_raises():
    text = (
        '---\narchetype: consulting_report\ntitle: "X"\ntoc: false\nsummary_mode: none\n---\n'
        "<!-- body -->\n\n# ![alt](img.png) Heading\n\nBody.\n"
    )
    with pytest.raises(content_ir.ContentIRError, match="image"):
        content_ir.build_document_from_ir(text)


def test_equations_inline_display_and_unsupported_error(tmp_path):
    from dsl.equations import MATH_NS

    text = (
        '---\narchetype: memo\ntitle: "Math"\n---\n'
        "Inline $\\alpha + x_i^2$ and $10 to $20.\n\n"
        "$$\\frac{\\sum_{i=1}^{n} \\sqrt{x_i}}{n}$$\n"
    )
    builder = content_ir.build_document_from_ir(text)
    out = builder.save(tmp_path / "eq.docx")
    assert validate_docx(str(out)).ok
    omaths = list(builder.document.element.body.iter(f"{{{MATH_NS}}}oMath"))
    assert len(omaths) == 2
    assert any(p.text and "$10 to $20" in p.text for p in builder.document.paragraphs)

    bad = '---\narchetype: memo\ntitle: "Bad"\n---\n$\\unknowncmd{x}$\n'
    with pytest.raises(content_ir.ContentIRError, match="unsupported LaTeX command"):
        content_ir.build_document_from_ir(bad)


def test_footnotes_and_comments_build_and_validate(tmp_path):
    import zipfile

    text = (
        '---\narchetype: memo\ntitle: "Notes"\n---\n'
        'Claim<!-- footnote: Source A, p. 4. --> with note<!-- comment: author="PA" Verify. -->.\n'
    )
    builder = content_ir.build_document_from_ir(text)
    out = builder.save(tmp_path / "notes.docx")
    assert validate_docx(str(out)).ok
    with zipfile.ZipFile(out) as zf:
        names = set(zf.namelist())
        assert "word/footnotes.xml" in names
        assert "word/comments.xml" in names
        assert b"Source A, p. 4." in zf.read("word/footnotes.xml")
        assert b"Verify." in zf.read("word/comments.xml")


def test_ordinary_html_comments_are_ignored(tmp_path):
    text = (
        '---\narchetype: memo\ntitle: "Comments"\n---\n'
        "<!-- TODO check numbers -->\n\n"
        "Paragraph with <!-- inline note to self --> text.\n"
    )
    builder = content_ir.build_document_from_ir(text)
    out = builder.save(tmp_path / "html_comments.docx")
    assert validate_docx(str(out)).ok
    all_text = "\n".join(p.text for p in builder.document.paragraphs)
    assert "TODO" not in all_text
    assert "inline note to self" not in all_text
    assert "Paragraph with  text." in all_text or "Paragraph with text." in all_text


@pytest.mark.parametrize(
    "bad_body",
    [
        "<!-- /body -->\n\nText.\n",
        "<!-- BODY -->\n\nText.\n",
        "<!-- panle: rule -->\n\nText.\n\n<!-- /panel -->\n",
        "Text <!-- body --> inline.\n",
        "<!-- ref: tbl_x -->\n",
    ],
)
def test_mistyped_or_misplaced_known_directives_still_raise(bad_body):
    text = f'---\narchetype: memo\ntitle: "Bad"\n---\n{bad_body}'
    with pytest.raises(content_ir.ContentIRError):
        content_ir.build_document_from_ir(text)


def test_frontmatter_body_settings_reach_the_document(tmp_path):
    from docx.shared import Pt

    text = FIXTURE.replace("\n", "\nbody_font: Arial\nbody_size: 10\nline_spacing: 1.5\n", 1)  # after the opening ---
    builder = content_ir.build_document_from_ir(text)
    assert builder.body_font == "Arial"
    assert builder.document.styles["Normal"].font.size == Pt(10)
    assert builder.document.styles["Normal"].paragraph_format.line_spacing == 1.5
    out = builder.save(tmp_path / "arial.docx")
    assert validate_docx(str(out)).ok
