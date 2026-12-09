"""gate: one command that checks Python code quality."""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from baseline import Key, apply_baseline, load_baseline
from checks import ToolProbe, extract_json_list, parse_outcome, plan_checks
from cleancheck_cfg import cleancheck_config
from config import (
    effective_excludes,
    filter_recent_files,
    find_hook_python_files,
    find_python_files,
    has_test_files,
    load_config,
)
from formatter import format_json, format_text
from initbase import init_baseline
from models import (
    FAIL,
    PASS,
    SKIPPED,
    CheckResult,
    CheckSpec,
    GateConfig,
    RunOutcome,
)
from runner import SystemToolProbe, git_changed_paths, run_command

HOOK_BUDGET_SECONDS = 20.0

ExecFn = Callable[[tuple[str, ...], Path, float | None], RunOutcome]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for gate."""
    parser = argparse.ArgumentParser(
        prog="gate.py",
        description="Run code quality checks against a Python folder.",
    )
    parser.add_argument("folder", nargs="?", default=None, help="Target folder")
    parser.add_argument("--baseline", action="store_true", help="Use .cleancheck-baseline.json")
    parser.add_argument("--fix", action="store_true", help="Apply auto-fixes (ruff)")
    parser.add_argument("--json", action="store_true", dest="json_output", help="Emit JSON output")
    parser.add_argument("--hook", action="store_true", help="Run as Claude Code Stop hook")
    parser.add_argument(
        "--init", action="store_true", help="Write .cleancheck-baseline.json, .gate-baseline.json"
    )
    parser.add_argument(
        "--force", action="store_true", help="Overwrite existing baseline when used with --init"
    )
    return parser.parse_args(argv)


def _resolve_finding_path(item: object, folder: Path) -> Path | None:
    """Extract and resolve the file path from a cleancheck JSON finding."""
    if not isinstance(item, dict):
        return None
    raw = item.get("path") or item.get("file") or item.get("filename")
    if not isinstance(raw, str) or not raw:
        return None
    cand = Path(raw)
    return cand.resolve() if cand.is_absolute() else (folder / cand).resolve()


def _first_str(item: dict[object, object], keys: tuple[str, ...], default: str = "") -> str:
    """Return the first non-empty value for `keys` as a string."""
    for key in keys:
        val = item.get(key)
        if val:
            return str(val)
    return default


def _format_cleancheck_item(item: object) -> str:
    """Format a single cleancheck JSON finding dict into a concise line."""
    if not isinstance(item, dict):
        return str(item)
    raw_path = _first_str(item, ("path", "file", "filename"), "?")
    line = item.get("line") or item.get("lineno")
    loc = f"{raw_path}:{line}" if line is not None else raw_path
    code = _first_str(item, ("rule", "code", "kind"))
    msg = _first_str(item, ("message", "msg", "detail", "description"))
    tail = f"{code} {msg}".strip()
    return f"{loc}: {tail}" if tail else loc


def _filter_cleancheck_outcome(
    spec: CheckSpec,
    outcome: RunOutcome,
    folder: Path,
    recent_files: tuple[Path, ...],
) -> CheckResult:
    """Keep only cleancheck JSON findings whose path is in recent_files."""
    if outcome.missing_tool or outcome.timed_out or outcome.returncode == 0:
        return parse_outcome(spec, outcome)
    try:
        data = json.loads(outcome.stdout)
    except json.JSONDecodeError:
        return parse_outcome(spec, outcome)
    items = extract_json_list(data, ("findings", "issues", "results", "errors"))
    if items is None:
        return parse_outcome(spec, outcome)
    recent_resolved = {p.resolve() for p in recent_files}
    matched = [item for item in items if _resolve_finding_path(item, folder) in recent_resolved]
    if not matched:
        return CheckResult(name=spec.name, status=PASS, count=0)
    formatted = tuple(_format_cleancheck_item(item) for item in matched)
    return CheckResult(
        name=spec.name,
        status=FAIL,
        count=len(formatted),
        findings=formatted[:10],
        fix_hint=spec.fix_hint,
    )


def _judge(
    spec: CheckSpec, outcome: RunOutcome, folder: Path | None, baseline: frozenset[Key] | None
) -> CheckResult:
    """Turn an outcome into a result, removing baselined findings first."""
    if folder is not None:
        filtered = apply_baseline(spec, outcome, folder, baseline)
        if filtered is not None:
            return filtered
    return parse_outcome(spec, outcome)


def _execute_specs(
    specs: list[CheckSpec],
    exec_fn: ExecFn,
    budget_seconds: float | None,
    *,
    folder: Path | None = None,
    recent_files: tuple[Path, ...] | None = None,
    baseline: frozenset[Key] | None = None,
) -> tuple[list[CheckResult], bool]:
    """Run planned CheckSpecs sequentially within an optional time budget."""
    results: list[CheckResult] = []
    deadline = time.monotonic() + budget_seconds if budget_seconds is not None else None
    for spec in specs:
        if spec.skip_reason:
            results.append(CheckResult(name=spec.name, status=SKIPPED, detail=spec.skip_reason))
            continue
        remaining: float | None = None
        if deadline is not None:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return results, True
        outcome = exec_fn(spec.cmd, spec.cwd, remaining)
        if spec.name == "cleancheck" and recent_files is not None and folder is not None:
            result = _filter_cleancheck_outcome(spec, outcome, folder, recent_files)
        else:
            result = _judge(spec, outcome, folder, baseline)
        results.append(result)
        if outcome.timed_out:
            return results, True
    return results, False


def run_gate(
    folder: Path,
    *,
    fix: bool = False,
    hook_mode: bool = False,
    budget_seconds: float | None = None,
    tools: ToolProbe | None = None,
    exec_fn: ExecFn = run_command,
    config: GateConfig | None = None,
) -> tuple[list[CheckResult], int, bool]:
    """Run configured checks on folder and return (results, exit_code, timed_out)."""
    resolved_config = config if config is not None else load_config(folder)
    py_files = find_python_files(folder, effective_excludes(resolved_config))
    probe = tools if tools is not None else SystemToolProbe(sys.executable)
    with cleancheck_config(folder, resolved_config.exclude) as cc_config:
        specs = plan_checks(
            folder, replace(resolved_config, cleancheck_config=cc_config),
            has_tests=has_test_files(py_files), fix=fix, hook_mode=hook_mode, tools=probe,
        )
        results, timed_out = _execute_specs(
            specs, exec_fn, budget_seconds, folder=folder, baseline=load_baseline(folder),
        )
    has_failure = any(item.status == FAIL for item in results)
    return results, (2 if has_failure else 0), timed_out


def run_hook_mode(
    stdin_text: str,
    *,
    tools: ToolProbe | None = None,
    exec_fn: ExecFn = run_command,
    budget_seconds: float = HOOK_BUDGET_SECONDS,
) -> int:
    """Execute Claude Code Stop hook mode; fail open on any error or timeout."""
    try:
        payload = json.loads(stdin_text) if stdin_text.strip() else {}
        if not isinstance(payload, dict) or payload.get("stop_hook_active") is True:
            return 0
        folder = Path(str(payload.get("cwd") or ".")).resolve()
        if not folder.is_dir():
            return 0
        config = load_config(folder)
        py_files = find_hook_python_files(folder, config)
        changed = git_changed_paths(folder, timeout=min(5.0, budget_seconds))
        if changed is None:
            recent_files = tuple(filter_recent_files(py_files, config.hook_recent_minutes))
        else:
            recent_files = tuple(p for p in py_files if p.resolve() in changed)
        if not recent_files:
            return 0
        probe = tools if tools is not None else SystemToolProbe(sys.executable)
        with cleancheck_config(folder, config.exclude) as cc_config:
            specs = plan_checks(
                folder, replace(config, cleancheck_config=cc_config),
                has_tests=has_test_files(py_files),
                fix=False, hook_mode=True, tools=probe, recent_files=recent_files,
            )
            results, timed_out = _execute_specs(
                specs, exec_fn, budget_seconds, folder=folder,
                recent_files=recent_files, baseline=load_baseline(folder),
            )
        if timed_out or not any(item.status == FAIL for item in results):
            return 0
        sys.stderr.write(format_text(results) + "\n")
        return 2
    except (OSError, ValueError, TypeError, KeyError):
        return 0


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for gate."""
    args = parse_args(argv)
    if args.hook:
        return run_hook_mode(sys.stdin.read())
    target = Path(args.folder if args.folder is not None else ".").resolve()
    if not target.is_dir():
        sys.stderr.write(f"gate: folder not found: {target}\n")
        return 2
    if args.init:
        return init_baseline(target, force=args.force)
    # --baseline is accepted on CLI; cleancheck uses .cleancheck-baseline.json if present.
    _ = args.baseline
    try:
        results, exit_code, _ = run_gate(target, fix=args.fix, hook_mode=False)
    except ValueError as exc:
        sys.stderr.write(f"gate: {exc}\n")
        return 2
    output = format_json(target, results, exit_code) if args.json_output else format_text(results)
    sys.stdout.write(output + "\n")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
