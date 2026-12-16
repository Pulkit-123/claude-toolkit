"""Gate-wide baseline for ruff, vulture and complexipy findings (.gate-baseline.json).

Findings are keyed without line numbers so old code can move freely:
  ruff:       path + rule code + message + ordinal within (path, code, message)
  vulture:    path + unused name + kind (+ ordinal for exact duplicates)
  complexipy: path + function name (+ ordinal for exact duplicates)
A baseline only suppresses; it never grows silently (only --init writes it).
"""

from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from models import FAIL, PASS, CheckResult, CheckSpec, RunOutcome

BASELINE_NAME = ".gate-baseline.json"
BASELINED_CHECKS = ("ruff", "vulture", "complexipy", "silenced", "secrets")

_RUFF = re.compile(r"^(?P<path>.+?):\d+:\d+: (?P<code>[A-Z]+\d+) (?:\[\*\] )?(?P<msg>.*)$")
_VULTURE = re.compile(r"^(?P<path>.+?):\d+: (?P<msg>.*?)(?: \(\d+% confidence\))?$")
_VULTURE_NAME = re.compile(r"^unused (?P<kind>[\w ]+?) '(?P<name>.+)'$")
_COMPLEXIPY = re.compile(r"^(?P<path>.+?):\d+ (?P<name>\S.*?) \d+$")
_LINE_REF = re.compile(r"\bline \d+")

Key = tuple[str, str, str, str, int]


@dataclass(frozen=True)
class Finding:
    """One parsed tool finding; `text` is the original output line."""

    check: str
    path: str
    name: str
    kind: str
    text: str


def _norm_path(raw: str, folder: Path) -> str:
    """Return a folder-relative posix path for a path printed by a tool."""
    path = Path(raw.strip().replace("\\", "/"))
    if path.is_absolute():
        for base in (folder, folder.resolve()):
            try:
                return path.relative_to(base).as_posix()
            except ValueError:
                continue
    return path.as_posix()


def _parse_line(check: str, line: str, folder: Path) -> Finding | None:
    """Parse one output line of `check`; None when it is not a finding."""
    text = line.rstrip()
    if check == "ruff":
        m = _RUFF.match(text)
        if m:
            name = f"{m['code']} {_LINE_REF.sub('line N', m['msg'])}"
            return Finding(check, _norm_path(m["path"], folder), name, "", text)
    elif check == "vulture":
        m = _VULTURE.match(text)
        if m:
            parts = _VULTURE_NAME.match(m["msg"])
            kind, name = (parts["kind"], parts["name"]) if parts else (m["msg"], "")
            return Finding(check, _norm_path(m["path"], folder), name, kind, text)
    elif check == "complexipy":
        m = _COMPLEXIPY.match(text)
        if m:
            return Finding(check, _norm_path(m["path"], folder), m["name"], "", text)
    return None


def parse_findings(check: str, stdout: str, folder: Path) -> list[tuple[Finding, Key]]:
    """Parse tool output into findings with their stable baseline keys."""
    seen: Counter[tuple[str, str, str, str]] = Counter()
    parsed: list[tuple[Finding, Key]] = []
    for line in stdout.splitlines():
        finding = _parse_line(check, line, folder)
        if finding is None:
            continue
        base = (finding.check, finding.path, finding.name, finding.kind)
        parsed.append((finding, (*base, seen[base])))
        seen[base] += 1
    return parsed


def keys_to_json(keys: list[Key]) -> str:
    """Serialize baseline keys as the .gate-baseline.json document."""
    entries = [
        {"check": c, "path": p, "name": n, "kind": k, "ordinal": o}
        for c, p, n, k, o in sorted(keys)
    ]
    return json.dumps({"version": 1, "findings": entries}, indent=2) + "\n"


def load_baseline(folder: Path) -> frozenset[Key] | None:
    """Load baseline keys from folder; None if the file is absent. Raises ValueError if bad."""
    path = folder / BASELINE_NAME
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        return frozenset(
            (str(e["check"]), str(e["path"]), str(e["name"]), str(e["kind"]), int(e["ordinal"]))
            for e in payload["findings"]
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"unreadable {path}: {exc}") from exc


def apply_baseline(
    spec: CheckSpec, outcome: RunOutcome, folder: Path, baseline: frozenset[Key] | None
) -> CheckResult | None:
    """Drop baselined findings from a failed check; None means 'not applicable'."""
    if baseline is None or spec.name not in BASELINED_CHECKS:
        return None
    if outcome.missing_tool or outcome.timed_out or outcome.returncode == 0:
        return None
    parsed = parse_findings(spec.name, outcome.stdout, folder)
    if not parsed:
        return None
    new = tuple(f.text for f, key in parsed if key not in baseline)
    if not new:
        return CheckResult(name=spec.name, status=PASS, count=0)
    return CheckResult(
        name=spec.name, status=FAIL, count=len(new), findings=new[:10], fix_hint=spec.fix_hint
    )
