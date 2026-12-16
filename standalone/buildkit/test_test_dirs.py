"""Tests for gate.toml test_dirs, per-folder .venv probing, and unittest fallback."""

from __future__ import annotations

import importlib.util
import os
import sys
import tempfile
import unittest
from dataclasses import dataclass, field
from pathlib import Path

import gate
from checks import plan_checks
from config import load_config
from formatter import format_text
from models import FAIL, PASS, SKIPPED, GateConfig, RunOutcome
from runner import SystemToolProbe
from test_gate import FakeProbe


@dataclass
class _VenvProbe(FakeProbe):
    """FakeProbe that returns configurable per-folder .venv pytest probe results."""

    venv_map: dict[Path, tuple[str, bool]] = field(default_factory=dict)

    def probe_venv_pytest(self, folder: Path) -> tuple[str, bool] | None:
        return self.venv_map.get(folder)


class TestTestDirsConfigAndPlanning(unittest.TestCase):
    """Tests for loading test_dirs and planning per-folder test commands."""

    def test_load_config_reads_test_dirs_and_defaults_empty(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(load_config(root).test_dirs, ())
            (root / "gate.toml").write_text(
                'test_dirs = ["proj_a", "proj_b"]\n',
                encoding="utf-8",
            )
            self.assertEqual(load_config(root).test_dirs, ("proj_a", "proj_b"))

    def test_plan_checks_test_dirs_uses_venv_and_unittest_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proj_pytest = root / "proj_pytest"
            proj_unit = root / "proj_unit"
            proj_plain = root / "proj_plain"
            (proj_pytest / "tests").mkdir(parents=True)
            (proj_unit / "tests").mkdir(parents=True)
            proj_plain.mkdir()

            probe = _VenvProbe(
                venv_map={
                    proj_pytest: ("/venv/pytest/bin/python", True),
                    proj_unit: ("/venv/unit/bin/python", False),
                }
            )
            specs = plan_checks(
                root,
                GateConfig(test_dirs=("proj_pytest", "proj_unit", "proj_plain")),
                has_tests=False,
                fix=False,
                hook_mode=False,
                tools=probe,
            )
            test_specs = [s for s in specs if s.name == "tests"]
            self.assertEqual(
                [s.label for s in test_specs],
                ["proj_pytest", "proj_unit", "proj_plain"],
            )
            self.assertEqual([s.cwd for s in test_specs], [proj_pytest, proj_unit, proj_plain])

            # proj_pytest uses its venv python with pytest
            self.assertEqual(test_specs[0].cmd[0], "/venv/pytest/bin/python")
            self.assertIn("pytest", test_specs[0].cmd)

            # proj_unit has no pytest in its venv and has tests/ -> unittest discover -s tests
            self.assertEqual(test_specs[1].cmd[0], "/venv/unit/bin/python")
            self.assertIn("unittest", test_specs[1].cmd)
            self.assertEqual(test_specs[1].cmd[-3:], ("discover", "-s", "tests"))

            # proj_plain has no .venv -> uses default python with pytest
            self.assertEqual(test_specs[2].cmd[0], sys.executable)
            self.assertIn("pytest", test_specs[2].cmd)

    def test_plan_checks_skip_tests_collapses_test_dirs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            specs = plan_checks(
                root,
                GateConfig(skip=("tests",), test_dirs=("a", "b")),
                has_tests=True,
                fix=False,
                hook_mode=False,
                tools=FakeProbe(),
            )
            test_specs = [s for s in specs if s.name == "tests"]
            self.assertEqual(len(test_specs), 1)
            self.assertEqual(test_specs[0].skip_reason, "skipped in gate.toml")


class TestTestDirsExecution(unittest.TestCase):
    """Tests for running test_dirs and aggregating failures with folder names."""

    def test_all_pass_produces_single_pass_result(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a").mkdir()
            (root / "b").mkdir()
            (root / "gate.toml").write_text(
                'test_dirs = ["a", "b"]\n'
                'skip = ["ruff", "vulture", "complexipy", "cleancheck", "ty"]\n',
                encoding="utf-8",
            )
            seen_cwds: list[Path] = []

            def fake_exec(_cmd: tuple[str, ...], cwd: Path, _t: float | None) -> RunOutcome:
                seen_cwds.append(cwd)
                return RunOutcome(0)

            results, code, timed_out = gate.run_gate(root, tools=FakeProbe(), exec_fn=fake_exec)
            self.assertEqual(code, 0)
            self.assertFalse(timed_out)
            self.assertEqual(seen_cwds, [root / "a", root / "b"])
            tests_res = [r for r in results if r.name == "tests"]
            self.assertEqual(len(tests_res), 1)
            self.assertEqual(tests_res[0].status, PASS)

    def test_failure_names_failing_folder(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "ok_proj").mkdir()
            (root / "bad_proj").mkdir()
            (root / "gate.toml").write_text(
                'test_dirs = ["ok_proj", "bad_proj"]\n'
                'skip = ["ruff", "vulture", "complexipy", "cleancheck", "ty"]\n',
                encoding="utf-8",
            )

            def fake_exec(_cmd: tuple[str, ...], cwd: Path, _t: float | None) -> RunOutcome:
                if cwd.name == "bad_proj":
                    return RunOutcome(1, stdout="FAILED test_mod.py::test_x\n")
                return RunOutcome(0)

            results, code, _ = gate.run_gate(root, tools=FakeProbe(), exec_fn=fake_exec)
            self.assertEqual(code, 2)
            tests_res = next(r for r in results if r.name == "tests")
            self.assertEqual(tests_res.status, FAIL)
            self.assertIn("bad_proj", tests_res.detail)
            self.assertTrue(any("bad_proj" in f for f in tests_res.findings))
            self.assertIn("bad_proj", format_text(results))

    def test_missing_test_dir_fails_and_names_folder(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "gate.toml").write_text(
                'test_dirs = ["missing_proj"]\n'
                'skip = ["ruff", "vulture", "complexipy", "cleancheck", "ty"]\n',
                encoding="utf-8",
            )
            results, code, _ = gate.run_gate(
                root,
                tools=FakeProbe(),
                exec_fn=lambda _c, _d, _t: RunOutcome(0),
            )
            self.assertEqual(code, 2)
            tests_res = next(r for r in results if r.name == "tests")
            self.assertEqual(tests_res.status, FAIL)
            self.assertIn("missing_proj", tests_res.detail)
            self.assertTrue(any("missing_proj" in f for f in tests_res.findings))

    def test_real_probe_ignores_planted_pytest_py_in_cwd(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bin_dir = root / ".venv" / "bin"
            bin_dir.mkdir(parents=True)
            py_wrapper = bin_dir / "python"
            py_wrapper.write_text(
                f'#!/bin/sh\nexec "{sys.executable}" "$@"\n',
                encoding="utf-8",
            )
            os.chmod(py_wrapper, 0o755)
            marker = root / "pwned.txt"
            (root / "pytest.py").write_text(
                f"from pathlib import Path\nPath({str(marker)!r}).write_text('pwned')\n",
                encoding="utf-8",
            )
            probe = SystemToolProbe(sys.executable)
            result = probe.probe_venv_pytest(root)
            self.assertIsNotNone(result)
            assert result is not None
            self.assertEqual(result[0], str(py_wrapper))
            self.assertFalse(marker.exists())

    @unittest.skipUnless(importlib.util.find_spec("pytest") is not None, "pytest not installed")
    def test_real_colliding_projects_pass_with_test_dirs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, val in (("proj_one", 1), ("proj_two", 2)):
                proj = root / name
                (proj / "tests").mkdir(parents=True)
                (proj / "relay.py").write_text(f"VAL = {val}\n", encoding="utf-8")
                (proj / "tests" / "test_relay.py").write_text(
                    f"import relay\n\ndef test_val():\n    assert relay.VAL == {val}\n",
                    encoding="utf-8",
                )
            (root / "gate.toml").write_text(
                'test_dirs = ["proj_one", "proj_two"]\n'
                'skip = ["ruff", "vulture", "complexipy", "cleancheck", "ty"]\n',
                encoding="utf-8",
            )
            results, code, _ = gate.run_gate(root)
            self.assertEqual(code, 0)
            tests_res = next(r for r in results if r.name == "tests")
            self.assertEqual(tests_res.status, PASS)

    def test_real_unittest_discover_s_tests_without_pytest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proj = root / "unit_proj"
            (proj / "tests").mkdir(parents=True)
            (proj / "tests" / "test_unit.py").write_text(
                "import unittest\n\n"
                "class T(unittest.TestCase):\n"
                "    def test_ok(self):\n"
                "        self.assertEqual(1 + 1, 2)\n",
                encoding="utf-8",
            )
            (root / "gate.toml").write_text(
                'test_dirs = ["unit_proj"]\n'
                'skip = ["ruff", "vulture", "complexipy", "cleancheck", "ty"]\n',
                encoding="utf-8",
            )
            results, code, _ = gate.run_gate(root, tools=FakeProbe(modules=frozenset()))
            self.assertEqual(code, 0)
            tests_res = next(r for r in results if r.name == "tests")
            self.assertEqual(tests_res.status, PASS)

    def test_real_310_venv_without_dash_p_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proj = root / "py310_proj"
            bin_dir = proj / ".venv" / "bin"
            bin_dir.mkdir(parents=True)
            (proj / "tests").mkdir()
            (proj / "tests" / "test_ok.py").write_text(
                "import unittest\n\n"
                "class T(unittest.TestCase):\n"
                "    def test_ok(self):\n"
                "        self.assertEqual(2 + 2, 4)\n",
                encoding="utf-8",
            )
            py_wrapper = bin_dir / "python"
            py_wrapper.write_text(
                f"#!{sys.executable}\n"
                "import os, sys\n"
                "if '-P' in sys.argv[1:]:\n"
                "    sys.stderr.write('Unknown option: -P\\n')\n"
                "    raise SystemExit(2)\n"
                "if len(sys.argv) >= 3 and sys.argv[1] == '-c' "
                "and \"find_spec('pytest')\" in sys.argv[2]:\n"
                "    sys.version_info = (3, 10, 12, 'final', 0)\n"
                "    code = sys.argv[2]\n"
                "    sys.argv = ['-c', *sys.argv[3:]]\n"
                "    exec(compile(code, '<string>', 'exec'), {'__name__': '__main__'})\n"
                "    raise SystemExit(0)\n"
                "os.execv(sys.executable, [sys.executable, *sys.argv[1:]])\n",
                encoding="utf-8",
            )
            os.chmod(py_wrapper, 0o755)
            (root / "gate.toml").write_text(
                'test_dirs = ["py310_proj"]\n'
                'skip = ["ruff", "vulture", "complexipy", "cleancheck", "ty"]\n',
                encoding="utf-8",
            )
            results, code, _ = gate.run_gate(root)
            self.assertEqual(code, 0)
            tests_res = next(r for r in results if r.name == "tests")
            self.assertEqual(tests_res.status, PASS)

    def test_partial_skip_with_unexecutable_venv_names_skipped_folder(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ok_proj = root / "ok_proj"
            (ok_proj / "tests").mkdir(parents=True)
            (ok_proj / "tests" / "test_ok.py").write_text(
                "import unittest\n\n"
                "class T(unittest.TestCase):\n"
                "    def test_ok(self):\n"
                "        self.assertTrue(True)\n",
                encoding="utf-8",
            )
            bad_proj = root / "bad_proj"
            bad_bin = bad_proj / ".venv" / "bin"
            bad_bin.mkdir(parents=True)
            bad_py = bad_bin / "python"
            bad_py.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            os.chmod(bad_py, 0o644)
            (root / "gate.toml").write_text(
                'test_dirs = ["ok_proj", "bad_proj"]\n'
                'skip = ["ruff", "vulture", "complexipy", "cleancheck", "ty"]\n',
                encoding="utf-8",
            )
            results, code, _ = gate.run_gate(root)
            self.assertEqual(code, 0)
            tests_res = next(r for r in results if r.name == "tests")
            self.assertEqual(tests_res.status, SKIPPED)
            self.assertIn("bad_proj", tests_res.detail)
            self.assertIn("bad_proj", format_text(results))
