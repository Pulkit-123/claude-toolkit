"""Regression tests: content that must never be dropped or mangled silently, field cached values, page flow and theme colour."""

from pathlib import Path

import pytest
from docx import Document
from docx.oxml.ns import qn

from dsl import content_ir
from dsl.document import DocumentBuilder
from qa.validate import validate_docx

PLAIN = '---\narchetype: consulting_report\ntitle: "X"\ntoc: false\nsummary_mode: none\n---\n<!-- body -->\n\n'


def build(body: str, head: str = PLAIN):
    return content_ir.build_document_from_ir(head + body)


def texts(builder):
    return [p.text for p in builder.document.paragraphs if p.text]


def test_hard_wrapped_lines_keep_their_spaces():
    assert "hello world" in texts(build("hello\nworld\n"))


def test_inline_code_nested_emphasis_entities_and_links_are_kept(tmp_path):
    builder = build("Run `make all` then **see _this_ now** at [the site](https://example.com) &amp; stop.\n")
    paragraph = builder.document.paragraphs[-1]
    full = "".join(t.text for t in paragraph._p.iter(qn("w:t")))
    assert full == "Run make all then see this now at the site & stop."
    assert paragraph._p.find(qn("w:hyperlink")) is not None
    assert validate_docx(str(builder.save(tmp_path / "l.docx"))).ok


def test_bulleted_nested_and_numbered_lists_render_with_restarting_numbers():
    builder = build("- one\n- two\n    - nested\n\n1. a\n2. b\n\ntext\n\n1. c\n")
    styles = {p.text: p.style.name for p in builder.document.paragraphs}
    assert styles["one"] == "List Bullet"
    assert styles["nested"] == "List Bullet 2"
    assert styles["a"] == "List Number"
    num = {p.text: p._p.pPr.numPr.numId.val for p in builder.document.paragraphs if p.text in ("a", "b", "c")}
    assert num["a"] == num["b"] != num["c"]


def test_table_cells_and_panels_keep_formatting_and_references():
    builder = build(
        "| A |\n|---|\n| **x** `y` |\n\n<!-- caption: table id=t1 -->\ncap\n<!-- /caption -->\n\n"
        "<!-- panel: info -->\nSee <!-- ref: t1 --> **now**.\n\n- point\n<!-- /panel -->\n"
    )
    assert builder.document.tables[0].cell(1, 0).text == "x y"
    body = builder.document.tables[1].cell(1, 0)
    assert any("REF t1" in (e.text or "") for e in body._tc.iter(qn("w:instrText")))
    assert any(r.bold and r.text == "now" for r in body.paragraphs[0].runs)
    assert body.paragraphs[1].style.name == "List Bullet"


def test_captions_and_references_carry_real_numbers_without_a_field_update(tmp_path):
    builder = build(
        "See <!-- ref: second --> first.\n\n| A |\n|---|\n| 1 |\n\n<!-- caption: table id=first -->\none\n"
        "<!-- /caption -->\n\n| B |\n|---|\n| 2 |\n\n<!-- caption: table id=second -->\ntwo\n<!-- /caption -->\n"
    )
    out = Document(str(builder.save(tmp_path / "n.docx")))
    assert "See Table 2 first." in [p.text for p in out.paragraphs]
    captions = [p.text for p in out.paragraphs if p.style.name == "Caption"]
    assert captions == ["Table 1: one", "Table 2: two"]
    assert out.settings.element.find(qn("w:updateFields")).get(qn("w:val")) == "false"


@pytest.mark.parametrize("body, message", [
    ("See <!-- ref: nope -->.\n", "nothing has that id"),
    ("| A |\n|---|\n| 1 |\n\n<!-- caption: table id=bad-id -->\nc\n<!-- /caption -->\n", "invalid cross-reference id"),
])
def test_broken_references_are_errors(tmp_path, body, message):
    with pytest.raises(ValueError, match=message):
        build(body).save(tmp_path / "x.docx")


def test_missing_body_marker_is_an_error_not_silent_content_loss():
    head = '---\narchetype: consulting_report\ntitle: "X"\n---\n'
    with pytest.raises(content_ir.ContentIRError, match="body"):
        content_ir.build_document_from_ir(head + "Summary.\n\n## H\n\nBody.\n")


def test_summary_paragraphs_stay_separate_and_in_order_with_other_blocks():
    head = '---\narchetype: consulting_report\ntitle: "X"\ntoc: false\n---\n'
    builder = content_ir.build_document_from_ir(head + "First.\n\n- bullet\n\nSecond.\n\n<!-- body -->\n\n## H\n")
    found = texts(builder)
    start = found.index("Executive Summary")
    assert found[start + 1 : start + 4] == ["First.", "bullet", "Second."]


@pytest.mark.parametrize("archetype", sorted(content_ir.ARCHETYPE_DEFAULTS))
def test_every_archetype_builds_on_its_own_defaults(archetype, tmp_path):
    text = f'---\narchetype: {archetype}\ntitle: "X"\ndate: 2026-01-31\n---\nIntro.\n\n<!-- body -->\n\n## H\n\nB.\n'
    builder = content_ir.build_document_from_ir(text)
    assert validate_docx(str(builder.save(tmp_path / "a.docx"))).ok


def test_memo_body_marker_does_not_split_the_memo():
    builder = content_ir.build_document_from_ir(
        '---\narchetype: decision_memo\ntitle: "X"\n---\nIntro.\n\n<!-- body -->\n\n## H\n'
    )
    assert len(builder.document.sections) == 1


def test_no_blank_page_between_cover_or_toc_and_body():
    builder = build("## H\n")
    breaks = [b for b in builder.document.element.body.iter(qn("w:br")) if b.get(qn("w:type")) == "page"]
    assert breaks == []  # the section break alone starts the body page


def test_reports_get_page_numbers_and_memos_do_not_by_default():
    def footer_fields(builder):
        return [e.text.strip() for e in builder.document.sections[0].footer._element.iter(qn("w:instrText"))]

    assert footer_fields(build("x\n")) == ["PAGE"]
    memo = content_ir.build_document_from_ir('---\narchetype: memo\ntitle: "X"\n---\nBody.\n')
    assert memo.document.sections[0].footer.is_linked_to_previous  # no footer added


def test_a4_page_size_and_unknown_size():
    assert round(DocumentBuilder(page_size="A4").document.sections[0].page_width.mm) == 210
    with pytest.raises(ValueError, match="page_size"):
        DocumentBuilder(page_size="tabloid")


def test_landscape_block_accepts_a_caption():
    builder = build(
        "<!-- landscape -->\n| A |\n|---|\n| 1 |\n\n<!-- caption: table id=w -->\nwide\n<!-- /caption -->\n"
        "<!-- /landscape -->\n"
    )
    assert "Table 1: wide" in texts(builder)


def test_image_path_with_spaces_resolves(tmp_path):
    from PIL import Image

    folder = tmp_path / "my charts"
    folder.mkdir()
    Image.new("RGB", (10, 10), "white").save(folder / "a b.png")
    builder = content_ir.build_document_from_ir(
        PLAIN + "![alt words](<my charts/a b.png>)\n\n<!-- caption: figure -->\nc\n<!-- /caption -->\n",
        base_dir=tmp_path,
    )
    shape = builder.document.inline_shapes[0]
    assert shape._inline.docPr.get("descr") == "alt words"


def test_byte_order_mark_and_crlf_are_accepted():
    text = "﻿" + (PLAIN + "x\n").replace("\n", "\r\n")
    assert "x" in texts(content_ir.build_document_from_ir(text))


def test_exhibit_and_panel_are_kept_with_their_label():
    builder = build("| A |\n|---|\n| 1 |\n\n<!-- caption: table -->\nc\n<!-- /caption -->\n\n"
                    "<!-- panel: info -->\nbody\n<!-- /panel -->\n")
    exhibit, panel = builder.document.tables
    assert all(c.paragraphs[0].paragraph_format.keep_with_next for r in exhibit.rows for c in r.cells)
    assert panel.cell(0, 0).paragraphs[0].paragraph_format.keep_with_next


def test_theme_has_no_colour_or_title_rule():
    styles = DocumentBuilder().document.styles
    for name in ("Title", "Subtitle", "Heading 1", "Heading 4", "Caption"):
        xml = styles[name].element.xml
        assert "w:color " not in xml and "pBdr" not in xml, name


def test_every_fixture_builds(tmp_path):
    fixtures = Path(__file__).parent / "fixtures"
    for md in fixtures.glob("*.md"):
        builder = content_ir.build_document_from_ir(md.read_text(encoding="utf-8"), base_dir=fixtures)
        assert validate_docx(str(builder.save(tmp_path / f"{md.stem}.docx"))).ok, md.name
