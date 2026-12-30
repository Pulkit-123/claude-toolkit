"""Tests for textclean. Builds real .docx packages in a temp directory."""

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.dom.minidom
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import textclean

SCRIPT = os.path.join(HERE, "textclean.py")
W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
HDR = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
HINDI = "\u0915\u094d\u200d\u0937"          # ka, virama, ZWJ, ssa
EMOJI = "\U0001F468\u200d\U0001F4BB"         # man + ZWJ + laptop
FLAG = "\U0001F3F4\U000E0067\U000E0062\U000E0065\U000E006E\U000E0067\U000E007F"
DOC_XML = (HDR + f'<w:document {W} xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
           'xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml" '
           'mc:Ignorable="w14" w:rsidR="00A1B2C3"><w:body>'
           '<w:p w:rsidR="00A1B2C3" w:rsidRDefault="00D4E5F6"><w:r w:rsidRPr="00A1B2C3">'
           '<w:t xml:space="preserve">Plain\u200btext &#x200B;here.</w:t></w:r></w:p>'
           '<w:p><w:r><w:t>Soft\u00adhyphen, no-break\u00a0space, narrow\u202fspace</w:t></w:r></w:p>'
           f'<w:p><w:r><w:t>Hindi {HINDI} and emoji {EMOJI} and flag {FLAG}</w:t></w:r></w:p>'
           '<w:p><w:commentRangeStart w:id="0"/><w:r><w:t>Reviewed</w:t></w:r>'
           '<w:commentRangeEnd w:id="0"/></w:p>'
           '<w:p><w:del w:id="1" w:author="Tracker Person" w:date="2026-11-03T08:00:00Z">'
           '<w:r><w:delText>gone\u200b</w:delText></w:r></w:del>'
           '<w:ins w:id="2" w:author="Tracker Person" w:date="2026-11-03T08:01:00Z">'
           '<w:r><w:t>added</w:t></w:r></w:ins></w:p>'
           '</w:body></w:document>')
COMMENTS_XML = (HDR + f'<w:comments {W}><w:comment w:id="0" w:author="Priya Sharma" '
                'w:date="2026-11-02T10:00:00Z" w:initials="PS"><w:p><w:r>'
                '<w:t>Check this\u200b wording</w:t></w:r></w:p></w:comment></w:comments>')
SETTINGS_XML = (HDR + f'<w:settings {W}><w:zoom w:percent="100"/><w:rsids>'
                '<w:rsidRoot w:val="00A1B2C3"/><w:rsid w:val="00A1B2C3"/>'
                '<w:rsid w:val="00D4E5F6"/></w:rsids><w:compat/></w:settings>')
CORE_XML = (HDR + '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" '
            'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
            '<dc:title>Secret Plan</dc:title><dc:creator>Test Author</dc:creator>'
            '<cp:lastModifiedBy>Test Author</cp:lastModifiedBy><cp:revision>4</cp:revision>'
            '<dcterms:created xsi:type="dcterms:W3CDTF">2026-11-01T09:00:00Z</dcterms:created>'
            '<dcterms:modified xsi:type="dcterms:W3CDTF">2026-11-02T09:00:00Z</dcterms:modified>'
            '</cp:coreProperties>')
APP_XML = (HDR + '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties" '
           'xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">'
           '<Application>Microsoft Office Word</Application><AppVersion>16.0000</AppVersion>'
           '<Company>ACME Ltd</Company><Manager>Jane Boss</Manager>'
           '<Template>Normal.dotm</Template><TotalTime>12</TotalTime><Pages>1</Pages></Properties>')
CUSTOM_XML = (HDR + '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/custom-properties" '
              'xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">'
              '<property fmtid="{D5CDD505-2E9C-101B-9397-08002B2CF9AE}" pid="2" name="Client">'
              '<vt:lpwstr>Acme</vt:lpwstr></property></Properties>')
CT_XML = (HDR + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="xml" ContentType="application/xml"/>'
          '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
          '</Types>')
RELS_XML = (HDR + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
            '</Relationships>')
SAMPLE_PARTS = {
    "[Content_Types].xml": CT_XML, "_rels/.rels": RELS_XML,
    "word/document.xml": DOC_XML, "word/comments.xml": COMMENTS_XML,
    "word/settings.xml": SETTINGS_XML, "docProps/core.xml": CORE_XML,
    "docProps/app.xml": APP_XML, "docProps/custom.xml": CUSTOM_XML,
}


def make_docx(path, parts=SAMPLE_PARTS):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, text in parts.items():
            zf.writestr(name, text.encode("utf-8"))
    return path


def sha256(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def run_cli(*args, stdin=None):
    return subprocess.run([sys.executable, SCRIPT, *args], input=stdin,
                          capture_output=True, timeout=120,
                          check=False)


def read_parts(path):
    with zipfile.ZipFile(path) as zf:
        return {n: zf.read(n).decode("utf-8") for n in zf.namelist()}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="textclean-test-")
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def path(self, name):
        return os.path.join(self.tmp, name)


class DocxTests(Base):
    def setUp(self):
        super().setUp()
        self.src = make_docx(self.path("notes.docx"))
        self.before = sha256(self.src)

    def test_scan_reports_and_exits_1_without_writing(self):
        r = run_cli("scan", self.src)
        out = r.stdout.decode()
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("U+200B ZERO WIDTH SPACE", out)
        self.assertIn("core.xml fields", out)
        self.assertIn("Not checked: statistical watermarks", out.replace("\n", " "))
        self.assertEqual(os.listdir(self.tmp), ["notes.docx"])

    def test_clean_leaves_original_unchanged(self):
        r = run_cli("clean", self.src)
        self.assertEqual(r.returncode, 0, r.stderr.decode())
        self.assertEqual(sha256(self.src), self.before)
        self.assertTrue(os.path.exists(self.path("notes.clean.docx")))

    def test_clean_package_parses_in_every_xml_part(self):
        run_cli("clean", self.src)
        parts = read_parts(self.path("notes.clean.docx"))
        xml_parts = [n for n in parts if n.endswith((".xml", ".rels"))]
        self.assertGreaterEqual(len(xml_parts), 7)
        for n in xml_parts:
            xml.dom.minidom.parseString(parts[n].encode("utf-8"))

    def test_hidden_characters_removed_but_joiners_kept(self):
        run_cli("clean", self.src)
        doc = read_parts(self.path("notes.clean.docx"))["word/document.xml"]
        self.assertNotIn("\u200b", doc)
        self.assertNotIn("&#x200B;", doc)
        self.assertNotIn("\u00ad", doc)
        self.assertIn("Plain", doc)
        self.assertIn(" space", doc)
        self.assertNotIn("\u00a0", doc)
        self.assertIn(HINDI, doc)
        self.assertIn(EMOJI, doc)
        self.assertIn(FLAG, doc)
        self.assertIn("<w:delText>gone</w:delText>", doc)

    def test_metadata_and_rsids_removed(self):
        run_cli("clean", self.src)
        parts = read_parts(self.path("notes.clean.docx"))
        self.assertNotIn("Secret Plan", parts["docProps/core.xml"])
        self.assertNotIn("Test Author", parts["docProps/core.xml"])
        self.assertNotIn("dcterms:created", parts["docProps/core.xml"])
        self.assertNotIn("ACME", parts["docProps/app.xml"])
        self.assertIn("<Pages>1</Pages>", parts["docProps/app.xml"])
        self.assertNotIn("<property", parts["docProps/custom.xml"])
        self.assertNotIn("rsids", parts["word/settings.xml"])
        for n, text in parts.items():
            if n.startswith("word/"):
                self.assertNotIn("w:rsid", text, n)
        self.assertIn('mc:Ignorable="w14"', parts["word/document.xml"])

    def test_comment_and_change_authors_anonymised(self):
        run_cli("clean", self.src)
        parts = read_parts(self.path("notes.clean.docx"))
        comments = parts["word/comments.xml"]
        self.assertNotIn("Priya", comments)
        self.assertIn('w:author="Author"', comments)
        self.assertNotIn("w:date=", comments)
        self.assertIn("Check this wording", comments)
        self.assertNotIn("Tracker Person", parts["word/document.xml"])

    def test_rescan_of_copy_is_clean(self):
        run_cli("clean", self.src)
        r = run_cli("scan", self.path("notes.clean.docx"))
        self.assertEqual(r.returncode, 0, r.stdout.decode())
        self.assertIn("Nothing to remove", r.stdout.decode())

    def test_force_refuses_then_replaces(self):
        run_cli("clean", self.src)
        r = run_cli("clean", self.src)
        self.assertEqual(r.returncode, 2)
        self.assertIn("--force", r.stderr.decode())
        r = run_cli("clean", "--force", self.src)
        self.assertEqual(r.returncode, 0, r.stderr.decode())
        self.assertEqual(sha256(self.src), self.before)

    def test_corrupt_docx_exit_2_and_writes_nothing(self):
        bad = self.path("broken.docx")
        with open(bad, "wb") as fh:
            fh.write(b"this is not a zip file")
        r = run_cli("clean", bad)
        self.assertEqual(r.returncode, 2)
        self.assertIn("corrupt", r.stderr.decode())
        self.assertFalse(os.path.exists(self.path("broken.clean.docx")))

    def test_docx_with_bad_xml_part_is_rejected(self):
        parts = dict(SAMPLE_PARTS, **{"word/document.xml": DOC_XML[:-30]})
        bad = make_docx(self.path("trunc.docx"), parts)
        r = run_cli("clean", bad)
        self.assertEqual(r.returncode, 2)
        self.assertIn("is not XML", r.stderr.decode())
        self.assertEqual(sorted(os.listdir(self.tmp)), ["notes.docx", "trunc.docx"])

    def test_one_failure_does_not_stop_others(self):
        r = run_cli("clean", self.path("missing.txt"), self.src)
        self.assertEqual(r.returncode, 2)
        self.assertIn("No such file", r.stderr.decode())
        self.assertTrue(os.path.exists(self.path("notes.clean.docx")))

    def test_json_output_is_one_object_per_file(self):
        import json
        r = run_cli("scan", "--json", self.src)
        data = json.loads(r.stdout.decode().splitlines()[0])
        self.assertGreater(data["removable"], 0)
        self.assertEqual(data["type"], "docx")

    def test_textutil_round_trip(self):
        if not shutil.which("textutil"):
            self.skipTest("textutil is macOS only")
        src_txt = self.path("draft.txt")
        with open(src_txt, "w", encoding="utf-8") as fh:
            fh.write("Hello\u200b world.\nSecond line with a no-break\u00a0space.\n")
        made = self.path("draft.docx")
        subprocess.run(["textutil", "-convert", "docx", src_txt, "-output", made],
                       check=True, capture_output=True)
        r = run_cli("clean", made)
        self.assertIn(r.returncode, (0,), r.stderr.decode())
        back = self.path("back.txt")
        subprocess.run(["textutil", "-convert", "txt", self.path("draft.clean.docx"),
                        "-output", back], check=True, capture_output=True)
        with open(back, encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("Hello world.", text)
        self.assertIn("Second line", text)
        self.assertNotIn("\u200b", text)


class TextTests(Base):
    def write(self, name, text, raw=None):
        p = self.path(name)
        with open(p, "wb") as fh:
            fh.write(raw if raw is not None else text.encode("utf-8"))
        return p

    def test_text_clean_removes_and_keeps_line_endings(self):
        src = self.write("a.md", "x\u200by\r\n\u00a0z\u2060\n")
        r = run_cli("clean", src)
        self.assertEqual(r.returncode, 0, r.stderr.decode())
        with open(self.path("a.clean.md"), "rb") as fh:
            self.assertEqual(fh.read(), b"xy\r\n z\n")

    def test_keep_spaces_leaves_special_spaces(self):
        src = self.write("b.txt", "a\u00a0b\u200bc")
        r = run_cli("clean", "--keep-spaces", src)
        self.assertEqual(r.returncode, 0)
        with open(self.path("b.clean.txt"), encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "a\u00a0bc")

    def test_joiner_rules_for_text(self):
        keep = textclean.clean_chars(HINDI + EMOJI + "a\u200db")[0]
        self.assertEqual(keep, HINDI + EMOJI + "ab")

    def test_not_utf8_is_an_error(self):
        src = self.write("c.txt", None, raw=b"caf\xe9")
        r = run_cli("scan", src)
        self.assertEqual(r.returncode, 2)
        self.assertIn("not UTF-8", r.stderr.decode())

    def test_nothing_to_remove_writes_no_copy(self):
        src = self.write("d.txt", "plain text\n")
        r = run_cli("clean", src)
        self.assertEqual(r.returncode, 0)
        self.assertIn("Nothing to remove", r.stdout.decode())
        self.assertEqual(os.listdir(self.tmp), ["d.txt"])

    def test_unsupported_types(self):
        pdf = self.write("e.pdf", "%PDF")
        r = run_cli("scan", pdf)
        self.assertEqual(r.returncode, 2)
        self.assertIn("corrupt PDF", r.stderr.decode())
        xyz = self.write("f.xyz", "text")
        r = run_cli("scan", xyz)
        self.assertEqual(r.returncode, 2)
        self.assertIn("unsupported file type", r.stderr.decode())

    def test_stdin_clean_text_to_stdout_report_to_stderr(self):
        r = run_cli("clean", "-", stdin="ok\u200b text".encode("utf-8"))
        self.assertEqual(r.returncode, 0, r.stderr.decode())
        self.assertEqual(r.stdout.decode("utf-8"), "ok text")
        self.assertIn("Hidden characters", r.stderr.decode())
        self.assertIn("Not checked:", r.stderr.decode().replace("\n", " "))

    def test_stdin_scan_reports_and_exit_1(self):
        r = run_cli("scan", "-", stdin="a\u200bb".encode("utf-8"))
        self.assertEqual(r.returncode, 1)
        self.assertIn("U+200B", r.stdout.decode())

    def test_help_and_no_args(self):
        r = run_cli("--help")
        self.assertEqual(r.returncode, 0)
        self.assertIn("examples:", r.stdout.decode())
        r = run_cli()
        self.assertEqual(r.returncode, 0)
        self.assertIn("usage: textclean", r.stdout.decode())


class Lines(unittest.TestCase):
    def test_no_line_over_80_and_no_em_dash(self):
        for name in ("textclean.py", "textclean_chars.py", "textclean_docx.py",
                     "textclean_pdf.py", "test_textclean.py", "test_textclean_pdf.py", "README.md"):
            with open(os.path.join(HERE, name), encoding="utf-8") as fh:
                for line in fh:
                    self.assertNotIn("\u2014", line, name)
                    if not name.startswith("test_"):
                        self.assertLessEqual(len(line.rstrip("\n")), 80, name)


if __name__ == "__main__":
    unittest.main()
