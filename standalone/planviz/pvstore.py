"""Disk I/O for planviz: plan file read/write, file hashing, zip, time."""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import shlex
import subprocess
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

from pvchecks import empty_run
from pvmodel import PlanError, validate

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None
    import msvcrt


def _lock(handle) -> None:
    if fcntl:
        fcntl.flock(handle, fcntl.LOCK_EX)
    else:
        msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)


def _unlock(handle) -> None:
    if fcntl:
        fcntl.flock(handle, fcntl.LOCK_UN)
    else:
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)


def now_iso() -> str:
    """Current local time, ISO, to the second."""
    return datetime.now().astimezone().isoformat(timespec="seconds")


def load_plan(path: Path) -> dict:
    """Read and validate the plan; raise PlanError if missing or corrupt."""
    try:
        plan = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise PlanError(f"{path} not found: run `pv init` first") from None
    except json.JSONDecodeError as err:
        raise PlanError(f"{path} is not valid JSON ({err})") from err
    problems = validate(plan)
    if problems:
        raise PlanError(f"{path} is invalid: " + "; ".join(problems[:3]))
    return plan


def save_plan(path: Path, plan: dict) -> None:
    """Validate then write atomically (temp file + rename); never corrupts the old file."""
    problems = validate(plan)
    if problems:
        raise PlanError("refused to write invalid plan: " + "; ".join(problems[:3]))
    text = json.dumps(plan, indent=1, ensure_ascii=False)
    write_atomic(path, text)


def write_atomic(path: Path, text: str) -> None:
    """Write text to path via a temp file in the same folder, then rename."""
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".pv-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.replace(tmp, path)
    except OSError:
        Path(tmp).unlink(missing_ok=True)
        raise


def hash_file(path: Path) -> str | None:
    """sha256 hex of a file, or None if it does not exist."""
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except (FileNotFoundError, IsADirectoryError):
        return None


def hash_paths(base: Path, paths: list[str]) -> dict[str, str | None]:
    """Hash each path relative to base."""
    return {p: hash_file(base / p) for p in paths}


def make_zip(folder: Path, names: list[str]) -> Path:
    """Zip the named files from folder into plan-share.zip (local only)."""
    target = folder / "plan-share.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in names:
            archive.write(folder / name, name)
    return target


CHECK_TIMEOUT = 60


def _last_line(text: str) -> str:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    return lines[-1][:100] if lines else "(no output)"


def run_check(command: str, cwd: Path) -> dict:
    """Run a check command ourselves (no shell, 60 s limit); return {what, ok, line}."""
    result = {"what": command[:100], "ok": False, "line": ""}
    try:
        argv = shlex.split(command)
        if not argv:
            raise ValueError("empty command")
        done = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, timeout=CHECK_TIMEOUT, check=False)
    except subprocess.TimeoutExpired:
        result["line"] = f"timed out after {CHECK_TIMEOUT}s"
    except (OSError, ValueError) as err:
        result["line"] = f"could not run: {err}"[:100]
    else:
        output = done.stdout + "\n" + done.stderr
        result["line"] = _last_line(output)
        empty = empty_run(output)
        result["ok"] = done.returncode == 0 and empty is None
        if done.returncode == 0 and empty:
            result["line"] = f"no tests actually ran ('{empty}')"
    return result


def check_exists(path: str, base: Path) -> dict:
    """Check that a file exists relative to the plan folder; return {what, ok, line}."""
    target = (base / path).resolve()
    inside = target.is_relative_to(base.resolve())
    found = inside and target.exists()
    if not inside:
        return {"what": f"exists {path}"[:100], "ok": False, "line": "outside the plan folder"}
    return {"what": f"exists {path}"[:100], "ok": found, "line": "found" if found else "missing"}


@contextlib.contextmanager
def locked(plan_path: Path):
    """Advisory lock (plan.json.lock beside the plan) so two sessions never interleave writes."""
    with open(plan_path.with_name(plan_path.name + ".lock"), "w", encoding="utf-8") as handle:
        _lock(handle)
        try:
            yield
        finally:
            _unlock(handle)


ACTIVITY = re.compile(r"name='pv-activity' content='([^']*)'")


def read_activity(html_path: Path) -> str | None:
    """The activity time recorded in an existing plan.html, if any."""
    try:
        found = ACTIVITY.search(html_path.read_text(encoding="utf-8"))
    except OSError:
        return None
    if not found:
        return None
    try:
        datetime.fromisoformat(found.group(1))
    except ValueError:
        return None
    return found.group(1)
