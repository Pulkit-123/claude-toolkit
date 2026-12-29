"""Subprocess execution and tool discovery (side-effect boundary)."""

from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sys
import sysconfig
from dataclasses import dataclass
from pathlib import Path

from config import parse_git_status_z
from models import RunOutcome, safe_module_cmd


def _candidate_script_dirs(python_exe: str) -> list[Path]:
    """Return likely user/venv script directories for tool fallback lookup."""
    dirs = [Path(python_exe).resolve().parent, Path(sys.executable).resolve().parent]
    for scheme in ("posix_user", "nt_user", None):
        try:
            scripts = (
                sysconfig.get_path("scripts", scheme) if scheme else sysconfig.get_path("scripts")
            )
        except KeyError:
            continue
        if scripts:
            dirs.append(Path(scripts))
    return dirs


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
        for scripts_dir in _candidate_script_dirs(self.python_exe):
            for name in ("lint-imports", "lint-imports.exe"):
                candidate = scripts_dir / name
                if candidate.is_file():
                    return (str(candidate),)
        if self.has_module("importlinter"):
            return safe_module_cmd(self.python_exe, "importlinter")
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
            return safe_module_cmd(self.python_exe, "tach", "check")
        return None

    def resolve_ty(self) -> tuple[str, ...] | None:
        """Locate the ty type checker (installed with `uv tool install ty`)."""
        on_path = shutil.which("ty")
        if on_path:
            return (on_path,)
        uv_bin = Path("~/.local/bin/ty").expanduser()
        return (str(uv_bin),) if uv_bin.is_file() else None

    def cleancheck_exists(self, script_path: Path) -> bool:
        """Return True if the cleancheck script exists on disk."""
        return script_path.is_file()

    def probe_venv_pytest(self, folder: Path) -> tuple[str, bool, bool] | None:
        """Return (venv_python, has_pytest, supports_safe_path) if .venv exists, else None."""
        probe_code = (
            "import importlib.util, os, sys; "
            "cwd = os.path.abspath(os.getcwd()); "
            "sys.path = [p for p in sys.path if p and os.path.abspath(p) != cwd]; "
            "print(int(bool(importlib.util.find_spec('pytest'))), "
            "int(sys.version_info >= (3, 11)))"
        )
        for candidate in (
            folder / ".venv" / "bin" / "python",
            folder / ".venv" / "bin" / "python3",
        ):
            if candidate.is_file():
                outcome = run_command((str(candidate), "-c", probe_code), folder, timeout=5.0)
                if outcome.missing_tool or outcome.timed_out or outcome.returncode != 0:
                    return str(candidate), False, False
                parts = outcome.stdout.strip().split()
                if len(parts) >= 2:
                    return str(candidate), parts[-2] == "1", parts[-1] == "1"
                return str(candidate), False, False
        return None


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
    except PermissionError as exc:
        return RunOutcome(returncode=126, missing_tool=True, error=str(exc))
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
