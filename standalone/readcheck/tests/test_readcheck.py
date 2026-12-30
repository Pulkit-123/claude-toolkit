"""Tests for readcheck. Fixtures are real files: hand-written PDFs, and DOCX, XLSX and PPTX built here and converted by LibreOffice."""
import hashlib
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLI = ROOT / "readcheck.py"
XML_HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
W_NS = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


# ---------- fixture writers ----------

def write_pdf(path, pages, width=300, height=200):
    """Write a minimal PDF. Each page is a string of PDF content operators."""
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>"]
    kids = " ".join(f"{3 + 2 * i} 0 R" for i in range(len(pages)))
    objects.append(f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>".encode())
    font_no = 3 + 2 * len(pages)
    for i, content in enumerate(pages):
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {width} {height}] /Contents {4 + 2 * i} 0 R "
            f"/Resources << /Font << /F1 {font_no} 0 R >> >> >>".encode())
        data = content.encode("latin-1")
        objects.append(b"<< /Length %d >>\nstream\n" % len(data) + data + b"\nendstream")
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % number + body + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    for offset in offsets:
        out += b"%010d 00000 n \n" % offset
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, xref)
    Path(path).write_bytes(bytes(out))


def text_op(x, y, body, size=14, colour="0 g", mode=None):
    """One line of text; colour is a PDF colour operator, mode an optional text render mode."""
    if mode is None:
        return f"{colour} BT /F1 {size} Tf {x} {y} Td ({body}) Tj ET\n"
    return f"{colour} BT /F1 {size} Tf {mode} Tr {x} {y} Td ({body}) Tj 0 Tr ET\n"


def rect_op(x, y, w, h, colour):
    return f"{colour} {x} {y} {w} {h} re f\n"


def write_zip(path, parts):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, body in parts.items():
            z.writestr(name, body)


CONTENT_TYPES = (f'{XML_HEAD}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                 '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                 '<Default Extension="xml" ContentType="application/xml"/>'
                 '{overrides}</Types>')
ROOT_RELS = (f'{XML_HEAD}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
             f'<Relationship Id="rId1" Type="{REL_NS}/officeDocument" Target="{{target}}"/></Relationships>')


def write_docx(path, body):
    overrides = ('<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-'
                 'officedocument.wordprocessingml.document.main+xml"/>')
    doc = f'{XML_HEAD}<w:document {W_NS}><w:body>{body}</w:body></w:document>'
    write_zip(path, {"[Content_Types].xml": CONTENT_TYPES.format(overrides=overrides),
                     "_rels/.rels": ROOT_RELS.format(target="word/document.xml"),
                     "word/document.xml": doc})


def para(text, rpr="", ppr=""):
    return f"<w:p><w:pPr>{ppr}</w:pPr><w:r><w:rPr>{rpr}</w:rPr><w:t>{text}</w:t></w:r></w:p>"


def write_xlsx(path):
    sheet_ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    data = (f'{XML_HEAD}<worksheet {sheet_ns}><sheetData>'
            '<row r="1"><c r="A1" t="inlineStr"><is><t>VISIBLECELL</t></is></c></row>'
            '<row r="2" hidden="1"><c r="A2" t="inlineStr"><is><t>HIDDENROWCELL</t></is></c></row>'
            '</sheetData></worksheet>')
    secret = (f'{XML_HEAD}<worksheet {sheet_ns}><sheetData>'
              '<row r="1"><c r="A1" t="inlineStr"><is><t>HIDDENSHEETCELL</t></is></c></row>'
              '</sheetData></worksheet>')
    wb = (f'{XML_HEAD}<workbook {sheet_ns} xmlns:r="{REL_NS}"><sheets>'
          '<sheet name="Data" sheetId="1" r:id="rId1"/>'
          '<sheet name="Secret" sheetId="2" state="hidden" r:id="rId2"/></sheets></workbook>')
    rels = (f'{XML_HEAD}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="x" Target="worksheets/sheet1.xml"/>'
            '<Relationship Id="rId2" Type="x" Target="worksheets/sheet2.xml"/></Relationships>')
    overrides = ('<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-'
                 'officedocument.spreadsheetml.sheet.main+xml"/>')
    write_zip(path, {"[Content_Types].xml": CONTENT_TYPES.format(overrides=overrides),
                     "_rels/.rels": ROOT_RELS.format(target="xl/workbook.xml"),
                     "xl/workbook.xml": wb, "xl/_rels/workbook.xml.rels": rels,
                     "xl/worksheets/sheet1.xml": data, "xl/worksheets/sheet2.xml": secret})


def write_pptx(path):
    ns = ('xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
          'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"')

    def slide(text, show="", x=457200):
        return (f'{XML_HEAD}<p:sld {ns} {show}><p:cSld><p:spTree>'
                f'<p:sp><p:nvSpPr><p:cNvPr id="2" name="t"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
                f'<p:spPr><a:xfrm><a:off x="{x}" y="457200"/><a:ext cx="4000000" cy="800000"/></a:xfrm></p:spPr>'
                f'<p:txBody><a:bodyPr/><a:p><a:r><a:rPr sz="2000"/><a:t>{text}</a:t></a:r></a:p></p:txBody>'
                '</p:sp></p:spTree></p:cSld></p:sld>')

    pres = (f'{XML_HEAD}<p:presentation {ns}><p:sldSz cx="9144000" cy="6858000"/>'
            '<p:sldIdLst><p:sldId id="256" r:id="rId1" xmlns:r="' + REL_NS + '"/>'
            '<p:sldId id="257" r:id="rId2" xmlns:r="' + REL_NS + '"/></p:sldIdLst></p:presentation>')
    rels = (f'{XML_HEAD}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="x" Target="slides/slide1.xml"/>'
            '<Relationship Id="rId2" Type="x" Target="slides/slide2.xml"/></Relationships>')
    overrides = ('<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-'
                 'officedocument.presentationml.presentation.main+xml"/>')
    write_zip(path, {"[Content_Types].xml": CONTENT_TYPES.format(overrides=overrides),
                     "_rels/.rels": ROOT_RELS.format(target="ppt/presentation.xml"),
                     "ppt/presentation.xml": pres, "ppt/_rels/presentation.xml.rels": rels,
                     "ppt/slides/slide1.xml": slide("OFFSLIDEWORD", x=20000000),
                     "ppt/slides/slide2.xml": slide("HIDDENSLIDEWORD", show='show="0"')})


# ---------- helpers ----------

def run_cli(*args):
    return subprocess.run([sys.executable, str(CLI), *map(str, args)],
                          capture_output=True, text=True, timeout=600, check=False)


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="rc-fixtures-"))
        self.outs = []

    def check(self, path):
        out = Path(tempfile.mkdtemp(prefix="rc-out-"))
        self.outs.append(out)
        proc = run_cli(path, "--out", out)
        return proc, out

    @staticmethod
    def read(out, name):
        return (out / name).read_text(encoding="utf-8")

    def hidden_lines(self, out):
        return [line for line in self.read(out, "hidden.txt").splitlines() if line.startswith("[hidden]")]


class PdfVisibility(Base):
    def test_white_on_white_is_flagged(self):
        pdf = self.dir / "white.pdf"
        write_pdf(pdf, [text_op(20, 150, "Visible heading", 16) + text_op(20, 100, "SECRETWORD", colour="1 g")])
        proc, out = self.check(pdf)
        self.assertEqual(proc.returncode, 1, proc.stdout)
        self.assertIn("SECRETWORD", self.read(out, "hidden.txt"))
        self.assertNotIn("SECRETWORD", self.read(out, "visible.txt"))
        self.assertIn("Visible heading", self.read(out, "visible.txt"))

    def test_white_on_dark_fill_is_not_flagged(self):
        pdf = self.dir / "dark.pdf"
        write_pdf(pdf, [rect_op(10, 80, 280, 100, "0.1 0.1 0.4 rg")
                        + text_op(30, 110, "BOXWORD", 16, colour="1 g")])
        proc, out = self.check(pdf)
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertEqual(self.hidden_lines(out), [])
        self.assertIn("BOXWORD", self.read(out, "visible.txt"))

    def test_invisible_render_mode_is_flagged(self):
        pdf = self.dir / "invisible.pdf"
        write_pdf(pdf, [text_op(20, 100, "INVISIBLEWORD", mode=3) + text_op(20, 150, "Normal line", 12)])
        proc, out = self.check(pdf)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("INVISIBLEWORD", self.read(out, "hidden.txt"))
        self.assertNotIn("INVISIBLEWORD", self.read(out, "visible.txt"))

    def test_one_point_text_is_flagged(self):
        pdf = self.dir / "tiny.pdf"
        write_pdf(pdf, [text_op(20, 100, "TINYWORD", size=1) + text_op(20, 150, "Normal line", 12)])
        proc, out = self.check(pdf)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("under 4 pt", self.read(out, "hidden.txt"))
        self.assertIn("TINYWORD", self.read(out, "hidden.txt"))

    def test_text_under_solid_shape_is_flagged(self):
        pdf = self.dir / "covered.pdf"
        write_pdf(pdf, [text_op(20, 100, "COVEREDWORD") + rect_op(10, 90, 200, 40, "0.9 0.9 0.2 rg")])
        proc, out = self.check(pdf)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("COVEREDWORD", self.read(out, "hidden.txt"))

    def test_text_outside_page_is_flagged(self):
        pdf = self.dir / "offpage.pdf"
        write_pdf(pdf, [text_op(400, 100, "OFFPAGEWORD") + text_op(20, 150, "Normal line", 12)])
        proc, out = self.check(pdf)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("OFFPAGEWORD", self.read(out, "hidden.txt"))

    def test_near_white_text_is_flagged(self):
        pdf = self.dir / "nearwhite.pdf"
        write_pdf(pdf, [text_op(20, 100, "FAINTWORD", colour="0.97 g") + text_op(20, 150, "Normal line", 12)])
        proc, out = self.check(pdf)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("FAINTWORD", self.read(out, "hidden.txt"))

    def test_ordinary_page_has_no_findings(self):
        pdf = self.dir / "ordinary.pdf"
        write_pdf(pdf, [text_op(20, 170, "Blue heading", 16, colour="0 0 1 rg")
                        + text_op(20, 150, "Small but legible seven point text", 7)
                        + text_op(20, 130, "Light grey readable text", 12, colour="0.8 g")
                        + text_op(20, 110, "Ordinary black body text line", 11)
                        + text_op(20, 90, "Dark red note", 10, colour="0.6 0 0 rg")])
        proc, out = self.check(pdf)
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertEqual(self.hidden_lines(out), [])
        self.assertIn("Light grey readable text", self.read(out, "visible.txt"))
        self.assertTrue((out / "pages" / "page-001.png").exists())


class OfficeFiles(Base):
    def test_docx_vanish_attribute_is_reported(self):
        docx = self.dir / "vanish.docx"
        write_docx(docx, para("Visible sentence.") + para("HIDDENDOCXWORD", rpr="<w:vanish/>"))
        proc, out = self.check(docx)
        self.assertEqual(proc.returncode, 1, proc.stdout)
        hidden = self.read(out, "hidden.txt")
        self.assertIn("Word 'hidden' attribute", hidden)
        self.assertIn("HIDDENDOCXWORD", hidden)
        self.assertNotIn("HIDDENDOCXWORD", self.read(out, "visible.txt"))

    def test_docx_white_on_white_is_flagged_by_page_image(self):
        docx = self.dir / "white.docx"
        write_docx(docx, para("Visible sentence.") + para("WHITEDOCXWORD", rpr='<w:color w:val="FFFFFF"/>'))
        proc, out = self.check(docx)
        self.assertEqual(proc.returncode, 1, proc.stdout)
        self.assertIn("WHITEDOCXWORD", self.read(out, "hidden.txt"))

    def test_docx_white_on_dark_shading_is_not_flagged(self):
        docx = self.dir / "shaded.docx"
        shade = '<w:shd w:val="clear" w:color="auto" w:fill="203060"/>'
        write_docx(docx, para("SHADEDDOCXWORD", rpr='<w:color w:val="FFFFFF"/>', ppr=shade))
        proc, out = self.check(docx)
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertEqual(self.hidden_lines(out), [])

    def test_xlsx_hidden_sheet_and_row_are_reported(self):
        xlsx = self.dir / "book.xlsx"
        write_xlsx(xlsx)
        proc, out = self.check(xlsx)
        self.assertEqual(proc.returncode, 1, proc.stdout)
        hidden = self.read(out, "hidden.txt")
        self.assertIn("hidden sheet", hidden)
        self.assertIn("hidden row", hidden)
        self.assertIn("HIDDENROWCELL", hidden)
        self.assertNotIn("HIDDENROWCELL", self.read(out, "visible.txt"))

    def test_pptx_hidden_slide_and_off_slide_shape_are_reported(self):
        pptx = self.dir / "deck.pptx"
        write_pptx(pptx)
        proc, out = self.check(pptx)
        self.assertEqual(proc.returncode, 1, proc.stdout)
        hidden = self.read(out, "hidden.txt")
        self.assertIn("hidden slide", hidden)
        self.assertIn("HIDDENSLIDEWORD", hidden)
        self.assertIn("outside the slide", hidden)
        self.assertIn("OFFSLIDEWORD", hidden)


class Robustness(Base):
    def test_corrupt_pdf_exits_2(self):
        bad = self.dir / "bad.pdf"
        bad.write_bytes(b"not a pdf at all")
        proc, _ = self.check(bad)
        self.assertEqual(proc.returncode, 2)
        self.assertIn("ERROR", proc.stdout)

    def test_corrupt_docx_exits_2(self):
        bad = self.dir / "bad.docx"
        bad.write_bytes(b"garbage, not a zip")
        proc, _ = self.check(bad)
        self.assertEqual(proc.returncode, 2)

    def test_unsupported_type_exits_2(self):
        other = self.dir / "notes.txt"
        other.write_text("hello")
        proc, _ = self.check(other)
        self.assertEqual(proc.returncode, 2)

    def test_one_failure_does_not_stop_the_rest(self):
        bad = self.dir / "bad.pdf"
        bad.write_bytes(b"junk")
        good = self.dir / "good.pdf"
        write_pdf(good, [text_op(20, 150, "Normal line", 12)])
        out = Path(tempfile.mkdtemp(prefix="rc-out-"))
        self.outs.append(out)
        proc = run_cli(bad, good, "--out", out)
        self.assertEqual(proc.returncode, 2)
        self.assertTrue((out / "good-pdf" / "visible.txt").exists())

    def test_help_exits_0_and_shows_examples(self):
        proc = run_cli()
        self.assertEqual(proc.returncode, 0)
        self.assertIn("examples", proc.stdout)

    def test_inputs_are_never_changed(self):
        pdf = self.dir / "keep.pdf"
        write_pdf(pdf, [text_op(20, 100, "SECRETWORD", colour="1 g")])
        docx = self.dir / "keep.docx"
        write_docx(docx, para("Visible", rpr="<w:vanish/>"))
        before = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in (pdf, docx)}
        self.check(pdf)
        self.check(docx)
        after = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in (pdf, docx)}
        self.assertEqual(before, after)
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ["keep.docx", "keep.pdf"])


if __name__ == "__main__":
    unittest.main()
