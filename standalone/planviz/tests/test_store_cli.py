import contextlib
import io
import json
import os
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import pvcli
import pvstore
import support
from pvmodel import PlanError


def run_pv(folder: Path, *args: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = pvcli.main(["--file", str(folder / "plan.json"), *args])
    return code, out.getvalue(), err.getvalue()


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)

    def test_save_and_load_roundtrip(self):
        path = self.dir / "plan.json"
        pvstore.save_plan(path, support.small_plan())
        self.assertEqual(pvstore.load_plan(path)["project"], "Shop")
        self.assertEqual([p.name for p in self.dir.iterdir()], ["plan.json"])

    def test_invalid_plan_is_refused_and_old_file_untouched(self):
        path = self.dir / "plan.json"
        pvstore.save_plan(path, support.small_plan())
        before = path.read_text()
        bad = support.small_plan()
        bad["phases"][0]["steps"][0]["status"] = "nope"
        with self.assertRaises(PlanError):
            pvstore.save_plan(path, bad)
        self.assertEqual(path.read_text(), before)

    def test_corrupt_files_are_rejected(self):
        path = self.dir / "plan.json"
        path.write_text("{not json")
        with self.assertRaises(PlanError):
            pvstore.load_plan(path)
        path.write_text(json.dumps({"project": "x"}))
        with self.assertRaises(PlanError):
            pvstore.load_plan(path)
        with self.assertRaises(PlanError):
            pvstore.load_plan(self.dir / "missing.json")

    def test_failed_write_leaves_original_and_no_temp(self):
        path = self.dir / "plan.json"
        pvstore.save_plan(path, support.small_plan())
        before = path.read_text()
        with mock.patch("pvstore.os.replace", side_effect=OSError("disk")), self.assertRaises(OSError):
            pvstore.save_plan(path, support.small_plan())
        self.assertEqual(path.read_text(), before)
        self.assertEqual([p.name for p in self.dir.iterdir()], ["plan.json"])

    def test_zip_contains_files_and_uses_no_network(self):
        (self.dir / "plan.html").write_text("<html></html>")
        (self.dir / "plan.json").write_text("{}")
        import socket
        with mock.patch.object(socket.socket, "connect", side_effect=AssertionError("network used")):
            target = pvstore.make_zip(self.dir, ["plan.html", "plan.json"])
        with zipfile.ZipFile(target) as z:
            self.assertEqual(sorted(z.namelist()), ["plan.html", "plan.json"])


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)
        run_pv(self.dir, "init", "Shop", "Build the shop")

    def test_mutating_commands_print_one_line_and_rebuild_html(self):
        for args in (("phase", "add", "Setup"), ("step", "add", "P1", "Scaffold"), ("start", "S1"),
                     ("decide", "DB?", "--recommended", "A"), ("answer", "D1", "go with A")):
            code, out, err = run_pv(self.dir, *args)
            self.assertEqual((code, err), (0, ""))
            self.assertEqual(len(out.strip().splitlines()), 1, args)
        self.assertTrue((self.dir / "plan.html").exists())

    def test_done_stamps_and_check_detects_stale(self):
        (self.dir / "a.txt").write_text("one")
        run_pv(self.dir, "phase", "add", "Setup")
        run_pv(self.dir, "step", "add", "P1", "Scaffold")
        run_pv(self.dir, "done", "S1", "--did", "d", "--result", "r", "--evidence", "abc123", "--touched", "a.txt")
        self.assertIn("nothing stale", run_pv(self.dir, "check")[1])
        (self.dir / "a.txt").write_text("two")
        self.assertIn("STALE S1", run_pv(self.dir, "check")[1])
        self.assertIn("worth re-checking", (self.dir / "plan.html").read_text() if run_pv(self.dir, "build")[0] == 0 else "")

    def test_check_reports_overdue(self):
        run_pv(self.dir, "decide", "Q?", "--recommended", "A", "--risk", "reversible", "--default-at", "2020-01-01T00:00:00")
        self.assertIn("OVERDUE D1", run_pv(self.dir, "check")[1])

    def test_cap_error_reports_and_does_not_change_file(self):
        run_pv(self.dir, "phase", "add", "Setup")
        before = (self.dir / "plan.json").read_text()
        code, _, err = run_pv(self.dir, "step", "add", "P1", "x" * 130)
        self.assertEqual(code, 1)
        self.assertIn("limit 120", err)
        self.assertEqual((self.dir / "plan.json").read_text(), before)

    def test_supersede_and_brief(self):
        run_pv(self.dir, "decide", "A?", "--recommended", "A")
        run_pv(self.dir, "decide", "A again?", "--recommended", "B")
        self.assertEqual(run_pv(self.dir, "supersede", "D1", "--by", "D2")[1].strip(), "D1 replaced by D2")
        brief = run_pv(self.dir, "brief")[1]
        self.assertIn("D2:", brief)
        self.assertNotIn("D1:", brief)

    def test_share_makes_local_zip_and_prints_path(self):
        code, out, _ = run_pv(self.dir, "share")
        self.assertEqual(code, 0)
        self.assertIn("plan-share.zip", out)
        self.assertTrue((self.dir / "plan-share.zip").exists())

    def test_init_refuses_overwrite_and_env_var_file(self):
        self.assertEqual(run_pv(self.dir, "init", "X", "Y")[0], 1)
        other = self.dir / "other.json"
        with mock.patch.dict(os.environ, {"PV_FILE": str(other)}):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(pvcli.main(["init", "E", "env"]), 0)
        self.assertTrue(other.exists())


if __name__ == "__main__":
    unittest.main()
