import json
import tempfile
import unittest
from pathlib import Path

import pull


class InertPageTest(unittest.TestCase):
    def test_pulled_page_cannot_run_scripts(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "r"
            src.mkdir()
            meta = {"schema": 1, "id": "20261222-120000-abcd", "app": "cards"}
            (src / "report.json").write_text(json.dumps(meta))
            (src / "page.html").write_text("<script>bad()</script>")
            pull.pull([src], Path(tmp) / "out")
            page = Path(tmp) / "out" / "cards" / meta["id"] / "page.html"
            self.assertTrue(page.read_text().startswith(pull.PAGE_POLICY))


if __name__ == "__main__":
    unittest.main()
