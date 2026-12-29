"""Print a compact index of reusable Python code in a folder, so it can be read before writing new code."""

from __future__ import annotations

import argparse
import ast
import os
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

SKIP_DIRS = {"__pycache__", "venv", "env", "site-packages", "third_party", "node_modules", "tests", "test"}
FIND_LIMIT = 15
CONFIG_NAME = "reuse-map.toml"


@dataclass
class Entry:
    path: str
    kind: str  # "module", "def", "class"
    name: str
    sig: str
    doc: str

    def line(self) -> str:
        text = f"  {self.kind} {self.name}{self.sig}"
        return f"{text} - {self.doc}" if self.doc else text


def first_doc_line(node: ast.AST) -> str:
    if not isinstance(node, (ast.AsyncFunctionDef, ast.FunctionDef, ast.ClassDef, ast.Module)):
        return ""
    doc = ast.get_docstring(node)
    if not doc:
        return ""
    return doc.strip().splitlines()[0].strip()


def arg_names(args: ast.arguments) -> list[str]:
    names = [a.arg for a in args.posonlyargs + args.args]
    if args.vararg:
        names.append("*" + args.vararg.arg)
    elif args.kwonlyargs:
        names.append("*")
    names += [a.arg for a in args.kwonlyargs]
    if args.kwarg:
        names.append("**" + args.kwarg.arg)
    return names


def make_entry(rel: str, node: ast.AST) -> Entry | None:
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        kind = "async def" if isinstance(node, ast.AsyncFunctionDef) else "def"
        return Entry(rel, kind, node.name, "(" + ", ".join(arg_names(node.args)) + ")", first_doc_line(node))
    if isinstance(node, ast.ClassDef):
        return Entry(rel, "class", node.name, "", first_doc_line(node))
    return None


def parse_file(path: Path, rel: str, private: bool) -> list[Entry]:
    """Return the module entry and public top-level entries; raises SyntaxError/ValueError on bad files."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    entries = [Entry(rel, "module", rel, "", first_doc_line(tree))]
    for node in tree.body:
        entry = make_entry(rel, node)
        if entry and (private or not entry.name.startswith("_")):
            entries.append(entry)
    return entries


def is_skipped(rel_parts: tuple[str, ...], excludes: set[str]) -> bool:
    for part in rel_parts[:-1]:
        if part.startswith(".") or part in SKIP_DIRS or part in excludes:
            return True
    name = rel_parts[-1]
    return name in excludes or name.startswith("test_") or name.endswith("_test.py") or name == "conftest.py"


def load_config_excludes(root: Path) -> list[str]:
    cfg = root / CONFIG_NAME
    if not cfg.is_file():
        return []
    try:
        data = tomllib.loads(cfg.read_text(encoding="utf-8"))
    except (tomllib.TOMLDecodeError, OSError, UnicodeDecodeError):
        return []
    value = data.get("exclude", [])
    return [str(v) for v in value] if isinstance(value, list) else []


def collect(root: Path, excludes: set[str], private: bool) -> tuple[list[Entry], list[str]]:
    entries: list[Entry] = []
    bad: list[str] = []
    for dirpath, dirnames, filenames in os.walk(root):
        rel_dir = Path(dirpath).relative_to(root)
        dirnames[:] = sorted(
            d for d in dirnames if not is_skipped((rel_dir / d).parts, excludes)
        )
        for fname in sorted(filenames):
            if not fname.endswith(".py"):
                continue
            rel_path = rel_dir / fname
            if is_skipped(rel_path.parts, excludes):
                continue
            rel = rel_path.as_posix()
            try:
                entries.extend(parse_file(Path(dirpath) / fname, rel, private))
            except (SyntaxError, ValueError, UnicodeDecodeError, OSError):
                bad.append(rel)
    return entries, bad


def score(entry: Entry, words: list[str]) -> int:
    name = entry.name.lower()
    doc = entry.doc.lower()
    total = 0
    for word in words:
        if name == word:
            total += 5
        elif word in name:
            total += 3
        if word in doc:
            total += 1
    return total


def rank(entries: list[Entry], words: list[str]) -> list[Entry]:
    words = [w.lower() for w in words]
    scored = [(score(e, words), e) for e in entries]
    hits = [(s, e) for s, e in scored if s > 0]
    hits.sort(key=lambda pair: (-pair[0], pair[1].path, pair[1].name))
    return [e for _, e in hits[:FIND_LIMIT]]


def render_find(entries: list[Entry], words: list[str]) -> str:
    hits = rank(entries, words)
    if not hits:
        return f"No entries match: {' '.join(words)}"
    lines = [f"Top {len(hits)} matches for: {' '.join(words)}"]
    for e in hits:
        lines.append(f"{e.path}: {e.kind} {e.name}{e.sig}" + (f" - {e.doc}" if e.doc else ""))
    return "\n".join(lines)


def group_blocks(entries: list[Entry]) -> list[list[str]]:
    """One block of lines per file, files sorted, entries within a file sorted by name."""
    by_file: dict[str, list[Entry]] = {}
    for e in entries:
        by_file.setdefault(e.path, []).append(e)
    blocks = []
    for path in sorted(by_file):
        items = by_file[path]
        module = next(e for e in items if e.kind == "module")
        head = f"{path}" + (f" - {module.doc}" if module.doc else "")
        rest = sorted((e for e in items if e.kind != "module"), key=lambda e: e.name)
        blocks.append([head] + [e.line() for e in rest])
    return blocks


def render_map(entries: list[Entry], bad: list[str], max_chars: int) -> str:
    blocks = group_blocks(entries)
    total = sum(len(b) - 1 for b in blocks) or 0
    lines: list[str] = []
    used = 0
    shown = 0
    full = True
    for block in blocks:
        for idx, text in enumerate(block):
            if used + len(text) + 1 > max_chars:
                full = False
                break
            lines.append(text)
            used += len(text) + 1
            shown += 1 if idx else 0
        if not full:
            break
    if not full:
        lines.append(f"... truncated: {total - shown} entries omitted (limit {max_chars} chars). "
                     "Use --find WORDS to search, or raise --max-chars.")
    if bad:
        lines.append("Unparsable files: " + ", ".join(bad))
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Compact index of reusable Python code in a folder.")
    p.add_argument("folder")
    p.add_argument("--out", help="write the output to this file instead of printing")
    p.add_argument("--max-chars", type=int, default=6000)
    p.add_argument("--exclude", nargs="*", default=[], metavar="NAME", help="folder or file names to skip")
    p.add_argument("--find", nargs="+", metavar="WORD", help="rank entries matching these words")
    p.add_argument("--private", action="store_true", help="include names starting with underscore")
    return p


def run(args: argparse.Namespace) -> str:
    root = Path(args.folder)
    excludes = set(args.exclude) | set(load_config_excludes(root))
    entries, bad = collect(root, excludes, args.private)
    if args.find:
        text = render_find(entries, args.find)
        if bad:
            text += "\nUnparsable files: " + ", ".join(bad)
        return text
    return render_map(entries, bad, args.max_chars)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not Path(args.folder).is_dir():
        print(f"Not a folder: {args.folder}", file=sys.stderr)
        return 2
    text = run(args)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    else:
        reconfigure = getattr(sys.stdout, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8")
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
