"""Render-step logic that differs by operating system. No Word, LibreOffice or poppler
is started: tools and subprocesses are faked, except the PyMuPDF fallback itself."""

import subprocess
from pathlib import Path

import pytest

from qa import render


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for name in ("DOCCRAFT_SOFFICE", "DOCCRAFT_NO_WORD", "DOCCRAFT_FORCE_PYMUPDF"):
        monkeypatch.delenv(name, raising=False)


def test_soffice_found_in_standard_windows_location(monkeypatch, tmp_path):
    exe = tmp_path / "LibreOffice" / "program" / "soffice.exe"
    exe.parent.mkdir(parents=True)
    exe.write_bytes(b"")
    monkeypatch.setenv("ProgramFiles", str(tmp_path))
    monkeypatch.setattr(render.shutil, "which", lambda name: None)
    monkeypatch.setattr(render.Path, "is_file", lambda self: str(self) == str(exe))
    assert render.find_soffice() == str(exe)


def test_soffice_override_and_missing_message(monkeypatch, tmp_path):
    monkeypatch.setenv("DOCCRAFT_SOFFICE", str(tmp_path / "nope"))
    assert render.find_soffice() is None
    result = render.render_qa_pdf(tmp_path / "a.docx", tmp_path / "out", use_word=False)
    assert result.pdf_path is None and result.method == "none"
    assert "winget" in result.warning and "brew" in result.warning


@pytest.mark.parametrize("platform", ["win32", "linux"])
def test_word_automation_is_skipped_silently_off_macos(monkeypatch, platform, tmp_path):
    monkeypatch.setattr(render.sys, "platform", platform)
    assert render._word_skip_reason(tmp_path / "a.docx", tmp_path / "a.pdf") == (True, None)


def test_word_is_never_touched_when_already_open(monkeypatch, tmp_path):
    monkeypatch.setattr(render.sys, "platform", "darwin")
    monkeypatch.setattr(render, "WORD_APP", tmp_path)
    monkeypatch.setattr(render, "_in_temp_folder", lambda p: False)
    monkeypatch.setattr(render, "_word_is_running", lambda: True)
    skip, reason = render._word_skip_reason(tmp_path / "a.docx", tmp_path / "a.pdf")
    assert skip and "already open" in reason


def test_word_is_skipped_for_temp_folders(monkeypatch, tmp_path):
    monkeypatch.setattr(render.sys, "platform", "darwin")
    monkeypatch.setattr(render, "WORD_APP", tmp_path)
    assert render._in_temp_folder(Path("/private/tmp/x/a.docx"))
    skip, reason = render._word_skip_reason(Path("/private/tmp/x/a.docx"), Path("/private/tmp/x/a.pdf"))
    assert skip and "temporary folder" in reason


def test_profile_uri_and_stale_pdf(monkeypatch, tmp_path):
    seen = []

    def fake_run(cmd, **kwargs):
        seen.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, "", "")  # "succeeds" but writes nothing

    monkeypatch.setattr(render, "find_soffice", lambda: "soffice")
    monkeypatch.setattr(render.subprocess, "run", fake_run)
    monkeypatch.setattr(render.time, "sleep", lambda s: None)
    out = tmp_path / "out dir"
    out.mkdir()
    (out / "a.pdf").write_bytes(b"old run")
    result = render.render_qa_pdf(tmp_path / "a.docx", out, use_word=False)
    assert result.pdf_path is None, "a PDF from an earlier run must not count"
    assert seen[0][1].startswith("-env:UserInstallation=file:///") and "\\" not in seen[0][1]


def _two_page_pdf(path):
    mu = render._pymupdf()
    if mu is None:
        pytest.skip("PyMuPDF not installed")
    doc = mu.open()
    doc.new_page().insert_text((72, 72), "one", fontname="tiro")
    doc.new_page().insert_text((72, 72), 'Right-click and choose "Update Field" now', fontname="tiro")
    doc.save(str(path))
    doc.close()


def test_png_fallback_without_pdftoppm_clears_stale_pages(monkeypatch, tmp_path):
    pdf = tmp_path / "doc.pdf"
    _two_page_pdf(pdf)
    out = tmp_path / "pages"
    out.mkdir()
    (out / "doc-7.png").write_bytes(b"stale")
    monkeypatch.setattr(render.shutil, "which", lambda name: None)
    assert [p.name for p in render.pdf_to_pngs(pdf, out, dpi=40)] == ["doc-1.png", "doc-2.png"]


def test_png_hint_when_no_tool(monkeypatch, tmp_path):
    monkeypatch.setattr(render.shutil, "which", lambda name: None)
    monkeypatch.setattr(render, "_pymupdf", lambda: None)
    with pytest.raises(RuntimeError, match="pymupdf"):
        render.pdf_to_pngs(tmp_path / "doc.pdf", tmp_path / "pages")


def test_inspect_pdf_counts_pages_finds_fonts_and_unbuilt_toc(tmp_path):
    pdf = tmp_path / "doc.pdf"
    _two_page_pdf(pdf)
    info = render.inspect_pdf(pdf)
    assert info["pages"] == 2 and info["unbuilt_fields"]
    assert render.font_was_used(info["fonts"], "Times")
    assert not render.font_was_used(info["fonts"], "Georgia")


def test_font_note_distinguishes_metric_twins_from_real_substitution():
    assert render.font_note(["TimesNewRomanPSMT"], "Times New Roman") is None
    assert render.font_note(["LiberationSerif-Bold"], "Times New Roman").startswith("note:")
    assert render.font_note(["DejaVuSerif"], "Times New Roman").startswith("WARNING")


def test_windows_word_command_uses_powershell_script(monkeypatch, tmp_path):
    monkeypatch.setattr(render.sys, "platform", "win32")
    monkeypatch.setattr(render, "_find_powershell", lambda: "powershell.exe")
    cmd = render._word_command(tmp_path / "a.docx", tmp_path / "a.pdf")
    assert cmd[0] == "powershell.exe"
    assert str(render.WORD_REFRESH_PS1) in cmd
    assert render.WORD_REFRESH_PS1.is_file()
