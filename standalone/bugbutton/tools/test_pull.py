import json
import stat
import tempfile
import unittest
import zipfile
from pathlib import Path

import pull


def make_report(report_id, app="cards", time="2026-12-22T12:00:00Z", note="bug"):
    return {
        "schema": 1,
        "id": report_id,
        "time": time,
        "app": app,
        "version": "1.0.0",
        "platform": "android",
        "note": note,
        "state": {},
        "actions": [],
        "logs": [],
        "device": {},
        "seed": None,
        "capture_errors": [],
        "truncated": [],
    }


class PullToolTests(unittest.TestCase):
    def test_is_safe_member_path_rejects_escapes(self):
        self.assertTrue(pull.is_safe_member_path("20261222-120000-ab12/report.json"))
        self.assertFalse(pull.is_safe_member_path("../evil.txt"))
        self.assertFalse(pull.is_safe_member_path("a/../../evil.txt"))
        self.assertFalse(pull.is_safe_member_path("/etc/passwd"))
        self.assertFalse(pull.is_safe_member_path("C:\\windows\\win.ini"))
        self.assertFalse(pull.is_safe_member_path("a\\b\\report.json"))
        self.assertFalse(pull.is_safe_member_path("a\x00b"))

    def test_pull_rejects_zip_path_traversal_and_symlinks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dest = root / "dest"
            bad_zip = root / "evil.zip"
            with zipfile.ZipFile(bad_zip, "w") as zf:
                zf.writestr("../escape.txt", "nope")
            with self.assertRaises(ValueError):
                pull.pull([bad_zip], dest=dest)
            self.assertFalse((root / "escape.txt").exists())

            sym_zip = root / "sym.zip"
            with zipfile.ZipFile(sym_zip, "w") as zf:
                info = zipfile.ZipInfo("20261222-120000-ab12/report.json")
                info.create_system = 3
                info.external_attr = (stat.S_IFLNK | 0o777) << 16
                zf.writestr(info, "/etc/passwd")
            with self.assertRaises(ValueError):
                pull.pull([sym_zip], dest=dest)

    def test_pull_extracts_valid_zip_and_folder_and_caps_index_to_50(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dest = root / "dest"
            zip_path = root / "one.zip"
            rid = "20261222-120000-aa01"
            with zipfile.ZipFile(zip_path, "w") as zf:
                zf.writestr(f"{rid}/report.json", json.dumps(make_report(rid, time="2026-12-22T12:00:00Z")))
                zf.writestr(f"{rid}/screenshot.png", b"\x89PNG\r\n\x1a\n")
                zf.writestr(f"{rid}/ignored.exe", b"nope")

            src_folder = root / "incoming"
            for i in range(55):
                fid = f"20261222-13{i:02d}00-bb{i:02x}"
                rdir = src_folder / fid
                rdir.mkdir(parents=True)
                t = f"2026-12-22T13:{i:02d}:00Z"
                (rdir / "report.json").write_text(json.dumps(make_report(fid, time=t, note=f"n{i}")), encoding="utf-8")

            indexes = pull.pull([zip_path, src_folder], dest=dest)
            self.assertIn("cards", indexes)
            extracted = dest / "cards" / rid
            self.assertTrue((extracted / "report.json").is_file())
            self.assertTrue((extracted / "screenshot.png").is_file())
            self.assertFalse((extracted / "ignored.exe").exists())

            index_data = json.loads(indexes["cards"].read_text(encoding="utf-8"))
            self.assertEqual(len(index_data), 50)
            self.assertEqual(index_data[0]["note"], "n54")
            self.assertEqual(index_data[-1]["note"], "n5")


if __name__ == "__main__":
    unittest.main()
