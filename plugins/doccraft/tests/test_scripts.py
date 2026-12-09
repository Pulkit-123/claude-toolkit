import io
import sys
import zipfile

import pytest

from scripts import build, normalize_theme


def test_unpack_and_normalize_rejects_zip_slip(tmp_path):
    evil_zip = tmp_path / "evil.docx"
    with zipfile.ZipFile(evil_zip, "w") as zf:
        zf.writestr("../../escaped.txt", "bad")

    out_dir = tmp_path / "theme_out"
    with pytest.raises(ValueError, match="unsafe zip member path"):
        normalize_theme.unpack_and_normalize(evil_zip, out_dir)
    assert not (tmp_path / "escaped.txt").exists()


def test_build_main_handles_stringio_streams(tmp_path, monkeypatch):
    md_path = tmp_path / "doc.md"
    md_path.write_text(
        '---\narchetype: memo\ntitle: "Test"\n---\n<!-- body -->\n\nHello.\n',
        encoding="utf-8",
    )
    out_docx = tmp_path / "out.docx"
    monkeypatch.setattr(sys, "stdout", io.StringIO())
    monkeypatch.setattr(sys, "stderr", io.StringIO())

    rc = build.main([str(md_path), "-o", str(out_docx), "--no-render"])
    assert rc == 0
    assert out_docx.exists()


def test_build_no_render_with_max_pages_fails(tmp_path, monkeypatch):
    md_path = tmp_path / "doc.md"
    md_path.write_text(
        '---\narchetype: memo\ntitle: "Test"\n---\n<!-- body -->\n\nHello.\n',
        encoding="utf-8",
    )
    out_docx = tmp_path / "out.docx"
    err = io.StringIO()
    monkeypatch.setattr(sys, "stderr", err)

    rc = build.main([str(md_path), "-o", str(out_docx), "--no-render", "--max-pages", "3"])
    assert rc == 1
    assert "--no-render" in err.getvalue()
