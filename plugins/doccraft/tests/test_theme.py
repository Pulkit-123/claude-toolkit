import pytest

from dsl import theme


def test_load_default_theme():
    t = theme.load_theme("default")
    assert "Normal" in t.paragraph_styles
    assert "Heading 1" in t.paragraph_styles
    assert "Table Grid" in t.table_styles


def test_load_unknown_theme_raises():
    with pytest.raises(FileNotFoundError):
        theme.load_theme("does_not_exist_theme")


def test_require_style_passes_for_known_style():
    t = theme.load_theme("default")
    t.require_style("Normal", kind="paragraph")  # must not raise


def test_require_style_raises_for_unknown_style_with_helpful_message():
    t = theme.load_theme("default")
    with pytest.raises(ValueError) as exc_info:
        t.require_style("TotallyMadeUpStyle", kind="paragraph")
    assert "TotallyMadeUpStyle" in str(exc_info.value)
    assert "Normal" in str(exc_info.value)  # available styles listed for debugging


def test_require_style_checks_correct_kind():
    t = theme.load_theme("default")
    with pytest.raises(ValueError):
        # 'Table Grid' is a table style, not a paragraph style
        t.require_style("Table Grid", kind="paragraph")


def test_build_package_roundtrips_to_valid_docx(tmp_path):
    from docx import Document

    t = theme.load_theme("default")
    out_path = t.build_package(tmp_path / "rebuilt.docx")
    assert out_path.exists()
    doc = Document(str(out_path))
    assert doc.styles["Normal"].font.name == "Times New Roman"


def test_list_themes_includes_default():
    assert "default" in theme.list_themes()


def test_build_package_puts_content_types_and_rels_first(tmp_path):
    """OPC convention (and some consumers' expectations): [Content_Types].xml and
    _rels/.rels should be the first two zip entries, not just alphabetically-lucky."""
    t = theme.load_theme("default")
    out_path = t.build_package(tmp_path / "ordered.docx")

    import zipfile

    with zipfile.ZipFile(out_path) as zf:
        names = zf.namelist()
    assert names[0] == "[Content_Types].xml"
    assert names[1] == "_rels/.rels"
