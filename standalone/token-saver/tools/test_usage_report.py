"""Checks for the parts of usage_report.py that differ between systems. Uses made-up data only."""
import json
import ntpath
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import usage_report  # noqa: E402


class Names(unittest.TestCase):
    def check(self, home, root, folder, join):
        with mock.patch.object(usage_report, "ROOT", root), \
                mock.patch("os.path.expanduser", return_value=home):
            return usage_report.project_of(join(root, folder, "abc.jsonl"))

    def test_mac_home_is_dropped(self):
        name = self.check("/Users/name.x", "/Users/name.x/.claude/projects", "-Users-name-x-my-app", os.path.join)
        self.assertEqual(name, "my-app")

    def test_windows_home_is_dropped(self):
        root = "C:\\Users\\a b\\.claude\\projects"
        with mock.patch("os.path.relpath", ntpath.relpath), mock.patch("os.sep", "\\"):
            name = self.check("C:\\Users\\a b", root, "C--Users-a-b-my-app", ntpath.join)
        self.assertEqual(name, "my-app")

    def test_temporary_sessions_are_left_out(self):
        self.assertTrue(usage_report.is_test("x/C--Users-a-AppData-Local-Temp-t1/a.jsonl"))
        self.assertTrue(usage_report.is_test("x/-private-tmp-t1/a.jsonl"))
        self.assertFalse(usage_report.is_test("x/-Users-a-my-app/a.jsonl"))


class WholeReport(unittest.TestCase):
    def test_runs_on_a_made_up_history_with_an_ascii_console(self):
        with tempfile.TemporaryDirectory() as config:
            folder = os.path.join(config, "projects", "-work-caf\u00e9")
            os.makedirs(folder)
            now = usage_report.dt.datetime.now(usage_report.dt.timezone.utc).isoformat()
            rows = [{"type": "user", "timestamp": now, "message": {"content": "hello"}},
                    {"type": "assistant", "timestamp": now,
                     "message": {"id": "m1", "usage": {"input_tokens": 10, "output_tokens": 5,
                                                       "cache_read_input_tokens": 1000}}}]
            with open(os.path.join(folder, "s1.jsonl"), "w", encoding="utf-8") as handle:
                handle.write("\n".join(map(json.dumps, rows)))
            done = subprocess.run([sys.executable, os.path.join(HERE, "usage_report.py")], capture_output=True,
                                  env={**os.environ, "CLAUDE_CONFIG_DIR": config, "PYTHONIOENCODING": "ascii"})
            self.assertEqual(done.returncode, 0, done.stderr.decode(errors="replace"))
            self.assertIn("1 messages typed", done.stdout.decode("utf-8"))
            self.assertIn("caf\u00e9", done.stdout.decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
