"""Characterization tests for delegate.py: everything checkable without Antigravity."""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import delegate

QUOTA = {("Gemini", "week"): (90, ""), ("Gemini", "5h"): (90, ""),
         ("Claude", "week"): (80, ""), ("Claude", "5h"): (80, "")}
GOOD = {"status": "SUCCESS", "response": "built it", "conversation_id": "c1"}


def run_main(argv):
    out = io.StringIO()
    code = None
    with mock.patch.object(sys, "argv", ["delegate.py", *argv]), \
            contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        try:
            code = delegate.main()
        except SystemExit as exc:
            code = exc.code
    return code, out.getvalue()


class CliTest(unittest.TestCase):
    def test_help(self):
        code, out = run_main(["--help"])
        self.assertEqual(code, 0)
        for flag in ("--claude", "--dir", "--task", "--test", "--gate", "--rounds",
                     "--model", "--minutes", "--no-review"):
            self.assertIn(flag, out)

    def test_bad_action(self):
        code, out = run_main(["bogus"])
        self.assertEqual(code, 2)
        self.assertIn("invalid choice", out)

    def test_missing_dir_and_task(self):
        code, out = run_main([])
        self.assertEqual(code, 2)
        self.assertIn("--dir and --task are required", out)
        code, out = run_main(["--dir", "/x"])
        self.assertEqual(code, 2)
        self.assertIn("--dir and --task are required", out)

    def test_quota_action(self):
        with mock.patch.object(delegate, "quota", return_value=QUOTA):
            code, out = run_main(["quota"])
        self.assertEqual(code, 0)
        self.assertEqual(out, delegate.quota_line(QUOTA) + "\n")
        self.assertIn("Gemini week 90% (resets not started)", out)


class PlanTest(unittest.TestCase):
    def plan(self, claude):
        argv = ["plan"] + (["--claude", claude] if claude else [])
        with mock.patch.object(delegate, "quota", return_value=QUOTA):
            return run_main(argv)

    def test_plan_without_claude(self):
        code, out = self.plan(None)
        lines = out.splitlines()
        self.assertEqual(code, 0)
        self.assertTrue(lines[0].startswith("MODE: "))
        self.assertTrue(lines[1].startswith("Why: "))
        self.assertEqual(lines[2], "Antigravity: " + delegate.quota_line(QUOTA))
        self.assertEqual(len(lines), 3)

    def test_plan_with_claude(self):
        code, out = self.plan("10,2099-01-01T00:00:00Z,10,2099-01-01T00:00:00Z")
        lines = out.splitlines()
        self.assertEqual(code, 0)
        self.assertEqual(len(lines), 4)
        self.assertTrue(lines[2].startswith("Claude: week 90% left ("))
        self.assertTrue(lines[2].endswith("5h 90% left"))

    def test_plan_bad_claude(self):
        code, out = self.plan("1,2")
        self.assertEqual(code, 2)
        self.assertEqual(out, "REFUSED: --claude needs: week % used, week reset, 5h % used, 5h reset\n")

    def test_plan_none_mode(self):
        low = {**QUOTA, ("Gemini", "5h"): (1, "")}
        with mock.patch.object(delegate, "quota", return_value=low):
            _code, out = run_main(["plan"])
        self.assertIn("MODE: NONE - ", out)
        self.assertIn("Why: Antigravity 5-hour limit is used up", out)


class HelperTest(unittest.TestCase):
    def test_quota_line_and_has_quota(self):
        self.assertEqual(delegate.quota_line({}), "unknown")
        self.assertTrue(delegate.has_quota(QUOTA, "Gemini"))
        self.assertFalse(delegate.has_quota({("Gemini", "5h"): (4, "")}, "Gemini"))

    def test_local(self):
        self.assertEqual(delegate.local(""), "not started")

    def test_matches_and_changes(self):
        self.assertTrue(delegate.matches("a/b/.env", delegate.SECRET_NAMES))
        self.assertTrue(delegate.matches("x/test_a.py", delegate.TEST_NAMES))
        self.assertFalse(delegate.matches("x/a.py", delegate.TEST_NAMES))
        self.assertEqual(delegate.changes({"a": 1, "b": 1, "c": 1}, {"b": 2, "c": 1, "d": 1}),
                         (["d"], ["b"], ["a"]))

    def test_sandbox_profile(self):
        text = delegate.sandbox_profile(Path("/some/root"))
        self.assertIn('(subpath "/some/root")', text)
        self.assertIn("(deny network*)", text)

    def test_snapshot_skips_dirs(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "a.txt").write_text("x")
            (root / "__pycache__").mkdir()
            (root / "__pycache__" / "b.pyc").write_text("y")
            self.assertEqual(list(delegate.snapshot(root)), ["a.txt"])

    def test_diff_text(self):
        with tempfile.TemporaryDirectory() as d:
            root, backup = Path(d, "r"), Path(d, "b")
            root.mkdir()
            backup.mkdir()
            (backup / "f").write_text("old\n")
            (root / "f").write_text("new\n")
            text = delegate.diff_text(root, backup, ["f"])
            self.assertIn("-old", text)
            self.assertIn("+new", text)

    def test_refuse(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(SystemExit) as cm:
            delegate.refuse("nope")
        self.assertEqual((cm.exception.code, out.getvalue()), (2, "REFUSED: nope\n"))

    def test_run_agy_command(self):
        done = mock.Mock(stdout=json.dumps({"status": "SUCCESS"}), stderr="")
        with mock.patch.object(delegate.subprocess, "run", return_value=done) as run:
            result = delegate.run_agy("/r", "P", "m", 3, conversation="cv")
        self.assertEqual(result, {"status": "SUCCESS"})
        self.assertEqual(run.call_args.args[0], [
            delegate.AGY, "-p", "P", "--model", "m", "--mode", "accept-edits", "--sandbox",
            "--output-format", "json", "--print-timeout", "3m", "--conversation", "cv"])
        self.assertEqual(run.call_args.kwargs["timeout"], 240)

    def test_run_test_command(self):
        done = mock.Mock(returncode=1, stdout="out", stderr="err")
        with mock.patch.object(delegate.subprocess, "run", return_value=done) as run:
            result = delegate.run_test(Path("/r"), "pytest", 2)
        self.assertEqual(result, (False, "outerr"))
        cmd = run.call_args.args[0]
        self.assertEqual((cmd[0], cmd[1], cmd[3:]), ("sandbox-exec", "-p", ["/bin/zsh", "-c", "pytest"]))


class MainFlowTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.root = self.tmp / "proj"
        self.root.mkdir()
        (self.root / "keep.txt").write_text("1")
        self.backups = self.tmp / "backups"
        self.backups.mkdir()
        brief = self.tmp / "brief.md"
        brief.write_text("BRIEF TEXT")
        gate = self.tmp / "gate.py"
        gate.write_text("")
        self.patches = [
            mock.patch.object(delegate, "BACKUPS", self.backups),
            mock.patch.object(delegate, "CODING_BRIEF", brief),
            mock.patch.object(delegate, "GATE", gate),
            mock.patch.object(delegate, "sync"),
            mock.patch.object(delegate, "check_folder"),
            mock.patch.object(delegate, "quota", return_value=QUOTA),
            mock.patch.object(delegate.time, "strftime", return_value="STAMP"),
        ]
        for p in self.patches:
            p.start()
            self.addCleanup(p.stop)
        self.gate = gate
        self.calls = []

    def agy(self, replies, edit=True):
        replies = list(replies)

        def fake(root, prompt, model, minutes, mode="accept-edits", conversation=None):
            self.calls.append((prompt, model, minutes, mode, conversation))
            if edit and len(self.calls) == 1:
                (Path(root) / "new.txt").write_text("n")
            return replies.pop(0)
        return mock.patch.object(delegate, "run_agy", side_effect=fake)

    def run_it(self, extra, replies, tests=(), edit=True):
        argv = ["--dir", str(self.root), "--task", "do it", *extra]
        with self.agy(replies, edit), \
                mock.patch.object(delegate, "run_test", side_effect=list(tests)) as rt:
            code, out = run_main(argv)
        self.rt = rt
        return code, out

    def test_done_with_gate(self):
        review = {"status": "SUCCESS", "response": "fine\nVERDICT: OK"}
        code, out = self.run_it(["--test", "pytest", "--gate"], [GOOD, review], [(True, "ok!")])
        self.assertEqual(code, 0)
        gate_cmd = f'python3 "{self.gate}" "{self.root}"'
        self.assertEqual(self.rt.call_args.args, (self.root, f"pytest && {gate_cmd}", 20))
        prompt = self.calls[0][0]
        self.assertTrue(prompt.startswith("DELEGATED TASK\ndo it\n\nRules: work only in this folder."))
        self.assertIn("\n\nCODING STANDARDS (checked automatically):\nBRIEF TEXT", prompt)
        self.assertTrue(prompt.endswith(f"\nThe caller will check your work with: pytest && {gate_cmd}"))
        self.assertEqual(self.calls[1][3:], ("plan", None))
        self.assertEqual(self.calls[1][1], delegate.REVIEW_MODEL)
        self.assertIn("The caller already ran", self.calls[1][0])
        self.assertIn("DIFF:\n", self.calls[1][0])
        lines = out.splitlines()
        self.assertEqual(lines[0], "RESULT: DONE")
        self.assertEqual(lines[1], "Tests: PASS; fix rounds: 0")
        self.assertIn("Test output (tail):\nok!", out)
        self.assertIn("Files: 1 added, 0 edited, 0 removed\n   new.txt\n", out)
        self.assertIn("Builder report: built it\n", out)
        self.assertIn(f"Review ({delegate.REVIEW_MODEL}):\nfine\nVERDICT: OK\n", out)
        self.assertIn("Quota left: ", out)
        log_path = self.backups / "proj-STAMP.log.json"
        self.assertIn(f"Backup: {self.backups / 'proj-STAMP'}\nFull log: {log_path}", out)
        self.assertEqual([s["step"] for s in json.loads(log_path.read_text())], ["build", "review"])
        self.assertTrue((self.backups / "proj-STAMP" / "keep.txt").exists())

    def test_gate_without_test_and_task_file(self):
        code, _out = self.run_it(["--gate", "--no-review"], [GOOD], [(True, "")])
        self.assertEqual(code, 0)
        gate_cmd = f'python3 "{self.gate}" "{self.root}"'
        self.assertEqual(self.rt.call_args.args[1], gate_cmd)

    def test_task_from_file(self):
        task = self.tmp / "task.txt"
        task.write_text("from file")
        argv = ["--dir", str(self.root), "--task", f"@{task}", "--no-review"]
        with self.agy([GOOD], edit=False):
            run_main(argv)
        self.assertTrue(self.calls[0][0].startswith("DELEGATED TASK\nfrom file\n"))
        self.assertNotIn("The caller will check", self.calls[0][0])

    def test_fix_round_and_failure(self):
        fix = {"status": "SUCCESS", "response": "x"}
        code, out = self.run_it(["--test", "t", "--no-review", "--rounds", "1"],
                                [GOOD, fix], [(False, "bad1"), (False, "bad2")])
        self.assertEqual(code, 1)
        self.assertEqual(self.calls[1][4], "c1")
        self.assertIn("bad1", self.calls[1][0])
        self.assertTrue(self.calls[1][0].startswith("DELEGATED TASK\nThe test command failed."))
        lines = out.splitlines()
        self.assertEqual(lines[:3], ["RESULT: NEEDS ATTENTION", " - tests still failing",
                                     "Tests: FAIL; fix rounds: 1"])
        self.assertIn("Test output (tail):\nbad2", out)
        self.assertIn("Review (-):\nskipped", out)

    def test_no_change_and_denied(self):
        res = {"status": "SUCCESS", "denied_actions": [{"action": "rm"}, {"action": "ls"}]}
        code, out = self.run_it([], [res], edit=False)
        self.assertEqual(code, 1)
        self.assertIn(" - no files changed", out)
        self.assertIn("Tests: none given (unverified); fix rounds: 0", out)
        self.assertIn("Builder report: (empty)", out)
        self.assertIn("Blocked actions: ls, rm", out)

    def test_build_error_and_reviewer_concerns(self):
        bad = {"status": "ERROR", "error": "boom"}
        review = {"status": "SUCCESS", "response": "meh\nVERDICT: CONCERNS"}
        code, out = self.run_it([], [bad, review])
        self.assertEqual(code, 1)
        self.assertIn(" - build run ERROR: boom", out)
        self.assertIn(" - reviewer did not clear it", out)

    def test_quota_refusal(self):
        low = {**QUOTA, ("Gemini", "week"): (2, "")}
        with mock.patch.object(delegate, "quota", return_value=low):
            code, out = run_main(["--dir", str(self.root), "--task", "t"])
        self.assertEqual(code, 2)
        self.assertTrue(out.startswith("REFUSED: Antigravity Gemini quota is nearly used up ("))


class ReuseIndexTest(unittest.TestCase):
    @unittest.skipUnless(delegate.REUSE_MAP.is_file(), "reuse-map is not beside this folder")
    def test_brief_lists_existing_code_only_when_there_is_some(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.assertEqual(delegate.reuse_index(root), "")
            (root / "money.py").write_text("def format_money(value):\n    return value\n")
            prompt = delegate.build_prompt("t", None, index=delegate.reuse_index(root))
        self.assertIn("EXISTING CODE", prompt)
        self.assertIn("format_money", prompt)
        self.assertNotIn("EXISTING CODE", delegate.build_prompt("t", None))


class ExtractedFunctionsTest(unittest.TestCase):
    def test_reviewer_model_defaults_and_override(self):
        low_claude = {**QUOTA, ("Claude", "5h"): (2, "")}
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("AGY_REVIEW_MODEL", None)
            with mock.patch.object(delegate, "REVIEW_MODEL", delegate.DEFAULT_REVIEW_MODEL):
                self.assertEqual(delegate.reviewer_model(QUOTA, "build-m"),
                                 delegate.DEFAULT_REVIEW_MODEL)
                self.assertEqual(delegate.reviewer_model(low_claude, "build-m"), "build-m")
        with mock.patch.dict(os.environ, {"AGY_REVIEW_MODEL": "custom-rev"}):
            self.assertEqual(delegate.reviewer_model(low_claude, "build-m"), "custom-rev")

    def test_prepare_task_checks_and_gate(self):
        with tempfile.TemporaryDirectory() as d:
            tmp = Path(d).resolve()
            proj = tmp / "proj"
            proj.mkdir()
            task_file = tmp / "task.txt"
            task_file.write_text("from file")
            gate = tmp / "gate.py"
            gate.write_text("")
            parser = delegate.build_parser()
            args = parser.parse_args(["--dir", str(proj), "--task", f"@{task_file}",
                                      "--test", "pytest", "--gate"])
            with mock.patch.object(delegate, "GATE", gate), \
                    mock.patch.object(delegate, "check_folder") as cf, \
                    mock.patch.object(delegate, "sync") as sy, \
                    mock.patch.object(delegate, "quota", return_value=QUOTA):
                root, task = delegate.prepare_task(args, parser)
            self.assertEqual(root, proj)
            self.assertEqual(task, "from file")
            self.assertEqual(args.test, f'pytest && python3 "{gate}" "{proj}"')
            cf.assert_called_once_with(proj)
            sy.assert_called_once_with()

    def test_make_backup_skips_ignored_dirs(self):
        with tempfile.TemporaryDirectory() as d:
            tmp = Path(d).resolve()
            proj = tmp / "proj"
            proj.mkdir()
            (proj / "a.txt").write_text("hi")
            (proj / "__pycache__").mkdir()
            (proj / "__pycache__" / "x.pyc").write_text("no")
            backups = tmp / "backups"
            with mock.patch.object(delegate, "BACKUPS", backups), \
                    mock.patch.object(delegate.time, "strftime", return_value="T1"):
                backup = delegate.make_backup(proj)
            self.assertEqual(backup, backups / "proj-T1")
            self.assertTrue((backup / "a.txt").exists())
            self.assertFalse((backup / "__pycache__").exists())

    def test_run_build_and_tests(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            args = delegate.build_parser().parse_args(["--dir", str(root), "--task", "t", "--test", "pt"])
            log = []
            build_reply = {"status": "SUCCESS", "conversation_id": "c1",
                           "denied_actions": [{"action": "rm"}]}
            with mock.patch.object(delegate, "reuse_index", return_value=""), \
                    mock.patch.object(delegate, "run_agy", return_value=build_reply), \
                    mock.patch.object(delegate, "check_and_fix",
                                      return_value=(True, "ok", 1, ["ls"])) as caf:
                run = delegate.run_build_and_tests(root, args, "t", {"a.py": "h"}, root / "bk", log)
            caf.assert_called_once()
            self.assertTrue(run["passed"])
            self.assertEqual(run["fixes"], 1)
            self.assertEqual(run["denied"], ["rm", "ls"])
            self.assertEqual(log, [{"step": "build", "result": build_reply}])


if __name__ == "__main__":
    unittest.main()
