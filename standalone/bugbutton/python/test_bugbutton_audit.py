import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path

import bugbutton


class AuditTests(unittest.TestCase):
    def tearDown(self) -> None:
        bugbutton.reset()

    def test_passwords_and_personal_details_are_removed(self) -> None:
        self.assertEqual(bugbutton.redact_string("postgres://u:hunter2@h/db"), "postgres://[removed]@h/db")
        text = bugbutton.redact_string("mail a.b@example.com call +1 555 123 4567 in /Users/name/x at 2026-12-23 08:25:00")
        self.assertEqual(text, "mail [removed] call [removed] in ~/x at 2026-12-23 08:25:00")

    def test_a_crash_in_a_thread_is_recorded(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            seen: list[object] = []
            old = threading.excepthook
            threading.excepthook = seen.append
            try:
                bugbutton.install("t", "1", base_dir=folder)
                worker = threading.Thread(target=lambda: sys.modules["no such module"])
                worker.start()
                worker.join()
                reports = list(Path(folder).rglob("report.json"))
                self.assertEqual(len(reports), 1)
                self.assertIn("thread", json.loads(reports[0].read_text(encoding="utf-8"))["note"])
                self.assertEqual(len(seen), 1)
            finally:
                bugbutton.reset()
                threading.excepthook = old


if __name__ == "__main__":
    unittest.main()
