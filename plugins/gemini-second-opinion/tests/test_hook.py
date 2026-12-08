"""Runs the hook as Claude Code does: JSON on stdin, state in CLAUDE_PLUGIN_DATA.

    uv run --no-project tests/test_hook.py
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parent.parent / "hooks" / "track_repeats.py"


class HookTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name) / "plugin data"  # not created yet, has a space

    def run_hook(self, event, tool, tool_input):
        payload = {"hook_event_name": event, "tool_name": tool, "tool_input": tool_input}
        env = dict(os.environ, CLAUDE_PLUGIN_DATA=str(self.data))
        env["PYTHONIOENCODING"] = "cp1252"  # what a Windows console would pick
        env.pop("PYTHONUTF8", None)
        done = subprocess.run(
            [sys.executable, str(HOOK)],
            input=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            capture_output=True, env=env, check=True,
        )
        return done.stdout.decode("ascii")

    def third_failure(self, tool, command):
        out = [self.run_hook("PostToolUseFailure", tool, {"command": command}) for _ in range(3)]
        self.assertEqual(out[:2], ["", ""])
        return out[2]

    def test_bash_and_powershell_reminders(self):
        for tool in ("Bash", "PowerShell"):
            out = self.third_failure(tool, "npm test -- caf\u00e9 \u2192 \u0928")
            text = json.loads(out)["hookSpecificOutput"]["additionalContext"]
            self.assertIn(f"same {tool} command", text)
            self.assertIn("\u0928", text)  # non-ASCII survived stdin decoding

    def test_read_only_powershell_is_ignored(self):
        self.assertEqual(self.third_failure("PowerShell", "Get-ChildItem x | Select-String y"), "")

    def test_successful_edit_resets_count(self):
        edit = {"file_path": r"C:\Users\x\a b.py"}
        for event in ("PostToolUseFailure",) * 2 + ("PostToolUse",) + ("PostToolUseFailure",) * 2:
            self.assertEqual(self.run_hook(event, "Edit", edit), "")
        self.assertTrue((self.data / "gemini_hook_state.json").exists())


if __name__ == "__main__":
    unittest.main()
