"""PDF tests for textclean. Run with textclean/.venv/bin/python (needs pikepdf)."""

import hashlib
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

try:
    import pikepdf
except ImportError:  # plain python3 without the venv: skip, run with .venv
    raise unittest.SkipTest("pikepdf missing: run with textclean/.venv/bin/python")

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "textclean.py")
NAME = pikepdf.Name
MARKS = [b"Old Title Value", b"Old Author Value", b"OldXmpValue",
         b"Old Reviewer", b"Old Piece Value"]
INCR_MARKS = [b"Incremental Secret Title", b"Incremental Author"]


def make_pdf(path, signed=False, encrypted=False):
    pdf = pikepdf.new()
    page = pdf.add_blank_page(page_size=(300, 300))
    font = pdf.make_indirect(pikepdf.Dictionary(
        Type=NAME.Font, Subtype=NAME.Type1, BaseFont=NAME.Helvetica))
    page.obj.Resources = pikepdf.Dictionary(Font=pikepdf.Dictionary(F1=font))
    page.obj.Contents = pikepdf.Stream(
        pdf, b"BT /F1 24 Tf 20 150 Td (Hello PDF text) Tj ET")
    annot = pdf.make_indirect(pikepdf.Dictionary(
        Type=NAME.Annot, Subtype=NAME.Text, Rect=[0, 0, 20, 20],
        T=pikepdf.String("Old Reviewer"),
        M=pikepdf.String("D:20260101000000"), Contents=pikepdf.String("note")))
    page.obj.Annots = pikepdf.Array([annot])
    page.obj.PieceInfo = pikepdf.Dictionary(Tool=pikepdf.Dictionary(
        Private=pikepdf.String("Old Piece Value")))
    page.obj.Thumb = pikepdf.Stream(pdf, b"thumbbytes")
    with pdf.open_metadata(set_pikepdf_as_editor=False) as meta:
        meta["dc:title"] = "OldXmpValue"
    # set after XMP: saving syncs Info from XMP, which would overwrite these
    pdf.docinfo["/Title"] = "Old Title Value"
    pdf.docinfo["/Author"] = "Old Author Value"
    if signed:
        sig = pdf.make_indirect(pikepdf.Dictionary(
            Type=NAME.Sig, Filter=NAME.Adobe_PPKLite,
            ByteRange=pikepdf.Array([0, 0, 0, 0]),
            Contents=pikepdf.String(b"\x00" * 8)))
        pdf.Root.AcroForm = pikepdf.Dictionary(Fields=pikepdf.Array([sig]),
                                               SigFlags=3)
    kwargs = {"object_stream_mode": pikepdf.ObjectStreamMode.disable,
              "compress_streams": False}
    if encrypted:
        kwargs["encryption"] = pikepdf.Encryption(owner="o", user="u", R=6)
    pdf.save(path, **kwargs)
    return path


def add_incremental(path, title):
    """Append an incremental update that changes the Info dictionary."""
    with open(path, "rb") as fh:
        data = fh.read()
    startxref = int(re.findall(rb"startxref\s+(\d+)", data)[-1])
    with pikepdf.open(path) as pdf:
        size = int(pdf.trailer["/Size"])
        root = pdf.Root.objgen[0]
    base = data + b"\n"
    off = len(base)
    body = (f"{size} 0 obj\n<< /Title ({title}) /Author (Incremental Author) >>\n"
            "endobj\n").encode()
    xref_off = off + len(body)
    tail = (f"xref\n0 1\n0000000000 65535 f \n{size} 1\n{off:010d} 00000 n \n"
            f"trailer\n<< /Size {size + 1} /Root {root} 0 R /Info {size} 0 R "
            f"/Prev {startxref} >>\nstartxref\n{xref_off}\n%%EOF\n").encode()
    with open(path, "wb") as fh:
        fh.write(base + body + tail)
    return path


def decompressed(path):
    """Bytes of a PDF rewritten with every stream decoded, so markers show."""
    buf = io.BytesIO()
    with pikepdf.open(path) as pdf:
        pdf.save(buf, compress_streams=False,
                 stream_decode_level=pikepdf.StreamDecodeLevel.all,
                 object_stream_mode=pikepdf.ObjectStreamMode.disable)
    return buf.getvalue()


def read_bytes(path):
    with open(path, "rb") as fh:
        return fh.read()


def run_cli(*args):
    return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True,
                          timeout=300, check=False)


def pdftotext(path):
    exe = shutil.which("pdftotext")
    if exe is None:
        return None
    r = subprocess.run([exe, "-enc", "UTF-8", path, "-"], capture_output=True,
                       check=True)
    return r.stdout


class PdfBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="textclean-pdf-")
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def path(self, name):
        return os.path.join(self.tmp, name)

    def sha(self, path):
        with open(path, "rb") as fh:
            return hashlib.sha256(fh.read()).hexdigest()


class PdfCleanTests(PdfBase):
    def setUp(self):
        super().setUp()
        self.src = make_pdf(self.path("form.pdf"))
        self.before = self.sha(self.src)

    def test_scan_lists_field_names_not_values(self):
        r = run_cli("scan", self.src)
        out = r.stdout.decode()
        self.assertEqual(r.returncode, 1, r.stderr.decode())
        for label in ("docinfo field /Title", "XMP metadata packets",
                      "PieceInfo entries", "page thumbnails",
                      "annotation authors", "annotation dates"):
            self.assertIn(label, out)
        for mark in MARKS:
            self.assertNotIn(mark.decode(), out)
        self.assertEqual(self.sha(self.src), self.before)

    def test_clean_removes_old_values_and_leaves_original(self):
        for mark in MARKS:
            self.assertIn(mark, read_bytes(self.src))  # sanity
        r = run_cli("clean", self.src)
        self.assertEqual(r.returncode, 0, r.stderr.decode())
        out = self.path("form.clean.pdf")
        self.assertEqual(self.sha(self.src), self.before)
        raw = read_bytes(out)
        plain = decompressed(out)
        for mark in MARKS:
            self.assertNotIn(mark, raw)
            self.assertNotIn(mark, plain)

    def test_full_rewrite_and_new_id_and_annot_author(self):
        run_cli("clean", self.src)
        out = self.path("form.clean.pdf")
        self.assertEqual(read_bytes(out).count(b"%%EOF"), 1)
        with pikepdf.open(self.src) as old, pikepdf.open(out) as new:
            self.assertNotEqual(bytes(old.trailer["/ID"][0]),
                                bytes(new.trailer["/ID"][0]))
            annots = new.pages[0].obj.Annots
            self.assertEqual(str(annots[0].T), "Author")
            self.assertNotIn("/M", annots[0])
            self.assertNotIn("/Info", new.trailer)
            self.assertNotIn("/Thumb", new.pages[0].obj)
            self.assertNotIn("/PieceInfo", new.pages[0].obj)
            self.assertNotIn("/Metadata", new.Root)

    def test_page_count_and_text_unchanged(self):
        if pdftotext(self.src) is None:
            self.skipTest("pdftotext not installed")
        run_cli("clean", self.src)
        out = self.path("form.clean.pdf")
        self.assertEqual(pdftotext(self.src), pdftotext(out))
        with pikepdf.open(self.src) as a, pikepdf.open(out) as b:
            self.assertEqual(len(a.pages), len(b.pages))

    def test_rescan_of_copy_is_clean(self):
        run_cli("clean", self.src)
        r = run_cli("scan", self.path("form.clean.pdf"))
        self.assertEqual(r.returncode, 0, r.stdout.decode())
        self.assertIn("Nothing to remove", r.stdout.decode())

    def test_force_refuses_then_replaces(self):
        run_cli("clean", self.src)
        r = run_cli("clean", self.src)
        self.assertEqual(r.returncode, 2)
        self.assertIn("--force", r.stderr.decode())
        self.assertEqual(run_cli("clean", "--force", self.src).returncode, 0)

    def test_nothing_to_remove_writes_no_copy(self):
        run_cli("clean", self.src)
        copy = self.path("form.clean.pdf")
        r = run_cli("clean", copy)
        self.assertEqual(r.returncode, 0, r.stderr.decode())
        self.assertIn("Nothing to remove", r.stdout.decode())
        self.assertFalse(os.path.exists(self.path("form.clean.clean.pdf")))


class PdfIncrementalTests(PdfBase):
    def test_old_values_gone_after_incremental_update(self):
        src = add_incremental(make_pdf(self.path("incr.pdf")),
                              "Incremental Secret Title")
        raw = read_bytes(src)
        for mark in MARKS + INCR_MARKS:
            self.assertIn(mark, raw)  # sanity: the old values are in the file
        self.assertGreater(raw.count(b"%%EOF"), 1)
        r = run_cli("clean", src)
        self.assertEqual(r.returncode, 0, r.stderr.decode())
        out = self.path("incr.clean.pdf")
        plain = decompressed(out)
        raw_out = read_bytes(out)
        for mark in MARKS + INCR_MARKS:
            self.assertNotIn(mark, raw_out)
            self.assertNotIn(mark, plain)
        self.assertEqual(raw_out.count(b"%%EOF"), 1)


class PdfErrorTests(PdfBase):
    def assert_error_writes_nothing(self, src, expect):
        for cmd in ("scan", "clean"):
            r = run_cli(cmd, src)
            self.assertEqual(r.returncode, 2, r.stdout.decode())
            self.assertIn(expect, r.stderr.decode())
        self.assertFalse(os.path.exists(self.path("bad.clean.pdf")))

    def test_encrypted_is_error(self):
        src = make_pdf(self.path("bad.pdf"), encrypted=True)
        self.assert_error_writes_nothing(src, "encrypted PDF")

    def test_corrupt_is_error(self):
        src = self.path("bad.pdf")
        with open(src, "wb") as fh:
            fh.write(b"%PDF-1.4\nnot really a pdf at all")
        self.assert_error_writes_nothing(src, "corrupt PDF")

    def test_signed_refused_unless_forced(self):
        src = make_pdf(self.path("signed.pdf"), signed=True)
        r = run_cli("scan", src)
        self.assertIn("digital signature", r.stdout.decode())
        r = run_cli("clean", src)
        self.assertEqual(r.returncode, 2)
        self.assertIn("--force-signed", r.stderr.decode())
        self.assertFalse(os.path.exists(self.path("signed.clean.pdf")))
        r = run_cli("clean", "--force-signed", src)
        self.assertEqual(r.returncode, 0, r.stderr.decode())


def load_textclean():
    sys.path.insert(0, HERE)
    import textclean
    return textclean


class PdfHelperTests(unittest.TestCase):
    def test_hidden_text_is_reported_not_removable(self):
        textclean = load_textclean()
        rows, notes = textclean.pdf_hidden_rows("a\u200bb\u00a0c")
        self.assertEqual(notes, [])
        self.assertTrue(rows)
        self.assertTrue(all(r["action"] == "reported" for r in rows))
        self.assertEqual(textclean.removable_count(rows), 0)

    def test_missing_pdftotext_is_noted(self):
        textclean = load_textclean()
        rows, notes = textclean.pdf_hidden_rows(None)
        self.assertEqual(rows, [])
        self.assertIn("pdftotext not found", notes[0])

    def test_plain_python3_reexecs_into_venv(self):
        system = shutil.which("python3")
        if system is None:
            self.skipTest("no python3 on PATH")
        tmp = tempfile.mkdtemp(prefix="textclean-reexec-")
        self.addCleanup(shutil.rmtree, tmp, True)
        src = make_pdf(os.path.join(tmp, "x.pdf"))
        r = subprocess.run([system, SCRIPT, "scan", src], capture_output=True,
                           timeout=300, check=False)
        self.assertEqual(r.returncode, 1, r.stderr.decode())


if __name__ == "__main__":
    unittest.main()
