"""Shared data models and status constants for gate."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

PASS = "PASS"
FAIL = "FAIL"
SKIPPED = "SKIPPED"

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
