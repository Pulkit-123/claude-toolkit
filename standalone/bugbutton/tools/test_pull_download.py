import base64
import json
import tempfile
import unittest
from pathlib import Path

import pull


class DownloadImportTests(unittest.TestCase):
    def test_imports_the_downloaded_file(self) -> None:
        report = {"schema": 1, "id": "20261223-080000-ab12", "app": "cards"}
        shot = base64.b64encode(b"\x89PNG\r\n\x1a\nx").decode()
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "bug-reports-cards.json"
            source.write_text(json.dumps([{"report": report, "screenshot": shot, "page": "<p>x"}]), encoding="utf-8")
            dest = Path(folder) / "out"
            pull.pull([source], dest)
            target = dest / "cards" / report["id"]
            self.assertTrue((target / "screenshot.png").is_file())
            self.assertIn("Content-Security-Policy", (target / "page.html").read_text(encoding="utf-8"))

    def test_refuses_a_path_in_the_app_name(self) -> None:
        bad = {"report": {"schema": 1, "id": "20261223-080000-ab12", "app": "../x"}}
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "a.json"
            source.write_text(json.dumps([bad]), encoding="utf-8")
            with self.assertRaises(ValueError):
                pull.pull([source], Path(folder) / "out")


if __name__ == "__main__":
    unittest.main()
