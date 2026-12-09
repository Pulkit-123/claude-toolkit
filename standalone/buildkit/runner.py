"""Subprocess execution and tool discovery (side-effect boundary)."""

from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sysconfig
from dataclasses import dataclass
from pathlib import Path

from config import parse_git_status_z
from models import RunOutcome

IMPORTLINTER_FALLBACK = Path("~/Library/Python/3.14/bin/lint-imports")


@dataclass(frozen=True)
class SystemToolProbe:
    """Default tool probe backed by the local Python environment and PATH."""

    python_exe: str

    def has_module(self, name: str) -> bool:
        """Return True if a Python module is importable."""
        try:
            return importlib.util.find_spec(name) is not None
        except (ImportError, ValueError):
            return False

    def resolve_importlinter(self) -> tuple[str, ...] | None:
        """Locate lint-imports binary or importlinter module."""
        on_path = shutil.which("lint-imports")
        if on_path:
            return (on_path,)
        fallback = IMPORTLINTER_FALLBACK.expanduser()
        if fallback.is_file():
            return (str(fallback),)
        if self.has_module("importlinter"):
            return (self.python_exe, "-m", "importlinter")
        return None

    def resolve_complexipy(self) -> tuple[str, ...] | None:
        """Locate the complexipy command (it is a program, not runnable with -m)."""
        on_path = shutil.which("complexipy")
        if on_path:
            return (on_path,)
        user_bin = Path(sysconfig.get_path("scripts", f"{os.name}_user")) / "complexipy"
        return (str(user_bin),) if user_bin.is_file() else None

    def resolve_tach(self) -> tuple[str, ...] | None:
        """Locate tach binary or module."""
        on_path = shutil.which("tach")
        if on_path:
            return (on_path, "check")
        if self.has_module("tach"):
            return (self.python_exe, "-m", "tach", "check")
        return None

    def cleancheck_exists(self, script_path: Path) -> bool:
        """Return True if the cleancheck script exists on disk."""
        return script_path.is_file()


def run_command(
    cmd: tuple[str, ...],
    cwd: Path,
    timeout: float | None = None,
) -> RunOutcome:
    """Execute a command as a subprocess without raising on failures."""
    try:
        completed = subprocess.run(
            list(cmd),
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return RunOutcome(
            returncode=completed.returncode,
            stdout=completed.stdout,
            stderr=completed.stderr,
        )
    except FileNotFoundError as exc:
        return RunOutcome(returncode=127, missing_tool=True, error=str(exc))
    except subprocess.TimeoutExpired:
        return RunOutcome(returncode=124, timed_out=True, error="timed out")
    except OSError as exc:
        return RunOutcome(returncode=1, error=str(exc))


def git_toplevel(folder: Path, timeout: float = 5.0) -> Path | None:
    """Return the resolved git work-tree root for folder, or None outside git."""
    outcome = run_command(
        ("git", "-C", str(folder), "rev-parse", "--show-toplevel"),
        folder,
        timeout=timeout,
    )
    if outcome.missing_tool or outcome.timed_out or outcome.returncode != 0:
        return None
    raw = outcome.stdout.strip()
    return Path(raw).resolve() if raw else None


def git_changed_paths(folder: Path, timeout: float = 5.0) -> set[Path] | None:
    """Return resolved modified/added/untracked-not-ignored paths, or None outside git."""
    toplevel = git_toplevel(folder, timeout=timeout)
    if toplevel is None:
        return None
    outcome = run_command(
        ("git", "-C", str(toplevel), "status", "--porcelain", "-z", "-uall"),
        toplevel,
        timeout=timeout,
    )
    if outcome.missing_tool or outcome.timed_out or outcome.returncode != 0:
        return set()
    return parse_git_status_z(outcome.stdout, toplevel)
