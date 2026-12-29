"""`gate.py --init`: write .cleancheck-baseline.json and .gate-baseline.json."""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from pathlib import Path

from baseline import BASELINE_NAME, BASELINED_CHECKS, Key, keys_to_json, parse_findings
from checks import ToolProbe, extract_json_list, plan_checks
from cleancheck_cfg import cleancheck_config
from config import effective_excludes, find_python_files, load_config
from models import CLEANCHECK_SCRIPT, GateConfig, RunOutcome
from runner import SystemToolProbe, run_command
from scans import findings_to_keys, scan_secrets, scan_silenced

ExecFn = Callable[[tuple[str, ...], Path, float | None], RunOutcome]


def _count_cleancheck_entries(baseline_path: Path) -> int:
    """Count baselined findings in a .cleancheck-baseline.json file."""
    data = json.loads(baseline_path.read_text(encoding="utf-8"))
    items = extract_json_list(data, ("findings", "entries", "items"))
    if items is not None:
        return len(items)
    if isinstance(data, dict):
        count = data.get("count")
        return count if isinstance(count, int) else len(data)
    return 0


def _write_cleancheck_baseline(
    folder: Path, config: GateConfig, probe: ToolProbe, exec_fn: ExecFn
) -> str | None:
    """Run cleancheck --write-baseline; return an error message or None."""
    if not probe.cleancheck_exists(CLEANCHECK_SCRIPT):
        return f"cleancheck not found: {CLEANCHECK_SCRIPT}"
    target = folder / ".cleancheck-baseline.json"
    with cleancheck_config(folder, tuple(sorted(effective_excludes(config)))) as cc_config:
        cmd = [probe.python_exe, str(CLEANCHECK_SCRIPT), str(folder)]
        if cc_config is not None:
            cmd.extend(["--config", str(cc_config)])
        cmd.extend(["--write-baseline", str(target)])
        outcome = exec_fn(tuple(cmd), folder, None)
    if outcome.returncode != 0:
        return outcome.stderr.strip() or outcome.stdout.strip() or outcome.error or "failed"
    return None


def _collect_gate_keys(
    folder: Path, config: GateConfig, probe: ToolProbe, exec_fn: ExecFn
) -> tuple[dict[str, int], list[Key], str | None]:
    """Run ruff, vulture and complexipy; return (counts, keys, error)."""
    specs = plan_checks(folder, config, has_tests=False, fix=False, hook_mode=False, tools=probe)
    counts: dict[str, int] = {}
    keys: list[Key] = []
    for spec in (s for s in specs if s.name in BASELINED_CHECKS and not s.skip_reason):
        outcome = exec_fn(spec.cmd, spec.cwd, None)
        if outcome.timed_out:
            return counts, keys, f"{spec.name} timed out"
        found = [key for _, key in parse_findings(spec.name, outcome.stdout, folder)]
        counts[spec.name] = len(found)
        keys.extend(found)
    py_files = find_python_files(folder, effective_excludes(config))
    for name, scan_fn in (("silenced", scan_silenced), ("secrets", scan_secrets)):
        if name in config.skip:
            continue
        found_keys = findings_to_keys(scan_fn(py_files, folder))
        counts[name] = len(found_keys)
        keys.extend(found_keys)
    return counts, keys, None


def init_baseline(
    folder: Path,
    *,
    force: bool = False,
    tools: ToolProbe | None = None,
    exec_fn: ExecFn = run_command,
) -> int:
    """Write both baselines (cleancheck, then ruff/vulture/complexipy)."""
    existing = [n for n in (".cleancheck-baseline.json", BASELINE_NAME) if (folder / n).exists()]
    if existing and not force:
        sys.stderr.write(
            f"gate: baseline already exists: {folder / existing[0]} (use --force to overwrite)\n"
        )
        return 2
    probe = tools if tools is not None else SystemToolProbe(sys.executable)
    config = load_config(folder)
    error = _write_cleancheck_baseline(folder, config, probe, exec_fn)
    counts, keys, gate_error = _collect_gate_keys(folder, config, probe, exec_fn)
    error = error or gate_error
    if error:
        sys.stderr.write(f"gate: --init failed: {error}\n")
        return 2
    (folder / BASELINE_NAME).write_text(keys_to_json(keys), encoding="utf-8")
    cc_path = folder / ".cleancheck-baseline.json"
    cc_count = _count_cleancheck_entries(cc_path) if cc_path.is_file() else 0
    detail = ", ".join(f"{name} {n}" for name, n in counts.items())
    sys.stdout.write(f"Baselined {cc_count} findings in {cc_path}\n")
    sys.stdout.write(f"Baselined {len(keys)} findings in {folder / BASELINE_NAME} ({detail})\n")
    return 0
