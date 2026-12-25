import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import pull


def make_report(report_id, app="cards", time="2026-12-22T12:00:00Z"):
    return {
        "schema": 1,
        "id": report_id,
        "time": time,
        "app": app,
        "version": "1.0.0",
        "platform": "android",
        "note": "ok",
    }


class PullFixTests(unittest.TestCase):
    def test_is_safe_member_path_rejects_dot_and_double_slash(self):
        self.assertTrue(pull.is_safe_member_path("20261222-120000-ab12/"))
        self.assertFalse(pull.is_safe_member_path("a/./report.json"))
        self.assertFalse(pull.is_safe_member_path("a//report.json"))

    def test_pull_enforces_actual_decompressed_zip_budget(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rid = "20261222-120000-aa01"
            zpath = root / "bomb.zip"
            with zipfile.ZipFile(zpath, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                zf.writestr(f"{rid}/report.json", json.dumps(make_report(rid)))
                zf.writestr(f"{rid}/page.html", "a" * 2048)

            with mock.patch.object(pull, "MAX_ZIP_BYTES", 512), self.assertRaises(ValueError):
                pull.pull([zpath], dest=root / "dest")

    def test_write_index_skips_symlinks_and_sanitizes_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app_dir = root / "cards"
            app_dir.mkdir()
            rid = "20261222-120000-aa01"
            rdir = app_dir / rid
            rdir.mkdir()
            bad = make_report("../evil")
            (rdir / "report.json").write_text(json.dumps(bad), encoding="utf-8")

            outside = root / "outside"
            outside.mkdir()
            (outside / "report.json").write_text(
                json.dumps(make_report("20261222-120100-bb02")), encoding="utf-8"
            )
            (app_dir / "20261222-120100-bb02").symlink_to(outside, target_is_directory=True)

            index_path = pull.write_index(app_dir)
            entries = json.loads(index_path.read_text(encoding="utf-8"))
            self.assertEqual(len(entries), 1)
            self.assertEqual(entries[0]["id"], rid)


if __name__ == "__main__":
    unittest.main()
