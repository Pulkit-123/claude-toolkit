"""Pure text and JSON result formatting for gate."""

from __future__ import annotations

import json
from pathlib import Path

from models import ADVISORY, FAIL, PASS, CheckResult

MAX_FINDINGS_PER_CHECK = 10
MAX_TOTAL_LINES = 58
ADVISORY_FINDINGS = 5


def _format_summary(results: list[CheckResult]) -> list[str]:
    """Render the summary table header and rows."""
    lines = [
        f"{'check':<15} {'status':<8} {'count':>5}  detail",
        f"{'-' * 15} {'-' * 8} {'-' * 5}  {'-' * 20}",
    ]
    for item in results:
        detail = item.detail if item.detail else ""
        row = f"{item.name:<15} {item.status:<8} {item.count:>5}"
        lines.append(f"{row}  {detail}".rstrip())
    return lines


def _format_failure_block(
    item: CheckResult,
    finding_cap: int,
) -> list[str]:
    """Render findings and fix hint for a single failing check."""
    lines = ["", f"[{item.name}] ({item.count} findings)"]
    shown = list(dict.fromkeys(item.findings))[:finding_cap]
    for finding in shown:
        lines.append(f"  {finding}")
    if item.fix_hint:
        lines.append(f"fix: {item.fix_hint}")
    return lines


def _format_advisory_block(item: CheckResult) -> list[str]:
    """Render a few findings of an advisory (non-blocking) check."""
    lines = ["", f"[{item.name}] ({item.count} findings, advisory: does not block)"]
    shown = list(dict.fromkeys(item.findings))[:ADVISORY_FINDINGS]
    lines.extend(f"  {finding}" for finding in shown)
    if item.fix_hint:
        lines.append(f"fix: {item.fix_hint}")
    return lines


def format_text(
    results: list[CheckResult],
    max_lines: int = MAX_TOTAL_LINES,
) -> str:
    """Format summary table and failing check details under 60 lines."""
    lines = _format_summary(results)
    failures = [item for item in results if item.status == FAIL]
    advisories = [item for item in results if item.status == ADVISORY]
    if not failures:
        for item in advisories:
            lines.extend(_format_advisory_block(item))
        return "\n".join(lines[:max_lines])

    remaining = max(0, max_lines - len(lines))
    overhead = 3 * len(failures)
    if remaining <= overhead:
        finding_cap = 0
    else:
        finding_cap = min(
            MAX_FINDINGS_PER_CHECK,
            (remaining - overhead) // len(failures),
        )
        finding_cap = max(1, finding_cap)

    for item in failures:
        lines.extend(_format_failure_block(item, finding_cap))
    for item in advisories:
        lines.extend(_format_advisory_block(item))

    return "\n".join(lines[:max_lines])


def format_json(
    folder: Path,
    results: list[CheckResult],
    exit_code: int,
) -> str:
    """Format check results as machine-readable JSON."""
    payload = {
        "folder": str(folder),
        "status": FAIL if exit_code != 0 else PASS,
        "exit_code": exit_code,
        "checks": [
            {
                "name": item.name,
                "status": item.status,
                "count": item.count,
                "findings": list(item.findings[:MAX_FINDINGS_PER_CHECK]),
                "fix_hint": item.fix_hint,
                "detail": item.detail,
            }
            for item in results
        ],
    }
    return json.dumps(payload, indent=2)
