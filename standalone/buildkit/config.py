"""Configuration loading and project file discovery for gate."""

from __future__ import annotations

import configparser
import os
import time
import tomllib
from pathlib import Path

from models import GateConfig

DEFAULT_EXCLUDES: frozenset[str] = frozenset(
    {
        "venv",
        ".venv",
        "node_modules",
        "_backups",
        "third_party",
        "third-party",  # cloned tools we read but never lint or refactor
        "build",
        "__pycache__",
        ".git",
    }
)


def load_config(folder: Path) -> GateConfig:
    """Load optional gate.toml from folder, returning defaults if absent."""
    config_path = folder / "gate.toml"
    if not config_path.is_file():
        return GateConfig()
    data = tomllib.loads(config_path.read_text(encoding="utf-8"))
    raw_exclude = data.get("exclude", ())
    raw_skip = data.get("skip", ())
    raw_hook_skip = data.get("hook_skip_folders", ())
    raw_test_dirs = data.get("test_dirs", ())
    min_conf = data.get("min_confidence", 80)
    recent_minutes = data.get("hook_recent_minutes", 45)
    return GateConfig(
        exclude=tuple(str(item) for item in raw_exclude),
        hook_full=bool(data.get("hook_full", False)),
        min_confidence=int(min_conf),
        skip=tuple(str(item) for item in raw_skip),
        hook_recent_minutes=int(recent_minutes),
        hook_skip_folders=tuple(str(item) for item in raw_hook_skip),
        test_dirs=tuple(str(item) for item in raw_test_dirs),
    )


def effective_excludes(config: GateConfig) -> frozenset[str]:
    """Combine built-in excludes with user-configured excludes."""
    return DEFAULT_EXCLUDES | frozenset(config.exclude)


def find_python_files(
    folder: Path,
    excludes: frozenset[str],
    *,
    skip_marker: str | None = None,
) -> list[Path]:
    """Return all .py files under folder, pruning excluded directories."""
    if not folder.is_dir():
        return []
    found: list[Path] = []
    for root, dirnames, filenames in os.walk(folder):
        if skip_marker and skip_marker in filenames:
            dirnames[:] = []
            continue
        dirnames[:] = sorted(d for d in dirnames if d not in excludes)
        root_path = Path(root)
        for name in sorted(filenames):
            if name.endswith(".py") and name not in excludes:
                found.append(root_path / name)
    return found


def find_hook_python_files(folder: Path, config: GateConfig) -> list[Path]:
    """Discover .py files for hook mode, honoring hook_skip_folders and .gate-off."""
    if folder.name in config.hook_skip_folders:
        return []
    excludes = effective_excludes(config) | frozenset(config.hook_skip_folders)
    return find_python_files(folder, excludes, skip_marker=".gate-off")


def filter_recent_files(
    files: list[Path],
    minutes: int,
    *,
    now: float | None = None,
) -> list[Path]:
    """Return files whose mtime is within the last `minutes` minutes."""
    cutoff = (now if now is not None else time.time()) - minutes * 60
    recent: list[Path] = []
    for path in files:
        try:
            if path.stat().st_mtime >= cutoff:
                recent.append(path)
        except OSError:
            continue
    return recent


def parse_git_status_z(stdout: str, toplevel: Path) -> set[Path]:
    """Parse `git status --porcelain -z` output into resolved target paths."""
    paths: set[Path] = set()
    entries = stdout.split("\0")
    idx = 0
    while idx < len(entries):
        entry = entries[idx]
        idx += 1
        if len(entry) < 4:
            continue
        x_flag, y_flag = entry[0], entry[1]
        rel_path = entry[3:]
        if x_flag in ("R", "C") or y_flag in ("R", "C"):
            idx += 1
        if x_flag == "!" or y_flag == "!":
            continue
        if y_flag == "D" or (x_flag == "D" and y_flag == " "):
            continue
        paths.add((toplevel / rel_path).resolve())
    return paths


def has_test_files(py_files: list[Path]) -> bool:
    """Return True if any Python file matches standard test naming."""
    return any(p.name.startswith("test_") or p.name.endswith("_test.py") for p in py_files)


def has_importlinter_config(folder: Path) -> bool:
    """Return True if .importlinter or [tool.importlinter] is configured."""
    if (folder / ".importlinter").is_file():
        return True
    pyproject = folder / "pyproject.toml"
    if not pyproject.is_file():
        return False
    try:
        data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return False
    tool = data.get("tool")
    return isinstance(tool, dict) and "importlinter" in tool


def _parse_ini_packages(path: Path) -> tuple[str, ...]:
    """Read root_package / root_packages from a .importlinter INI file."""
    parser = configparser.ConfigParser()
    try:
        parser.read(path, encoding="utf-8")
    except (OSError, configparser.Error):
        return ()
    if not parser.has_section("importlinter"):
        return ()
    single = parser.get("importlinter", "root_package", fallback="").strip()
    multi = parser.get("importlinter", "root_packages", fallback="").strip()
    items = [single] if single else []
    items.extend(multi.split())
    return tuple(item for item in items if item)


def _parse_toml_packages(path: Path) -> tuple[str, ...]:
    """Read root_package / root_packages from [tool.importlinter] in pyproject.toml."""
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return ()
    section = data.get("tool", {}).get("importlinter")
    if not isinstance(section, dict):
        return ()
    items: list[str] = []
    single = section.get("root_package")
    if isinstance(single, str) and single.strip():
        items.append(single.strip())
    multi = section.get("root_packages")
    if isinstance(multi, list):
        items.extend(str(x).strip() for x in multi if str(x).strip())
    return tuple(items)


def importlinter_root_packages(folder: Path) -> tuple[str, ...]:
    """Return configured import-linter root package names for folder."""
    ini_path = folder / ".importlinter"
    if ini_path.is_file():
        return _parse_ini_packages(ini_path)
    toml_path = folder / "pyproject.toml"
    if toml_path.is_file():
        return _parse_toml_packages(toml_path)
    return ()


def _package_dirs(folder: Path, packages: tuple[str, ...]) -> list[Path]:
    """Resolve candidate filesystem directories for dotted package names."""
    dirs: list[Path] = []
    for pkg in packages:
        parts = [p for p in pkg.strip().split(".") if p]
        if parts:
            dirs.append((folder / Path(*parts)).resolve())
            dirs.append((folder / "src" / Path(*parts)).resolve())
    return dirs


def any_file_in_packages(
    folder: Path,
    files: list[Path] | tuple[Path, ...],
    packages: tuple[str, ...],
) -> bool:
    """Return True if any file sits inside one of the given Python packages."""
    pkg_dirs = _package_dirs(folder, packages)
    if not pkg_dirs:
        return False
    for file_path in files:
        resolved = file_path.resolve()
        if any(resolved.is_relative_to(pkg_dir) for pkg_dir in pkg_dirs):
            return True
    return False
