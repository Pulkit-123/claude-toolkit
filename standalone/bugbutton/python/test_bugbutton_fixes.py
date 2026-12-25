import datetime as dt
import json
import tempfile
import time
import unittest
from pathlib import Path

import bugbutton


class BugButtonFixTests(unittest.TestCase):
    def setUp(self):
        bugbutton.reset()

    def tearDown(self):
        bugbutton.reset()

    def test_make_id_validates_suffix(self):
        now = dt.datetime(2026, 12, 22, 5, 6, 7, tzinfo=dt.UTC)
        self.assertEqual(bugbutton.make_id(now, "AB12"), "20261222-050607-ab12")
        for bad in ("../a", "abc", "abcde", "a_b!", 1234):
            with self.assertRaises(ValueError):
                bugbutton.make_id(now, bad)

    def test_trailing_newline_rejected(self):
        self.assertFalse(bugbutton.is_valid_id("20261222-050607-ab12\n"))
        self.assertFalse(bugbutton.is_safe_app("cards\n"))

    def test_long_hostile_text_does_not_stall(self):
        start = time.monotonic()
        for text in ("a." * 400_000, "eyJ-" * 100_000, "a." * 400_000 + " key"):
            bugbutton.redact_string(text)
        self.assertLess(time.monotonic() - start, 20)

    def test_redact_string_and_logs_and_note(self):
        jwt = "eyJ" + "hbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.signature123456"
        gh = "ghp_" + "a" * 30
        self.assertEqual(
            bugbutton.redact_string(f"Authorization: Bearer {jwt}"),
            "Authorization: [removed]",
        )
        self.assertEqual(
            bugbutton.redact_string("GET /api?api_key=secret123&page=2"),
            "GET /api?api_key=[removed]&page=2",
        )
        self.assertEqual(
            bugbutton.redact_string("Cookie: sid=abc; theme=dark"),
            "Cookie: [removed]",
        )
        self.assertEqual(
            bugbutton.redact_string(f"leaked {gh}"),
            "leaked [removed]",
        )
        self.assertEqual(bugbutton.redact_string("score=42"), "score=42")

        capped = bugbutton.cap_report(
            {
                "id": "20261222-120000-abcd",
                "time": "2026-12-22T12:00:00Z",
                "app": "demo",
                "version": "1.0",
                "note": "Bearer mysecret",
                "logs": ["Authorization: Bearer abc123", "password=hunter2"],
                "capture_errors": ["GET /x?token=xyz"],
            }
        )
        self.assertEqual(capped["note"], "Bearer [removed]")
        self.assertEqual(capped["logs"][0], "Authorization: [removed]")
        self.assertEqual(capped["logs"][1], "password=[removed]")
        self.assertEqual(capped["capture_errors"], ["GET /x?token=[removed]"])

    def test_prune_removes_sent_first_and_keeps_all_unsent(self):
        with tempfile.TemporaryDirectory() as tmp:
            app_dir = Path(tmp) / "demo"
            app_dir.mkdir()
            for i in range(52):
                rid = f"20261222-12{i:02d}00-{i:04x}"
                folder = app_dir / rid
                folder.mkdir()
                (folder / "report.json").write_text(json.dumps({"id": rid}), encoding="utf-8")
                (folder / "screenshot.png").write_bytes(b"\x89PNG\r\n\x1a\n")
                if i == 0:
                    (folder / ".sent").write_text("1", encoding="utf-8")
                else:
                    (folder / ".queued").write_text("1", encoding="utf-8")

            res = bugbutton._prune_reports(app_dir, max_reports=50)
            self.assertEqual(res["removed"], 1)
            self.assertEqual(res["dropped_screenshots"], 1)
            self.assertTrue(res["unsent_over_cap"])
            self.assertFalse((app_dir / "20261222-120000-0000").exists())
            remaining = [p for p in app_dir.iterdir() if p.is_dir()]
            self.assertEqual(len(remaining), 51)
            # Oldest unsent report kept, only its screenshot dropped.
            self.assertTrue((app_dir / "20261222-120100-0001" / "report.json").is_file())
            self.assertFalse((app_dir / "20261222-120100-0001" / "screenshot.png").exists())
            self.assertTrue((app_dir / "20261222-125100-0033" / "screenshot.png").is_file())


if __name__ == "__main__":
    unittest.main()
