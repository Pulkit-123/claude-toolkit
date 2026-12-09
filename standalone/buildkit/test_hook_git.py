"""Unit tests for git-aware file selection in hook mode."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

import gate
from config import parse_git_status_z
from models import RunOutcome
from test_gate import FakeProbe


def _git(repo: Path, *args: str) -> None:
    """Run a git command inside repo with test author identity."""
    subprocess.run(
        [
            "git",
            "-C",
            str(repo),
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.com",
            *args,
        ],
        check=True,
        capture_output=True,
        text=True,
    )


def _run_hook(folder: Path) -> tuple[int, list[tuple[str, ...]]]:
    """Run gate hook mode on folder and return (exit_code, recorded_commands)."""
    seen: list[tuple[str, ...]] = []

    def rec(cmd: tuple[str, ...], _cwd: Path, _timeout: float | None) -> RunOutcome:
        seen.append(cmd)
        return RunOutcome(0)

    code = gate.run_hook_mode(json.dumps({"cwd": str(folder)}), tools=FakeProbe(), exec_fn=rec)
    return code, seen


def _ruff_cmd(seen: list[tuple[str, ...]]) -> tuple[str, ...]:
    """Return the recorded ruff command from seen commands."""
    for cmd in seen:
        if "ruff" in cmd:
            return cmd
    raise AssertionError(f"ruff command not found in {seen}")


class TestHookGitMode(unittest.TestCase):
    """Tests for git-aware hook file selection and non-git mtime fallback."""

    def test_committed_file_with_refreshed_mtime_not_checked(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _git(root, "init")
            target = root / "committed.py"
            target.write_text("x = 1\n", encoding="utf-8")
            _git(root, "add", "committed.py")
            _git(root, "commit", "-m", "init")
            os.utime(target, None)

            code, seen = _run_hook(root)
            self.assertEqual(code, 0)
            self.assertEqual(seen, [])

    def test_modified_tracked_file_is_checked(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _git(root, "init")
            clean = root / "clean.py"
            dirty = root / "dirty.py"
            clean.write_text("x = 1\n", encoding="utf-8")
            dirty.write_text("y = 1\n", encoding="utf-8")
            _git(root, "add", "clean.py", "dirty.py")
            _git(root, "commit", "-m", "init")
            dirty.write_text("y = 2\n", encoding="utf-8")

            code, seen = _run_hook(root)
            self.assertEqual(code, 0)
            ruff = _ruff_cmd(seen)
            self.assertIn(str(dirty.resolve()), ruff)
            self.assertNotIn(str(clean.resolve()), ruff)

    def test_untracked_new_file_is_checked(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _git(root, "init")
            clean = root / "clean.py"
            clean.write_text("x = 1\n", encoding="utf-8")
            _git(root, "add", "clean.py")
            _git(root, "commit", "-m", "init")
            new_file = root / "pkg" / "fresh.py"
            new_file.parent.mkdir()
            new_file.write_text("z = 1\n", encoding="utf-8")

            code, seen = _run_hook(root)
            self.assertEqual(code, 0)
            ruff = _ruff_cmd(seen)
            self.assertIn(str(new_file.resolve()), ruff)
            self.assertNotIn(str(clean.resolve()), ruff)

    def test_gitignored_file_not_checked(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _git(root, "init")
            (root / ".gitignore").write_text("ignored.py\n", encoding="utf-8")
            clean = root / "clean.py"
            clean.write_text("x = 1\n", encoding="utf-8")
            _git(root, "add", ".gitignore", "clean.py")
            _git(root, "commit", "-m", "init")
            (root / "ignored.py").write_text("bad = 1\n", encoding="utf-8")

            code, seen = _run_hook(root)
            self.assertEqual(code, 0)
            self.assertEqual(seen, [])

    def test_non_git_folder_still_uses_mtime(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old_file = root / "old.py"
            old_file.write_text("x = 1\n", encoding="utf-8")
            old_ts = time.time() - 7200
            os.utime(old_file, (old_ts, old_ts))

            code_old, seen_old = _run_hook(root)
            self.assertEqual(code_old, 0)
            self.assertEqual(seen_old, [])

            fresh_file = root / "fresh.py"
            fresh_file.write_text("y = 1\n", encoding="utf-8")
            code_fresh, seen_fresh = _run_hook(root)
            self.assertEqual(code_fresh, 0)
            ruff = _ruff_cmd(seen_fresh)
            self.assertIn(str(fresh_file.resolve()), ruff)
            self.assertNotIn(str(old_file.resolve()), ruff)

    def test_rename_and_delete_handling(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _git(root, "init")
            old_path = root / "old_name.py"
            gone_path = root / "gone.py"
            old_path.write_text("x = 1\n", encoding="utf-8")
            gone_path.write_text("y = 1\n", encoding="utf-8")
            _git(root, "add", "old_name.py", "gone.py")
            _git(root, "commit", "-m", "init")
            _git(root, "mv", "old_name.py", "new_name.py")
            gone_path.unlink()

            code, seen = _run_hook(root)
            self.assertEqual(code, 0)
            ruff = _ruff_cmd(seen)
            self.assertIn(str((root / "new_name.py").resolve()), ruff)
            self.assertNotIn(str(old_path.resolve()), ruff)
            self.assertNotIn(str(gone_path.resolve()), ruff)

    def test_parse_git_status_z_handles_renames_and_deletes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            raw = (
                " M mod.py\0"
                "A  added.py\0"
                "?? untracked.py\0"
                "R  new.py\0old.py\0"
                " D deleted.py\0"
                "!! ignored.py\0"
            )
            parsed = parse_git_status_z(raw, root)
            expected = {
                (root / "mod.py").resolve(),
                (root / "added.py").resolve(),
                (root / "untracked.py").resolve(),
                (root / "new.py").resolve(),
            }
            self.assertEqual(parsed, expected)


if __name__ == "__main__":
    unittest.main()
