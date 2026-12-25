import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import bugbutton


class BugButtonPythonTests(unittest.TestCase):
    def setUp(self):
        bugbutton.reset()

    def tearDown(self):
        bugbutton.reset()

    def test_redact_nested_keys_and_cycles(self):
        data = {
            "ok": "yes",
            "apiKey": "123",
            "nested": [{"DB_PASSWORD": "pw", "session_cookie": "c", "Authorization": "Bearer z"}],
        }
        data["loop"] = data
        out = bugbutton.redact(data)
        self.assertEqual(out["ok"], "yes")
        self.assertEqual(out["apiKey"], "[removed]")
        self.assertEqual(out["nested"][0]["DB_PASSWORD"], "[removed]")
        self.assertEqual(out["nested"][0]["session_cookie"], "[removed]")
        self.assertEqual(out["nested"][0]["Authorization"], "[removed]")
        self.assertEqual(out["loop"], "[circular]")

    def test_caps_state_actions_logs_and_report(self):
        raw = {
            "id": "20261222-120000-abcd",
            "time": "2026-12-22T12:00:00Z",
            "app": "demo",
            "version": "1.0",
            "platform": "python",
            "note": "big",
            "state": {"blob": "x" * (bugbutton.MAX_STATE_BYTES + 1000)},
            "actions": [{"t": "t", "name": f"a{i}", "detail": None} for i in range(65)],
            "logs": [f"l{i}:" + ("y" * 2500) for i in range(320)],
        }
        capped = bugbutton.cap_report(raw)
        self.assertEqual(len(capped["actions"]), bugbutton.MAX_ACTIONS)
        self.assertLessEqual(len(capped["logs"]), bugbutton.MAX_LOGS)
        for line in capped["logs"]:
            self.assertLessEqual(len(line.encode("utf-8")), bugbutton.MAX_LOG_LINE_BYTES)
        self.assertTrue(capped["state"]["_truncated"])
        self.assertIn("state", capped["truncated"])
        self.assertIn("actions", capped["truncated"])
        self.assertIn("logs", capped["truncated"])
        self.assertLessEqual(len(json.dumps(capped).encode("utf-8")), bugbutton.MAX_REPORT_BYTES)

    def test_report_writes_folder_redacts_env_and_records_state_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            def broken_state():
                raise RuntimeError("boom")

            with mock.patch.dict(os.environ, {"MY_SECRET_TOKEN": "top-secret", "SAFE_VAR": "hello"}):
                bugbutton.install("demo", "0.2.0", get_state=broken_state, base_dir=tmp)
                bugbutton.log("clicked", {"token": "abc", "count": 3})
                folder = bugbutton.report("manual note")

            report_file = folder / "report.json"
            self.assertTrue(report_file.is_file())
            data = json.loads(report_file.read_text(encoding="utf-8"))
            self.assertEqual(data["schema"], 1)
            self.assertTrue(bugbutton.is_valid_id(data["id"]))
            self.assertEqual(data["platform"], "python")
            self.assertEqual(data["note"], "manual note")
            self.assertEqual(data["actions"][0]["detail"]["token"], "[removed]")
            self.assertNotIn("top-secret", json.dumps(data))
            self.assertEqual(sorted(data["device"]), ["os", "python", "script", "traceback"])
            self.assertTrue(any("boom" in err for err in data["capture_errors"]))

    def test_install_hooks_excepthook_and_delegates(self):
        with tempfile.TemporaryDirectory() as tmp:
            called = []
            prev = sys.excepthook
            try:
                def record_hook(_exc_type, exc_value, _exc_tb):
                    called.append(exc_value)

                sys.excepthook = record_hook
                bugbutton.install("hookapp", "1.0.0", base_dir=tmp)
                try:
                    raise ValueError("uncaught test")
                except ValueError:
                    exc_info = sys.exc_info()
                    sys.excepthook(*exc_info)
                self.assertEqual(len(called), 1)
                app_dir = Path(tmp) / "hookapp"
                folders = [p for p in app_dir.iterdir() if p.is_dir()]
                self.assertEqual(len(folders), 1)
                saved = json.loads((folders[0] / "report.json").read_text(encoding="utf-8"))
                self.assertIn("ValueError: uncaught test", saved["device"]["traceback"])
            finally:
                bugbutton.reset()
                sys.excepthook = prev


if __name__ == "__main__":
    unittest.main()
