"""Configuration loading (TOML) and baseline persistence (JSON)."""

import json
import tomllib
from pathlib import Path

from models import DEFAULT_SKIP_DIRS, DEFAULT_THRESHOLDS, Config, Finding


def _parse_thresholds(data: dict, base: dict[str, int]) -> dict[str, int]:
    """Merge threshold overrides from top-level or [thresholds] table."""
    merged = dict(base)
    sources = [data]
    if isinstance(data.get("thresholds"), dict):
        sources.append(data["thresholds"])

    for src in sources:
        for key in DEFAULT_THRESHOLDS:
            if key in src and isinstance(src[key], int) and not isinstance(src[key], bool):
                merged[key] = src[key]
            elif key.upper() in src and isinstance(src[key.upper()], int) and not isinstance(src[key.upper()], bool):
                merged[key] = src[key.upper()]
    return merged


def _parse_layers(
    data: dict, base: dict[str, tuple[str, ...]]
) -> dict[str, tuple[str, ...]]:
    """Merge [layers] allowed-dependency mapping."""
    raw_layers = data.get("layers")
    if not isinstance(raw_layers, dict):
        return base
    merged = dict(base)
    for layer, allowed in raw_layers.items():
        if isinstance(allowed, list):
            merged[str(layer)] = tuple(str(item) for item in allowed)
    return merged


def merge_toml_file(toml_path: Path, base: Config) -> Config:
    """Load a cleancheck.toml file and merge it on top of base Config."""
    with toml_path.open("rb") as fh:
        data = tomllib.load(fh)

    thresholds = _parse_thresholds(data, base.thresholds)
    exclude = set(base.exclude)
    if isinstance(data.get("exclude"), list):
        exclude.update(str(item) for item in data["exclude"])
    layers = _parse_layers(data, base.layers)

    return Config(
        thresholds=thresholds,
        exclude=frozenset(exclude),
        layers=layers,
    )


def load_root_config(root: Path, config_path: Path | None) -> Config:
    """Load initial Config from --config or <root>/cleancheck.toml."""
    base = Config(
        thresholds=dict(DEFAULT_THRESHOLDS),
        exclude=DEFAULT_SKIP_DIRS,
        layers={},
    )
    target = config_path if config_path is not None else root / "cleancheck.toml"
    if target.is_file():
        return merge_toml_file(target, base)
    return base


def resolve_dir_config(directory: Path, parent_config: Config) -> Config:
    """Return Config for a subdirectory, merging local cleancheck.toml if present."""
    local_toml = directory / "cleancheck.toml"
    if local_toml.is_file():
        return merge_toml_file(local_toml, parent_config)
    return parent_config


def load_baseline(path: Path) -> set[tuple[str, str, str]]:
    """Load baseline keys (path, rule, name) from a JSON file."""
    with path.open("r", encoding="utf-8") as fh:
        payload = json.load(fh)
    entries = payload.get("findings", []) if isinstance(payload, dict) else payload
    keys: set[tuple[str, str, str]] = set()
    for item in entries:
        if isinstance(item, dict):
            keys.add(
                (
                    str(item.get("path", "")),
                    str(item.get("rule", "")),
                    str(item.get("name", "")),
                )
            )
    return keys


def write_baseline(path: Path, findings: list[Finding]) -> None:
    """Write findings to a JSON baseline file (keyed by path, rule, name)."""
    seen: set[tuple[str, str, str]] = set()
    records: list[dict[str, str]] = []
    for item in findings:
        key = item.baseline_key()
        if key not in seen:
            seen.add(key)
            records.append(
                {
                    "path": item.path,
                    "rule": item.rule,
                    "name": item.name,
                }
            )
    records.sort(key=lambda r: (r["path"], r["rule"], r["name"]))
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        json.dump({"findings": records}, fh, indent=2)
        fh.write("\n")
