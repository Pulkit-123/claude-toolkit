"""Tests for hook recent-file filtering, skip markers, and --init baseline."""

from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import dataclass
from pathlib import Path

import gate
from config import load_config
from models import RunOutcome


@dataclass
class _StubProbe:
    """Minimal ToolProbe for hook and init tests."""

    python_exe: str = sys.executable
    modules: frozenset[str] = frozenset({"ruff"})
    importlinter_cmd: tuple[str, ...] | None = ("lint-imports",)
    has_cleancheck: bool = True

    def has_module(self, name: str) -> bool:
        return name in self.modules

    def resolve_importlinter(self) -> tuple[str, ...] | None:
        return self.importlinter_cmd

    def resolve_complexipy(self) -> tuple[str, ...] | None:
        return None

    def resolve_tach(self) -> tuple[str, ...] | None:
        return None

    def resolve_ty(self) -> tuple[str, ...] | None:
        return None

    def cleancheck_exists(self, _script_path: Path) -> bool:
        return self.has_cleancheck

    def probe_venv_pytest(self, _folder: Path) -> tuple[str, bool] | None:
        return None


def _set_age_minutes(path: Path, minutes: float, now: float) -> None:
    """Set atime and mtime of path to `minutes` before `now`."""
    ts = now - minutes * 60
    os.utime(path, (ts, ts))


class TestHookRecentFiles(unittest.TestCase):
    """Tests for hook_recent_minutes filtering in ruff, cleancheck, and import-linter."""

    def test_hook_exits_zero_when_no_recent_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old_file = root / "old.py"
            old_file.write_text("x = 1\n", encoding="utf-8")
            _set_age_minutes(old_file, 120, time.time())
            called = False

            def boom(_c: tuple[str, ...], _d: Path, _t: float | None) -> RunOutcome:
                nonlocal called
                called = True
                return RunOutcome(1)

            stderr = io.StringIO()
            with redirect_stderr(stderr):
                code = gate.run_hook_mode(
                    json.dumps({"cwd": str(root)}),
                    tools=_StubProbe(),
                    exec_fn=boom,
                )
            self.assertEqual(code, 0)
            self.assertEqual(stderr.getvalue(), "")
            self.assertFalse(called)

    def test_hook_passes_only_recent_files_to_ruff_and_filters_cleancheck(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            now = time.time()
            old_file = root / "old.py"
            recent_file = root / "recent.py"
            old_file.write_text("x = 1\n", encoding="utf-8")
            recent_file.write_text("y = 2\n", encoding="utf-8")
            _set_age_minutes(old_file, 90, now)
            _set_age_minutes(recent_file, 5, now)

            seen: list[tuple[str, ...]] = []

            def fake_exec(cmd: tuple[str, ...], _d: Path, _t: float | None) -> RunOutcome:
                seen.append(cmd)
                if "--json" in cmd:
                    payload = {"findings": [{"path": "old.py", "line": 1, "message": "old bug"}]}
                    return RunOutcome(1, stdout=json.dumps(payload))
                return RunOutcome(0)

            code = gate.run_hook_mode(
                json.dumps({"cwd": str(root)}),
                tools=_StubProbe(),
                exec_fn=fake_exec,
            )
            self.assertEqual(code, 0)
            ruff_cmd = next(c for c in seen if "ruff" in c)
            ruff_py = [str(Path(x).resolve()) for x in ruff_cmd if x.endswith(".py")]
            self.assertIn(str(recent_file.resolve()), ruff_py)
            self.assertNotIn(str(old_file.resolve()), ruff_py)

    def test_hook_reports_cleancheck_finding_in_recent_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            now = time.time()
            old_file = root / "old.py"
            recent_file = root / "recent.py"
            old_file.write_text("x = 1\n", encoding="utf-8")
            recent_file.write_text("y = 2\n", encoding="utf-8")
            _set_age_minutes(old_file, 90, now)
            _set_age_minutes(recent_file, 2, now)

            def fake_exec(cmd: tuple[str, ...], _d: Path, _t: float | None) -> RunOutcome:
                if "--json" in cmd:
                    payload = {
                        "findings": [
                            {"path": "old.py", "line": 1, "message": "ignored old"},
                            {"path": "recent.py", "line": 3, "message": "bad recent"},
                        ]
                    }
                    return RunOutcome(1, stdout=json.dumps(payload))
                return RunOutcome(0)

            stderr = io.StringIO()
            with redirect_stderr(stderr):
                code = gate.run_hook_mode(
                    json.dumps({"cwd": str(root)}),
                    tools=_StubProbe(),
                    exec_fn=fake_exec,
                )
            self.assertEqual(code, 2)
            self.assertIn("bad recent", stderr.getvalue())
            self.assertNotIn("ignored old", stderr.getvalue())

    def test_hook_recent_minutes_toml_override(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "gate.toml").write_text("hook_recent_minutes = 5\n", encoding="utf-8")
            self.assertEqual(load_config(root).hook_recent_minutes, 5)
            target = root / "mod.py"
            target.write_text("x = 1\n", encoding="utf-8")
            _set_age_minutes(target, 10, time.time())
            called = False

            def rec(_c: tuple[str, ...], _d: Path, _t: float | None) -> RunOutcome:
                nonlocal called
                called = True
                return RunOutcome(0)

            code = gate.run_hook_mode(
                json.dumps({"cwd": str(root)}), tools=_StubProbe(), exec_fn=rec
            )
            self.assertEqual(code, 0)
            self.assertFalse(called)

    def test_hook_importlinter_runs_only_for_recent_file_in_root_package(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            now = time.time()
            (root / ".importlinter").write_text(
                "[importlinter]\nroot_package = mypkg\n", encoding="utf-8"
            )
            pkg_file = root / "mypkg" / "core.py"
            other_file = root / "scripts" / "tool.py"
            pkg_file.parent.mkdir()
            other_file.parent.mkdir()
            pkg_file.write_text("x = 1\n", encoding="utf-8")
            other_file.write_text("y = 2\n", encoding="utf-8")
            _set_age_minutes(pkg_file, 120, now)
            _set_age_minutes(other_file, 2, now)

            seen: list[tuple[str, ...]] = []

            def rec(cmd: tuple[str, ...], _d: Path, _t: float | None) -> RunOutcome:
                seen.append(cmd)
                return RunOutcome(0)

            gate.run_hook_mode(json.dumps({"cwd": str(root)}), tools=_StubProbe(), exec_fn=rec)
            self.assertFalse(any("lint-imports" in c for c in seen))

            seen.clear()
            _set_age_minutes(pkg_file, 1, now)
            gate.run_hook_mode(json.dumps({"cwd": str(root)}), tools=_StubProbe(), exec_fn=rec)
            self.assertTrue(any("lint-imports" in c for c in seen))


class TestHookSkipAndInit(unittest.TestCase):
    """Tests for hook_skip_folders, .gate-off, and --init / --force."""

    def test_hook_ignores_skip_folders_and_gate_off(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "gate.toml").write_text('hook_skip_folders = ["legacy"]\n', encoding="utf-8")
            (root / "legacy").mkdir()
            (root / "legacy" / "a.py").write_text("x = 1\n", encoding="utf-8")
            (root / "muted").mkdir()
            (root / "muted" / ".gate-off").write_text("", encoding="utf-8")
            (root / "muted" / "b.py").write_text("y = 2\n", encoding="utf-8")

            called = False

            def rec(_c: tuple[str, ...], _d: Path, _t: float | None) -> RunOutcome:
                nonlocal called
                called = True
                return RunOutcome(0)

            code = gate.run_hook_mode(
                json.dumps({"cwd": str(root)}), tools=_StubProbe(), exec_fn=rec
            )
            self.assertEqual(code, 0)
            self.assertFalse(called)

    def test_init_writes_baseline_and_respects_force(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            baseline = root / ".cleancheck-baseline.json"

            def fake_write(cmd: tuple[str, ...], _d: Path, _t: float | None) -> RunOutcome:
                if "--write-baseline" not in cmd:
                    return RunOutcome(0)  # ruff, vulture and complexipy find nothing here
                baseline.write_text(
                    json.dumps({"findings": [{"id": 1}, {"id": 2}]}), encoding="utf-8"
                )
                return RunOutcome(0)

            stdout = io.StringIO()
            with redirect_stdout(stdout):
                code1 = gate.init_baseline(root, tools=_StubProbe(), exec_fn=fake_write)
            self.assertEqual(code1, 0)
            self.assertIn("2", stdout.getvalue())
            self.assertTrue(baseline.is_file())

            def fail_if_called(_c: tuple[str, ...], _d: Path, _t: float | None) -> RunOutcome:
                raise AssertionError("should not run")

            stderr = io.StringIO()
            with redirect_stderr(stderr):
                code2 = gate.init_baseline(
                    root,
                    force=False,
                    tools=_StubProbe(),
                    exec_fn=fail_if_called,
                )
            self.assertEqual(code2, 2)
            self.assertIn("--force", stderr.getvalue())

            stdout2 = io.StringIO()
            with redirect_stdout(stdout2):
                code3 = gate.init_baseline(root, force=True, tools=_StubProbe(), exec_fn=fake_write)
            self.assertEqual(code3, 0)
            self.assertIn("2", stdout2.getvalue())


if __name__ == "__main__":
    unittest.main()
