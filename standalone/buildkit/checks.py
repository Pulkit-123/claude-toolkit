"""Pure check planning and output parsing for gate."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Protocol

from config import (
    any_file_in_packages,
    effective_excludes,
    has_importlinter_config,
    importlinter_root_packages,
)
from models import (
    ADVISORY,
    CLEANCHECK_SCRIPT,
    FAIL,
    PASS,
    SKIPPED,
    CheckResult,
    CheckSpec,
    GateConfig,
    RunOutcome,
    safe_module_cmd,
)

_SUMMARY_LINE = re.compile(r"^Found \d+ (?:error|diagnostic)s?\.?$")  # ruff/ty totals


class ToolProbe(Protocol):
    """Protocol for probing available Python modules and CLI tools."""

    python_exe: str

    def has_module(self, name: str) -> bool:
        """Return True if a Python module is importable."""

    def resolve_importlinter(self) -> tuple[str, ...] | None:
        """Locate lint-imports binary or importlinter module."""

    def resolve_complexipy(self) -> tuple[str, ...] | None:
        """Locate the complexipy command."""

    def resolve_tach(self) -> tuple[str, ...] | None:
        """Locate tach binary or module."""

    def resolve_ty(self) -> tuple[str, ...] | None:
        """Locate the ty type checker command."""

    def cleancheck_exists(self, script_path: Path) -> bool:
        """Return True if the cleancheck script exists on disk."""

    def probe_venv_pytest(self, folder: Path) -> tuple[str, bool] | tuple[str, bool, bool] | None:
        """Return (venv_python, has_pytest[, supports_safe_path]) if .venv exists, else None."""


def _skipped(name: str, folder: Path, reason: str, fix_hint: str) -> CheckSpec:
    """Create a skipped CheckSpec."""
    return CheckSpec(
        name=name,
        cmd=(),
        cwd=folder,
        fix_hint=fix_hint,
        skip_reason=reason,
    )


def _plan_test_dir(folder: Path, rel: str, tools: ToolProbe, fix_hint: str) -> CheckSpec:
    """Plan the test check for a single configured test_dir."""
    sub = folder / rel
    venv_probe = tools.probe_venv_pytest(sub) if sub.is_dir() else None
    if venv_probe is not None:
        python_exe = venv_probe[0]
        has_pytest = venv_probe[1]
        supports_safe_path: bool | None = venv_probe[2] if len(venv_probe) > 2 else None
    else:
        python_exe = tools.python_exe
        has_pytest = tools.has_module("pytest")
        supports_safe_path = None

    if has_pytest:
        cmd = safe_module_cmd(
            python_exe,
            "pytest",
            "-q",
            supports_safe_path=supports_safe_path,
            allow_cwd_after_import=True,
        )
    else:
        args = ("discover", "-s", "tests") if (sub / "tests").is_dir() else ("discover",)
        cmd = safe_module_cmd(
            python_exe,
            "unittest",
            *args,
            supports_safe_path=supports_safe_path,
        )

    return CheckSpec(
        name="tests",
        cmd=cmd,
        cwd=sub,
        fix_hint=fix_hint,
        install_hint="install pytest or use unittest",
        label=rel,
    )


def _plan_tests(
    folder: Path,
    *,
    has_tests: bool,
    tools: ToolProbe,
    test_dirs: tuple[str, ...] = (),
) -> list[CheckSpec]:
    """Plan the pytest or unittest check (or one per configured test_dir)."""
    fix_hint = "fix failing assertions or test setup in the reported test files"
    if test_dirs:
        return [_plan_test_dir(folder, rel, tools, fix_hint) for rel in test_dirs]
    if not has_tests:
        return [_skipped("tests", folder, "no test files found", fix_hint)]
    if tools.has_module("pytest"):
        cmd = safe_module_cmd(tools.python_exe, "pytest", "-q", allow_cwd_after_import=True)
    else:
        cmd = safe_module_cmd(tools.python_exe, "unittest", "discover")
    return [
        CheckSpec(
            name="tests",
            cmd=cmd,
            cwd=folder,
            fix_hint=fix_hint,
            install_hint="install pytest or use unittest",
        )
    ]


def _plan_ruff(
    folder: Path,
    *,
    fix: bool,
    tools: ToolProbe,
    files: tuple[Path, ...] | None = None,
    excludes: tuple[str, ...] = (),
) -> CheckSpec:
    """Plan the ruff lint check."""
    fix_hint = f"run 'python3 gate.py {folder} --fix' or replace flagged code"
    install_hint = "missing tool (pip install ruff)"
    if not tools.has_module("ruff"):
        return _skipped("ruff", folder, install_hint, fix_hint)
    args = list(
        safe_module_cmd(
            tools.python_exe,
            "ruff",
            "check",
            "--output-format",
            "concise",
            "--force-exclude",
        )
    )
    for name in excludes:
        args.extend(["--extend-exclude", name])
    if fix:
        args.append("--fix")
    if files is not None:
        args.extend(str(p) for p in files)
    else:
        args.append(str(folder))
    return CheckSpec(
        name="ruff", cmd=tuple(args), cwd=folder, fix_hint=fix_hint, install_hint=install_hint
    )


def _plan_vulture(
    folder: Path,
    config: GateConfig,
    tools: ToolProbe,
) -> CheckSpec:
    """Plan the vulture dead-code check."""
    fix_hint = "remove dead code or add intentional symbols to vulture_whitelist.py"
    install_hint = "missing tool (pip install vulture)"
    if not tools.has_module("vulture"):
        return _skipped("vulture", folder, install_hint, fix_hint)
    args = list(
        safe_module_cmd(
            tools.python_exe,
            "vulture",
            str(folder),
            "--min-confidence",
            str(config.min_confidence),
        )
    )
    patterns = ",".join(f"*/{name}/*" for name in sorted(effective_excludes(config)))
    args.extend(["--exclude", patterns])
    whitelist = folder / "vulture_whitelist.py"
    if whitelist.is_file():
        args.append(str(whitelist))
    return CheckSpec(
        name="vulture", cmd=tuple(args), cwd=folder, fix_hint=fix_hint, install_hint=install_hint
    )


def _plan_complexipy(
    folder: Path, tools: ToolProbe, excludes: tuple[str, ...] = ()
) -> CheckSpec:
    """Plan the complexipy cognitive-complexity check."""
    fix_hint = "extract helper functions to lower cognitive complexity below threshold"
    install_hint = "missing tool (pip install complexipy)"
    command = tools.resolve_complexipy()
    if command is None:
        return _skipped("complexipy", folder, install_hint, fix_hint)
    return CheckSpec(
        name="complexipy",
        cmd=(
            *command, str(folder), "--failed", "--plain",
            *(arg for name in excludes for arg in ("--exclude", f"**/{name}/**")),
        ),
        cwd=folder,
        fix_hint=fix_hint,
        install_hint=install_hint,
    )


def _plan_importlinter(
    folder: Path,
    tools: ToolProbe,
    *,
    recent_files: tuple[Path, ...] | None = None,
) -> CheckSpec | None:
    """Plan the import-linter check if configured."""
    if not has_importlinter_config(folder):
        return None
    fix_hint = "move or invert imports to satisfy .importlinter contracts"
    if recent_files is not None and not any_file_in_packages(
        folder, recent_files, importlinter_root_packages(folder)
    ):
        return _skipped(
            "import-linter", folder, "no recent file in import-linter root package", fix_hint
        )
    install_hint = "missing tool (pip install import-linter)"
    cmd = tools.resolve_importlinter()
    if cmd is None:
        return _skipped("import-linter", folder, install_hint, fix_hint)
    return CheckSpec(
        name="import-linter", cmd=cmd, cwd=folder, fix_hint=fix_hint, install_hint=install_hint
    )


def _plan_cleancheck(
    folder: Path,
    tools: ToolProbe,
    *,
    json_output: bool = False,
    config_path: Path | None = None,
) -> CheckSpec:
    """Plan the cleancheck check."""
    fix_hint = "refactor flagged functions/modules or update .cleancheck-baseline.json"
    install_hint = f"missing tool ({CLEANCHECK_SCRIPT})"
    if not tools.cleancheck_exists(CLEANCHECK_SCRIPT):
        return _skipped("cleancheck", folder, install_hint, fix_hint)
    args = [tools.python_exe, str(CLEANCHECK_SCRIPT), str(folder)]
    if json_output:
        args.append("--json")
    if config_path is not None:
        args.extend(["--config", str(config_path)])
    baseline_file = folder / ".cleancheck-baseline.json"
    if baseline_file.is_file():
        args.extend(["--baseline", str(baseline_file)])
    return CheckSpec(
        name="cleancheck",
        cmd=tuple(args),
        cwd=folder,
        fix_hint=fix_hint,
        install_hint=install_hint,
    )


def _plan_tach(folder: Path, tools: ToolProbe) -> CheckSpec | None:
    """Plan the tach check if tach.toml exists."""
    if not (folder / "tach.toml").is_file():
        return None
    fix_hint = "update module boundaries or tach.toml dependencies"
    install_hint = "missing tool (pip install tach)"
    cmd = tools.resolve_tach()
    if cmd is None:
        return _skipped("tach", folder, install_hint, fix_hint)
    return CheckSpec(
        name="tach", cmd=cmd, cwd=folder, fix_hint=fix_hint, install_hint=install_hint
    )


def _plan_ty(folder: Path, tools: ToolProbe, excludes: tuple[str, ...] = ()) -> CheckSpec:
    """Plan the ty type check; advisory, so findings never fail the gate."""
    fix_hint = "optional: review ty's type findings (advisory, does not block the gate)"
    install_hint = "missing tool (uv tool install ty)"
    command = tools.resolve_ty()
    if command is None:
        return _skipped("ty", folder, install_hint, fix_hint)
    return CheckSpec(
        name="ty",
        cmd=(
            *command, "check", "--output-format", "concise", "--no-progress",
            *(arg for name in excludes for arg in ("--exclude", f"**/{name}/")),
            str(folder),
        ),
        cwd=folder,
        fix_hint=fix_hint,
        install_hint=install_hint,
        advisory=True,
    )


def _apply_skip(spec: CheckSpec | None, config: GateConfig) -> CheckSpec | None:
    """Mark a planned check as skipped if listed in config.skip."""
    if spec is None:
        return None
    if spec.name in config.skip:
        return _skipped(spec.name, spec.cwd, "skipped in gate.toml", spec.fix_hint)
    return spec


def plan_checks(
    folder: Path,
    config: GateConfig,
    *,
    has_tests: bool,
    fix: bool,
    hook_mode: bool,
    tools: ToolProbe,
    recent_files: tuple[Path, ...] | None = None,
) -> list[CheckSpec]:
    """Build the ordered list of checks to run for folder."""
    fast_only = hook_mode and not config.hook_full
    excludes = tuple(sorted(effective_excludes(config)))
    candidates: list[CheckSpec | None] = []
    if not fast_only:
        if config.test_dirs and "tests" in config.skip:
            candidates.append(
                _skipped(
                    "tests",
                    folder,
                    "skipped in gate.toml",
                    "fix failing assertions or test setup in the reported test files",
                )
            )
        else:
            candidates.extend(
                _plan_tests(folder, has_tests=has_tests, tools=tools, test_dirs=config.test_dirs)
            )
    candidates.append(
        _plan_ruff(folder, fix=fix, tools=tools, files=recent_files, excludes=excludes)
    )
    if not fast_only:
        candidates.append(_plan_vulture(folder, config, tools))
        candidates.append(_plan_complexipy(folder, tools, excludes))
    candidates.append(_plan_importlinter(folder, tools, recent_files=recent_files))
    candidates.append(
        _plan_cleancheck(folder, tools, json_output=hook_mode, config_path=config.cleancheck_config)
    )
    if not fast_only:
        candidates.append(_plan_tach(folder, tools))
        candidates.append(_plan_ty(folder, tools, excludes))

    planned: list[CheckSpec] = []
    for item in candidates:
        resolved = _apply_skip(item, config)
        if resolved is not None:
            planned.append(resolved)
    return planned


def extract_json_list(data: object, keys: tuple[str, ...]) -> list[object] | None:
    """Return a list from JSON data directly or under the first matching dict key."""
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in keys:
            val = data.get(key)
            if isinstance(val, list):
                return val
    return None


def extract_findings(
    stdout: str, stderr: str, *, is_tests: bool = False
) -> tuple[int, tuple[str, ...]]:
    """Extract non-empty output lines as findings and return (count, top_10)."""
    raw_lines = [
        line.rstrip()
        for line in stdout.splitlines()
        if line.strip() and not _SUMMARY_LINE.match(line.strip())
    ]
    if is_tests:
        failed = [line for line in raw_lines if "FAILED" in line]
        raw_lines = failed or raw_lines
    if not raw_lines:
        raw_lines = [line.rstrip() for line in stderr.splitlines() if line.strip()]
    if not raw_lines:
        return 1, ("check failed with no output",)
    return len(raw_lines), tuple(raw_lines[:10])


def _invoked_module(cmd: tuple[str, ...]) -> str | None:
    """Return the module name if cmd runs `python [-P] -m <mod>` or safe `-c`."""
    if "-m" in cmd:
        idx = cmd.index("-m")
        return cmd[idx + 1] if idx + 1 < len(cmd) else None
    if "-c" in cmd:
        idx = cmd.index("-c")
        return cmd[idx + 2] if idx + 2 < len(cmd) else None
    return None


def _tool_module_missing(spec: CheckSpec, stderr: str) -> bool:
    """True only when the checking tool itself is absent, not a module of the user's project."""
    mod = _invoked_module(spec.cmd)
    if mod is None:
        return False
    return f"No module named {mod}" in stderr or f"No module named '{mod}'" in stderr


def parse_outcome(spec: CheckSpec, outcome: RunOutcome) -> CheckResult:
    """Convert a CheckSpec and RunOutcome into a normalized CheckResult."""
    if outcome.missing_tool or _tool_module_missing(spec, outcome.stderr):
        return CheckResult(
            name=spec.name,
            status=SKIPPED,
            detail=spec.install_hint or "tool not installed",
        )
    if outcome.timed_out:
        return CheckResult(
            name=spec.name,
            status=FAIL,
            count=1,
            findings=("check timed out",),
            fix_hint=spec.fix_hint,
            detail="timed out",
        )
    if outcome.returncode == 0:
        return CheckResult(name=spec.name, status=PASS, count=0)
    count, findings = extract_findings(
        outcome.stdout, outcome.stderr, is_tests=spec.name == "tests"
    )
    return CheckResult(
        name=spec.name,
        status=ADVISORY if spec.advisory else FAIL,
        count=count,
        findings=findings,
        fix_hint=spec.fix_hint,
    )
