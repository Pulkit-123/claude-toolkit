"""Filesystem discovery and AST parsing for cleancheck."""

import ast
import os
from pathlib import Path

from config import resolve_dir_config
from models import JS_EXTENSIONS, PY_EXTENSIONS, Config, ParsedFile


def _rel_module_name(rel_path: Path) -> str:
    """Convert a relative Python file path to a dotted module name."""
    parts = list(rel_path.with_suffix("").parts)
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def _read_lines(file_path: Path) -> list[str] | None:
    """Read file lines as UTF-8 with replacement on decode errors."""
    try:
        text = file_path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    return text.splitlines()


def _parse_python(text: str, filename: str) -> ast.Module | None:
    """Parse Python source into an AST, returning None on syntax errors."""
    try:
        return ast.parse(text, filename=filename)
    except SyntaxError:
        return None


def _collect_dir(
    root: Path,
    current_dir: Path,
    parent_config: Config,
    is_root: bool,
    results: list[ParsedFile],
) -> None:
    """Recursively collect and parse source files under current_dir."""
    dir_config = (
        parent_config if is_root else resolve_dir_config(current_dir, parent_config)
    )
    try:
        entries = sorted(os.scandir(current_dir), key=lambda e: e.name)
    except OSError:
        return

    for entry in entries:
        if entry.is_dir(follow_symlinks=False):
            if entry.name not in dir_config.exclude:
                _collect_dir(root, Path(entry.path), dir_config, False, results)
        elif entry.is_file(follow_symlinks=False):
            _process_file(root, Path(entry.path), dir_config, results)


def _process_file(
    root: Path,
    file_path: Path,
    config: Config,
    results: list[ParsedFile],
) -> None:
    """Parse a single Python or JS/TS file if its extension matches."""
    suffix = file_path.suffix.lower()
    if suffix not in PY_EXTENSIONS and suffix not in JS_EXTENSIONS:
        return

    lines = _read_lines(file_path)
    if lines is None:
        return

    rel_path = file_path.relative_to(root)
    rel_posix = rel_path.as_posix()
    is_js = suffix in JS_EXTENSIONS
    tree = None if is_js else _parse_python("\n".join(lines), rel_posix)
    if not is_js and tree is None:
        return

    mod_name = "" if is_js else _rel_module_name(rel_path)
    results.append(
        ParsedFile(
            rel_path=rel_posix,
            abs_path=file_path,
            lines=lines,
            config=config,
            tree=tree,
            is_js=is_js,
            module_name=mod_name,
        )
    )


def scan_folder(root: Path, root_config: Config) -> list[ParsedFile]:
    """Walk root and return all parsed Python and JS/TS files."""
    results: list[ParsedFile] = []
    if root.is_file():
        _process_file(root.parent, root, root_config, results)
        return results
    _collect_dir(root, root, root_config, True, results)
    return results
