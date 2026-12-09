"""Hand gate.toml `exclude` to cleancheck through a temporary --config file."""

from __future__ import annotations

import json
import tempfile
import tomllib
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path


def _dump_toml(data: dict[str, object]) -> str:
    """Write cleancheck.toml-shaped data (scalars, string lists, one table level)."""
    scalars = {k: v for k, v in data.items() if not isinstance(v, dict)}
    tables = {k: v for k, v in data.items() if isinstance(v, dict)}
    lines = [f"{json.dumps(k)} = {json.dumps(v)}" for k, v in scalars.items()]
    for name, table in tables.items():
        lines.append(f"\n[{json.dumps(name)}]")
        lines.extend(f"{json.dumps(k)} = {json.dumps(v)}" for k, v in table.items())
    return "\n".join(lines) + "\n"


def merged_cleancheck_toml(existing: str, excludes: tuple[str, ...]) -> str:
    """Return cleancheck.toml text: the folder's own settings plus extra excludes."""
    data = tomllib.loads(existing) if existing.strip() else {}
    current = data.get("exclude")
    kept = [str(x) for x in current] if isinstance(current, list) else []
    data["exclude"] = kept + [x for x in excludes if x not in kept]
    return _dump_toml(data)


@contextmanager
def cleancheck_config(folder: Path, excludes: tuple[str, ...]) -> Iterator[Path | None]:
    """Yield a temporary cleancheck config carrying `excludes` (None when there are none)."""
    if not excludes:
        yield None
        return
    own = folder / "cleancheck.toml"
    existing = own.read_text(encoding="utf-8") if own.is_file() else ""
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "cleancheck.toml"
        target.write_text(merged_cleancheck_toml(existing, excludes), encoding="utf-8")
        yield target
