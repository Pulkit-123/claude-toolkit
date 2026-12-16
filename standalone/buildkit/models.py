"""Shared data models and status constants for gate."""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path

PASS = "PASS"
FAIL = "FAIL"
SKIPPED = "SKIPPED"
ADVISORY = "ADVISORY"  # findings are reported but never fail the gate

# cleancheck sits next to this folder (tools/cleancheck or standalone/cleancheck).
CLEANCHECK_SCRIPT = Path(__file__).resolve().parent.parent / "cleancheck" / "cleancheck.py"


@dataclass(frozen=True)
class GateConfig:
    """Configuration loaded from an optional gate.toml file."""

    exclude: tuple[str, ...] = ()
    hook_full: bool = False
    min_confidence: int = 80
    skip: tuple[str, ...] = ()
    hook_recent_minutes: int = 45
    hook_skip_folders: tuple[str, ...] = ()
    test_dirs: tuple[str, ...] = ()
    cleancheck_config: Path | None = None  # set at run time, not read from gate.toml


@dataclass(frozen=True)
class CheckSpec:
    """Pure description of a single quality check to execute."""

    name: str
    cmd: tuple[str, ...]
    cwd: Path
    fix_hint: str
    install_hint: str = ""
    skip_reason: str = ""
    advisory: bool = False  # report findings without failing the gate
    label: str = ""  # sub-target label when multiple specs share a check name


@dataclass(frozen=True)
class RunOutcome:
    """Raw subprocess execution result."""

    returncode: int
    stdout: str = ""
    stderr: str = ""
    timed_out: bool = False
    missing_tool: bool = False
    error: str = ""


@dataclass(frozen=True)
class CheckResult:
    """Normalized outcome of a single quality check."""

    name: str
    status: str
    count: int = 0
    findings: tuple[str, ...] = field(default_factory=tuple)
    fix_hint: str = ""
    detail: str = ""


def safe_module_cmd(
    python_exe: str,
    module: str,
    *args: str,
    supports_safe_path: bool | None = None,
    allow_cwd_after_import: bool = False,
) -> tuple[str, ...]:
    """Build a `python -m <module>` command that never imports from cwd."""
    use_p = (sys.version_info >= (3, 11)) if supports_safe_path is None else supports_safe_path
    if use_p and not allow_cwd_after_import:
        return (python_exe, "-P", "-m", module, *args)
    strip_cwd = (
        ""
        if use_p
        else (
            "cwd = os.path.abspath(os.getcwd()); "
            "sys.path = [p for p in sys.path if p and os.path.abspath(p) != cwd]; "
        )
    )
    import_first = (
        "importlib.import_module(sys.argv[1]); "
        "sys.path.insert(0, os.path.abspath(os.getcwd())); "
        if allow_cwd_after_import
        else ""
    )
    disable_plugin_autoload = (
        "import glob; "
        "planted = any('[pytest11]' in open(f, encoding='utf-8', errors='ignore').read() "
        "for f in glob.glob('*.*-info/entry_points.txt')); "
        "planted and os.environ.update(PYTEST_DISABLE_PLUGIN_AUTOLOAD='1'); "
        if module == "pytest"
        else ""
    )
    # shortcut: Python < 3.11 lacks -P; allow_cwd_after_import imports the tool before adding cwd.
    loader = (
        "import importlib, os, runpy, sys; "
        f"{strip_cwd}{disable_plugin_autoload}{import_first}"
        "sys.argv = sys.argv[1:]; "
        "runpy.run_module(sys.argv[0], run_name='__main__', alter_sys=True)"
    )
    prefix = (python_exe, "-P", "-c") if use_p else (python_exe, "-c")
    return (*prefix, loader, module, *args)
