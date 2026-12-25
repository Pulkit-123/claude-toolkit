import zipfile

from docx import Document
from qa import validate


def test_valid_docx_passes_all_checks(tmp_path):
    doc = Document()
    doc.add_paragraph("hello")
    path = tmp_path / "ok.docx"
    doc.save(path)

    result = validate.validate_docx(str(path))
    assert result.ok
    assert result.errors == []


def test_not_a_zip_fails_package_integrity(tmp_path):
    path = tmp_path / "not_a_zip.docx"
    path.write_bytes(b"this is not a zip file at all")

    result = validate.check_package_integrity(str(path))
    assert not result.ok
    assert any("not a valid zip" in e for e in result.errors)


def test_missing_required_part_fails(tmp_path):
    doc = Document()
    doc.save(tmp_path / "base.docx")

    stripped_path = tmp_path / "missing_part.docx"
    with zipfile.ZipFile(tmp_path / "base.docx") as src, zipfile.ZipFile(stripped_path, "w") as dst:
        for item in src.infolist():
            if item.filename == "word/document.xml":
                continue  # deliberately drop a required part
            dst.writestr(item, src.read(item.filename))

    result = validate.check_package_integrity(str(stripped_path))
    assert not result.ok
    assert any("word/document.xml" in e for e in result.errors)


def test_malformed_xml_part_fails_wellformed_check(tmp_path):
    doc = Document()
    doc.save(tmp_path / "base.docx")

    corrupted_path = tmp_path / "corrupted.docx"
    with zipfile.ZipFile(tmp_path / "base.docx") as src, zipfile.ZipFile(corrupted_path, "w") as dst:
        for item in src.infolist():
            data = src.read(item.filename)
            if item.filename == "word/document.xml":
                data = data[:-20]  # truncate -> unbalanced tags
            dst.writestr(item, data)

    result = validate.check_xml_wellformed(str(corrupted_path))
    assert not result.ok
    assert any("word/document.xml" in e for e in result.errors)


def test_roundtrip_open_catches_unreadable_docx(tmp_path):
    # a well-formed-enough zip that python-docx still can't parse as a document
    path = tmp_path / "empty_zip.docx"
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("hello.txt", "not a real docx")

    result = validate.check_roundtrip_open(str(path))
    assert not result.ok


def test_validate_docx_short_circuits_on_broken_package(tmp_path):
    path = tmp_path / "garbage.docx"
    path.write_bytes(b"garbage")
    result = validate.validate_docx(str(path))
    assert not result.ok
    # should not also report a pile of xml-wellformed/roundtrip errors for a non-zip file
    assert len(result.errors) == 1


def test_rooted_relationship_target_passes_package_integrity(tmp_path):
    doc = Document()
    doc.add_paragraph("hello")
    base_path = tmp_path / "base.docx"
    doc.save(base_path)

    rooted_path = tmp_path / "rooted.docx"
    with zipfile.ZipFile(base_path) as src, zipfile.ZipFile(rooted_path, "w") as dst:
        for item in src.infolist():
            data = src.read(item.filename)
            if item.filename == "_rels/.rels":
                data = data.replace(b'Target="word/document.xml"', b'Target="/word/document.xml"')
            dst.writestr(item, data)

    result = validate.check_package_integrity(str(rooted_path))
    assert result.ok
    assert result.errors == []


def test_validate_cli_handles_stringio_stdout(tmp_path, monkeypatch):
    import io
    import runpy
    import sys

    import pytest

    doc = Document()
    doc.add_paragraph("hello")
    path = tmp_path / "ok.docx"
    doc.save(path)

    buf = io.StringIO()
    monkeypatch.setattr(sys, "stdout", buf)
    monkeypatch.setattr(sys, "argv", ["qa.validate", str(path)])
    with pytest.raises(SystemExit) as exc:
        runpy.run_module("qa.validate", run_name="__main__")
    assert exc.value.code == 0
    assert "OK" in buf.getvalue()


def test_word_xml_validity_catches_bad_order_and_dangling_id(tmp_path):
    doc = Document()
    doc.add_paragraph("hello")
    base_path = tmp_path / "base.docx"
    doc.save(base_path)

    bad_path = tmp_path / "bad_xml.docx"
    with zipfile.ZipFile(base_path) as src, zipfile.ZipFile(bad_path, "w") as dst:
        for item in src.infolist():
            data = src.read(item.filename)
            if item.filename == "word/document.xml":
                data = data.replace(
                    b"</w:sectPr>",
                    b'<w:pgNumType w:fmt="decimal"/></w:sectPr>',
                ).replace(
                    b"</w:body>",
                    b'<w:p><w:r><w:footnoteReference w:id="99"/></w:r></w:p></w:body>',
                )
            dst.writestr(item, data)

    result = validate.check_word_xml_validity(str(bad_path))
    assert not result.ok
    assert any("pgNumType" in e for e in result.errors)
    assert any("footnoteReference" in e for e in result.errors)
