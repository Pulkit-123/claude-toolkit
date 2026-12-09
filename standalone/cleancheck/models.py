"""Core data models and suppression helpers for cleancheck."""

import ast
import re
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_SKIP_DIRS = frozenset(
    {
        ".git",
        "__pycache__",
        "node_modules",
        "venv",
        ".venv",
        "build",
        "dist",
        "_backups",
        "third_party",
    }
)

DEFAULT_THRESHOLDS = {
    "file_long": 500,
    "func_long": 60,
    "func_complex": 12,
    "nest_deep": 4,
    "args_many": 7,
    "dup_min_lines": 8,
}

PY_EXTENSIONS = frozenset({".py"})
JS_EXTENSIONS = frozenset({".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"})

_IGNORE_RE = re.compile(r"(?:#|//)\s*cleancheck:\s*ignore\s+([A-Z0-9_,\s]+)")


@dataclass(frozen=True)
class Config:
    """Configuration thresholds, exclusions, and layer rules."""

    thresholds: dict[str, int] = field(default_factory=lambda: dict(DEFAULT_THRESHOLDS))
    exclude: frozenset[str] = DEFAULT_SKIP_DIRS
    layers: dict[str, tuple[str, ...]] = field(default_factory=dict)

    def limit(self, key: str) -> int:
        """Return the integer threshold for a rule key."""
        return self.thresholds.get(key, DEFAULT_THRESHOLDS[key])


@dataclass(frozen=True)
class Finding:
    """A single code quality finding."""

    path: str
    line: int
    rule: str
    name: str
    message: str

    def baseline_key(self) -> tuple[str, str, str]:
        """Return the line-independent key used for baseline matching."""
        return (self.path, self.rule, self.name)

    def format_line(self) -> str:
        """Format finding as `path:line  RULE  message`."""
        return f"{self.path}:{self.line}  {self.rule}  {self.message}"


@dataclass
class ParsedFile:
    """In-memory representation of a scanned source file."""

    rel_path: str
    abs_path: Path
    lines: list[str]
    config: Config
    tree: ast.Module | None = None
    is_js: bool = False
    module_name: str = ""


def parse_ignored_rules(line_text: str) -> set[str]:
    """Extract suppressed rule names from a line comment."""
    match = _IGNORE_RE.search(line_text)
    if not match:
        return set()
    raw = match.group(1)
    return {part.strip() for part in raw.split(",") if part.strip()}


def is_suppressed(
    lines: list[str],
    rule: str,
    line: int,
    alt_line: int | None = None,
) -> bool:
    """Return True if rule is suppressed on line, alt_line, or file header."""
    if rule == "FILE_LONG":
        return any(
            rule in parse_ignored_rules(lines[idx]) for idx in range(min(5, len(lines)))
        )

    for target in (line, alt_line):
        if target is None or not (1 <= target <= len(lines)):
            continue
        if rule in parse_ignored_rules(lines[target - 1]):
            return True
        if (
            target > 1
            and lines[target - 2].lstrip().startswith(("#", "//"))
            and rule in parse_ignored_rules(lines[target - 2])
        ):
            return True
    return False
