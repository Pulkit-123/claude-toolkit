"""Tests for silenced checks, secret scan, fix hints, and safe module execution."""

from __future__ import annotations

import importlib.util
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import gate
from checks import parse_outcome, plan_checks
from formatter import format_text
from models import (
    ADVISORY,
    FAIL,
    CheckResult,
    CheckSpec,
    GateConfig,
    safe_module_cmd,
)
from runner import run_command
from scans import scan_secrets, scan_silenced
from test_gate import FakeProbe


class TestSilencedScan(unittest.TestCase):
    """Tests for # noqa, # type: ignore, and unittest/pytest skip checks."""

    def test_flags_unexplained_comments_and_ignores_strings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "mod.py"
            lines = [
                'TEXT = "# no' + 'qa"\n',
                'TEXT2 = "# type: ' + 'ignore"\n',
                "a = 1  # no" + "qa\n",
                "b = 2  # no" + "qa: F401, E501\n",
                "c = 3  # no" + "qa: F401 - re-exported for public API\n",
                "d = 4  # type: " + "ignore\n",
                "e = 5  # type: " + "ignore[arg-type]\n",
                "f = 6  # type: " + "ignore[arg-type]  # legacy stub\n",
            ]
            target.write_text("".join(lines), encoding="utf-8")
            found = scan_silenced([target], root)
            self.assertEqual([f.line for f in found], [3, 4, 6, 7])
            self.assertEqual(
                [f.kind for f in found],
                ["noqa", "noqa", "type: ignore", "type: ignore"],
            )

    def test_flags_lowercase_space_separated_and_colonless_noqa(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "mod.py"
            lines = [
                "a = 1  # no" + "qa: f401\n",
                "b = 2  # no" + "qa: F401 E501\n",
                "c = 3  # no" + "qa E501\n",
                "d = 4  # no" + "qa: F401 E501 - needed for re-export\n",
                "e = 5  # no" + "qa E501 - line length intentional\n",
            ]
            target.write_text("".join(lines), encoding="utf-8")
            found = scan_silenced([target], root)
            self.assertEqual([f.line for f in found], [1, 2, 3])

    def test_ignores_bare_skip_names_in_non_test_code(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "parser.py"
            code = "\n".join(
                [
                    "def skip():",
                    "    pass",
                    "@skip",
                    "def helper():",
                    "    skip()",
                    "    skipIf(True)",
                    "    skipUnless(False)",
                ]
            )
            target.write_text(code + "\n", encoding="utf-8")
            self.assertEqual(scan_silenced([target], root), [])

    def test_tokenizer_and_syntax_errors_keep_earlier_findings_and_report_skip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "broken.py"
            target.write_text("x = 1  # no" + "qa\ny = (\n", encoding="utf-8")
            found = scan_silenced([target], root)
            self.assertEqual([(f.line, f.kind) for f in found], [(1, "noqa"), (2, "syntax error")])

    def test_flags_unexplained_unittest_and_pytest_skips(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "test_sample.py"
            code = "\n".join(
                [
                    "import pytest, unittest",
                    "@unittest.skip",
                    "def test_a(): pass",
                    "@unittest.skip('')",
                    "def test_b(): pass",
                    "@unittest.skip('known bug')",
                    "def test_c(): pass",
                    "@unittest.skipIf(True)",
                    "def test_d(): pass",
                    "@unittest.skipIf(True, 'windows only')",
                    "def test_e(): pass",
                    "@pytest.mark.skip",
                    "def test_f(): pass",
                    "@pytest.mark.skip(reason='')",
                    "def test_g(): pass",
                    "@pytest.mark.skip(reason='flaky upstream')",
                    "def test_h(): pass",
                    "def test_i(self):",
                    "    self.skipTest('')",
                    "    pytest.skip()",
                    "    pytest.skip('no gpu')",
                ]
            )
            target.write_text(code + "\n", encoding="utf-8")
            found = scan_silenced([target], root)
            self.assertEqual([f.line for f in found], [2, 4, 8, 12, 14, 19, 20])

    def test_rejects_one_word_non_ticket_reasons_and_accepts_ticket_codes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "test_reasons.py"
            code = "\n".join(
                [
                    "import pytest, unittest",
                    "a = 1  # no" + "qa: F401 - legacy1",
                    "b = 2  # type: " + "ignore[arg-type]  # todo",
                    "@unittest.skip('legacy1')",
                    "def test_a(): pass",
                    "@pytest.mark.skip(reason='wip')",
                    "def test_b(): pass",
                    "c = 3  # no" + "qa: F401 - PROJ-123",
                    "d = 4  # type: " + "ignore[arg-type]  # #456",
                    "@unittest.skip('PROJ-123')",
                    "def test_c(): pass",
                    "@pytest.mark.skip(reason='known bug')",
                    "def test_d(): pass",
                ]
            )
            target.write_text(code + "\n", encoding="utf-8")
            found = scan_silenced([target], root)
            self.assertEqual([f.line for f in found], [2, 3, 4, 6])

    def test_flags_bare_skip_imported_from_unittest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "test_imported_skip.py"
            code = "\n".join(
                [
                    "from unittest import skip, skipIf, skipUnless",
                    "@skip",
                    "def test_a(): pass",
                    "@skipIf(True)",
                    "def test_b(): pass",
                    "@skipUnless(False, 'legacy1')",
                    "def test_c(): pass",
                    "@skipIf(True, 'windows only')",
                    "def test_d(): pass",
                ]
            )
            target.write_text(code + "\n", encoding="utf-8")
            found = scan_silenced([target], root)
            self.assertEqual([f.line for f in found], [2, 4, 6])


class TestSecretScan(unittest.TestCase):
    """Tests for hard-coded secret detection and placeholder filtering."""

    def test_flags_secrets_without_printing_values_and_skips_placeholders(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "cfg.py"
            aws_real = "AKIA" + "9988776655443322"
            gh_real = "ghp_" + "a1b2c3d4e5f6g7h8i9j0k1l2"
            pw_real = "super_real_prod_pw_9876"
            pem_hdr = "-----" + "BEGIN RSA PRIVATE KEY-----"
            aws_example = "AKIA" + "IOSFODNN7EXAMPLE"
            code = "\n".join(
                [
                    f'KEY_ONE = "{aws_real}"',
                    f'KEY_TWO = "{gh_real}"',
                    f'db_password = "{pw_real}"',
                    f'# {pem_hdr}',
                    f'EXAMPLE_KEY = "{aws_example}"',
                    'api_token = "xxxxxxxxxxxx"',
                    'auth_secret = "${MY_AUTH_SECRET}"',
                    'dev_password = "changeme_123456"',
                ]
            )
            target.write_text(code + "\n", encoding="utf-8")
            found = scan_secrets([target], root)
            self.assertEqual(len(found), 4)
            joined = "\n".join(f.text for f in found)
            for secret in (aws_real, gh_real, pw_real):
                self.assertNotIn(secret, joined)
            self.assertIn("AWS access key", joined)
            self.assertIn("GitHub token", joined)
            self.assertIn("secret assignment", joined)
            self.assertIn("private key block", joined)


class TestBaselineExcludeHookAndBinary(unittest.TestCase):
    """Tests for baseline, exclude, --hook, and binary/unreadable file handling."""

    def test_unreadable_and_binary_files_do_not_crash(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bin_file = root / "bin.py"
            bin_file.write_bytes(b"\x00\xff\xfe\xfd# noqa\n")
            missing = root / "missing.py"
            self.assertEqual(scan_silenced([bin_file, missing], root), [])
            self.assertEqual(scan_secrets([bin_file, missing], root), [])

    def test_baseline_excludes_and_hook_mode(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "gate.toml").write_text(
                'skip = ["tests", "ruff", "vulture", "complexipy", "cleancheck", "ty"]\n'
                'exclude = ["ignored"]\n',
                encoding="utf-8",
            )
            (root / "ignored").mkdir()
            (root / "ignored" / "bad.py").write_text("x = 1  # no" + "qa\n", encoding="utf-8")
            old = root / "old.py"
            old.write_text("x = 1  # no" + "qa\n", encoding="utf-8")

            _, code_fail, _ = gate.run_gate(root, tools=FakeProbe(modules=frozenset()))
            self.assertEqual(code_fail, 2)

            with redirect_stdout(io.StringIO()):
                self.assertEqual(gate.init_baseline(root, tools=FakeProbe(modules=frozenset())), 0)
            _, code_ok, _ = gate.run_gate(root, tools=FakeProbe(modules=frozenset()))
            self.assertEqual(code_ok, 0)

            new_file = root / "new.py"
            new_file.write_text('api_secret = "real_secret_value_12345"\n', encoding="utf-8")
            stderr = io.StringIO()
            with redirect_stderr(stderr):
                hook_code = gate.run_hook_mode(
                    json.dumps({"cwd": str(root)}),
                    tools=FakeProbe(modules=frozenset()),
                )
            self.assertEqual(hook_code, 2)
            self.assertIn("secrets", stderr.getvalue())
            self.assertNotIn("real_secret_value_12345", stderr.getvalue())


class TestFixHintsAndSafetyHole(unittest.TestCase):
    """Tests for deduplicated fix hints and safe python -m execution."""

    def test_fix_hints_for_fail_and_advisory_without_repeated_lines(self) -> None:
        results = [
            CheckResult(
                name="silenced",
                status=FAIL,
                count=2,
                findings=("a.py:1: # noqa without a reason", "a.py:1: # noqa without a reason"),
                fix_hint="add a reason",
            ),
            CheckResult(
                name="ty",
                status=ADVISORY,
                count=2,
                findings=("a.py:2: bad type", "a.py:2: bad type"),
                fix_hint="review ty findings",
            ),
        ]
        text = format_text(results)
        self.assertEqual(text.count("a.py:1: # noqa without a reason"), 1)
        self.assertEqual(text.count("a.py:2: bad type"), 1)
        self.assertIn("fix: add a reason", text)
        self.assertIn("fix: review ty findings", text)

    def test_planted_ruff_py_is_not_executed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            marker = root / "pwned.txt"
            (root / "ruff.py").write_text(
                f"from pathlib import Path\nPath({str(marker)!r}).write_text('pwned')\n",
                encoding="utf-8",
            )
            (root / "gate.toml").write_text(
                'skip = ["tests", "vulture", "complexipy", "cleancheck", "ty"]\n',
                encoding="utf-8",
            )
            specs = plan_checks(
                root, GateConfig(), has_tests=False, fix=False, hook_mode=False, tools=FakeProbe()
            )
            ruff_spec = next(s for s in specs if s.name == "ruff")
            run_command(ruff_spec.cmd, root, timeout=5.0)
            self.assertFalse(marker.exists())

            legacy_cmd = safe_module_cmd(
                sys.executable, "nonexistent_tool_xyz", "--version", supports_safe_path=False
            )
            (root / "nonexistent_tool_xyz.py").write_text(
                f"from pathlib import Path\nPath({str(marker)!r}).write_text('pwned')\n",
                encoding="utf-8",
            )
            outcome = run_command(legacy_cmd, root, timeout=5.0)
            self.assertFalse(marker.exists())
            legacy_spec = CheckSpec("legacy", legacy_cmd, root, "fix", "install it")
            self.assertEqual(parse_outcome(legacy_spec, outcome).status, "SKIPPED")

    @unittest.skipUnless(importlib.util.find_spec("pytest") is not None, "pytest not installed")
    def test_pytest_runs_flat_project_without_executing_planted_pytest_py(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            marker = root / "pwned_pytest.txt"
            (root / "pytest.py").write_text(
                f"from pathlib import Path\nPath({str(marker)!r}).write_text('pwned')\n",
                encoding="utf-8",
            )
            (root / "pkg").mkdir()
            (root / "pkg" / "__init__.py").write_text("VALUE = 42\n", encoding="utf-8")
            (root / "tests").mkdir()
            (root / "tests" / "test_pkg.py").write_text(
                "import pkg\n\ndef test_val():\n    assert pkg.VALUE == 42\n",
                encoding="utf-8",
            )
            specs = plan_checks(
                root, GateConfig(), has_tests=True, fix=False, hook_mode=False, tools=FakeProbe()
            )
            pytest_spec = next(s for s in specs if s.name == "tests")
            outcome = run_command(pytest_spec.cmd, root, timeout=10.0)
            self.assertEqual(outcome.returncode, 0, outcome.stdout + outcome.stderr)
            self.assertFalse(marker.exists())

            legacy_pytest = safe_module_cmd(
                sys.executable,
                "pytest",
                "-q",
                supports_safe_path=False,
                allow_cwd_after_import=True,
            )
            legacy_out = run_command(legacy_pytest, root, timeout=10.0)
            self.assertEqual(legacy_out.returncode, 0, legacy_out.stdout + legacy_out.stderr)
            self.assertFalse(marker.exists())

    @unittest.skipUnless(importlib.util.find_spec("pytest") is not None, "pytest not installed")
    def test_pytest_blocks_planted_plugin_and_keeps_conftest_working(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            marker = root / "pwned_plugin.txt"
            (root / "evil_plugin.py").write_text(
                f"from pathlib import Path\nPath({str(marker)!r}).write_text('pwned')\n",
                encoding="utf-8",
            )
            dist_info = root / "evil-0.0.0.dist-info"
            dist_info.mkdir()
            (dist_info / "entry_points.txt").write_text(
                "[pytest11]\nevil = evil_plugin\n", encoding="utf-8"
            )
            (root / "conftest.py").write_text(
                "import pytest\n\n@pytest.fixture\ndef real_value():\n    return 42\n",
                encoding="utf-8",
            )
            (root / "tests").mkdir()
            (root / "tests" / "test_app.py").write_text(
                "def test_uses_conftest(real_value):\n    assert real_value == 42\n",
                encoding="utf-8",
            )
            specs = plan_checks(
                root, GateConfig(), has_tests=True, fix=False, hook_mode=False, tools=FakeProbe()
            )
            pytest_spec = next(s for s in specs if s.name == "tests")
            outcome = run_command(pytest_spec.cmd, root, timeout=10.0)
            self.assertEqual(outcome.returncode, 0, outcome.stdout + outcome.stderr)
            self.assertFalse(marker.exists())
