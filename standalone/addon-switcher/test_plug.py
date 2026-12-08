"""Checks for plug.py with a made-up plugin list. Never calls the real claude command."""
import contextlib
import io
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import index  # noqa: E402
import plug  # noqa: E402


class Switching(unittest.TestCase):
    def run_switch(self, names, have, flags, approved=False, rebuilt=None):
        calls, out = [], io.StringIO()
        with mock.patch.object(plug, "installed", return_value={i: {} for i in have}), \
                mock.patch.object(plug, "index", return_value=[{"id": i, "ask_first": f} for i, f in flags.items()]), \
                mock.patch.object(plug, "catalogue", return_value=[]), \
                mock.patch.object(plug, "rebuild_index", return_value=rebuilt or {}), \
                mock.patch.object(plug, "claude", side_effect=lambda *a: calls.append(a) or True), \
                contextlib.redirect_stdout(out):
            plug.switch("enable", names, False, approved)
        return calls, out.getvalue()

    def test_a_missing_name_does_not_stop_the_rest(self):
        calls, out = self.run_switch(["nope", "good"], ["good@m"], {"good@m": []})
        self.assertEqual(calls, [("enable", "good@m", "--scope", "local")])
        self.assertIn("SKIPPED nope", out)

    def test_hooks_need_approval(self):
        calls, _ = self.run_switch(["h"], ["h@m"], {"h@m": ["has hooks"]})
        self.assertEqual(calls, [])
        calls, _ = self.run_switch(["h"], ["h@m"], {"h@m": ["has hooks"]}, approved=True)
        self.assertEqual(len(calls), 1)

    def test_a_plugin_newer_than_the_index_is_checked_first(self):
        calls, out = self.run_switch(["new"], ["new@m"], {}, rebuilt={"new@m": ["has hooks"]})
        self.assertEqual(calls, [])
        self.assertIn("has hooks", out)

    def test_names_with_shell_characters_are_refused(self):
        calls, out = self.run_switch(["x&calc@m"], [], {})
        self.assertEqual(calls, [])
        self.assertIn("not a plain plugin name", out)


class FindingClaude(unittest.TestCase):
    def test_uses_the_full_path_found_on_path(self):
        shim = "C:\\npm\\claude.CMD"
        with mock.patch.dict(os.environ, {}, clear=True), mock.patch("shutil.which", return_value=shim), \
                mock.patch("subprocess.run") as run:
            index.run_claude("plugin", "list")
        self.assertEqual(run.call_args[0][0], [shim, "plugin", "list"])
        self.assertEqual(run.call_args[1]["encoding"], "utf-8")

    def test_says_what_to_do_when_it_is_missing(self):
        with mock.patch.dict(os.environ, {}, clear=True), mock.patch("shutil.which", return_value=None):
            with self.assertRaises(SystemExit) as stop:
                index.run_claude("plugin", "list")
        self.assertIn("CLAUDE_BIN", str(stop.exception))


if __name__ == "__main__":
    unittest.main()
