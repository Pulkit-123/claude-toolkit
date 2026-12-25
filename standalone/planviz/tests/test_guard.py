import tempfile
import unittest
from pathlib import Path

import pvguard
import support
from support import run_pv

BAD = {
    "email": "mail me at asha@example.com",
    "phone": "call +" "91 98765 43210 now",
    "key": "key sk-" + "abcdefghijklmnop1234",
    "github": "ghp_" + "abcdefghijklmnopqrstuvwx",
    "aws": "AKIA" "ABCDEFGHIJKLMNOP",
    "slack": "xoxb-" "1234567890-abcdef",
    "password": "password=hunter2",
    "private": "-----BEGIN RSA " "PRIVATE KEY-----",
    "token": "a8Fk29sLq0Zx71mNb4Vc83RtYu56HgJd",
}
OK = ["pytest: 11 passed", "commit " + "a" * 40, "a1b2c3d", "src/components/checkout_form_validation.py", "2026-12-09 launch", "Product list page"]


class ScanTests(unittest.TestCase):
    def test_bad_text_is_flagged(self):
        for name, text in BAD.items():
            self.assertTrue(pvguard.scan_text(text), name)

    def test_normal_text_is_not_flagged(self):
        for text in OK:
            self.assertEqual(pvguard.scan_text(text), [], text)

    def test_scan_skips_hashes_and_times_and_names_field(self):
        plan = support.small_plan()
        plan["phases"][0]["steps"][0]["stamp"] = {"a.py": "f" * 64}
        self.assertEqual(pvguard.scan(plan), set())
        plan["phases"][0]["steps"][0]["did"] = "email bob@example.org"
        found = pvguard.scan(plan)
        self.assertEqual(len(found), 1)
        self.assertIn("S1.did", next(iter(found)))
        self.assertNotIn("bob@example.org", next(iter(found)))


class GuardCliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)
        run_pv(self.dir, "init", "Shop", "Goal")
        run_pv(self.dir, "phase", "add", "Setup")

    def test_write_refused_without_echo_and_file_unchanged(self):
        before = (self.dir / "plan.json").read_text()
        code, out, err = run_pv(self.dir, "step", "add", "P1", "ask asha@example.com")
        self.assertEqual(code, 1)
        self.assertNotIn("asha@example.com", out + err)
        self.assertIn("allow-sensitive", err)
        self.assertEqual((self.dir / "plan.json").read_text(), before)

    def test_allow_flag_is_per_call(self):
        self.assertEqual(run_pv(self.dir, "--allow-sensitive", "test reason", "step", "add", "P1", "ask asha@example.com")[0], 0)
        self.assertEqual(run_pv(self.dir, "step", "add", "P1", "fine step")[0], 0)
        self.assertEqual(run_pv(self.dir, "step", "add", "P1", "again asha@example.com")[0], 1)

    def test_share_warns_and_rescans(self):
        code, out, _ = run_pv(self.dir, "share")
        self.assertEqual(code, 0)
        self.assertIn("anyone with the zip", out.lower())
        run_pv(self.dir, "--allow-sensitive", "test reason", "step", "add", "P1", "ask asha@example.com")
        self.assertEqual(run_pv(self.dir, "share")[0], 0)


if __name__ == "__main__":
    unittest.main()
