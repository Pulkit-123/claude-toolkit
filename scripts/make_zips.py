#!/usr/bin/env python3
"""Rebuild zips/<tool>.zip from plugins/ and standalone/. Run after changing any tool.

  python3 scripts/make_zips.py          rebuild
  python3 scripts/make_zips.py --check  fail if a zip is missing or out of date
"""
import io
import os
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {"__pycache__", ".pytest_cache", ".ruff_cache", ".complexipy_cache", ".venv", "venv", "node_modules", "out", ".git", "PDFs"}
SKIP_FILES = {".DS_Store", "skills-index.json", "PLUGINS.md"}  # last two list your own plugins


def tool_dirs():
    for parent in ("plugins", "standalone"):
        yield from sorted(p for p in (ROOT / parent).iterdir()
                          if p.is_dir() and [f.name for f in p.iterdir() if f.name != ".DS_Store"] != ["README.md"])


def build(folder: Path) -> bytes:
    """Deterministic zip: same files give the same bytes on any machine."""
    buf = io.BytesIO()
    files = sorted(
        (p for p in folder.rglob("*")
         if p.is_file() and p.name not in SKIP_FILES and p.suffix != ".pyc"
         and not SKIP_DIRS.intersection(p.relative_to(folder).parts[:-1])),
        key=lambda p: p.relative_to(folder).as_posix(),
    )
    entries = [(f"{folder.name}/{p.relative_to(folder).as_posix()}", p) for p in files]
    entries.append((f"{folder.name}/LICENSE-toolkit.txt", ROOT / "LICENSE"))
    with zipfile.ZipFile(buf, "w") as z:
        for name, path in entries:
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3
            data = path.read_bytes()
            runnable = path.suffix in {".sh", ".command"} or (
                os.access(path, os.X_OK) and data.startswith(b"#!")
            )
            info.external_attr = (0o100755 if runnable else 0o100644) << 16
            z.writestr(info, data)
    return buf.getvalue()


def contents(data: bytes):
    """Names and bytes inside a zip: compression differs between machines, contents must not."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        return sorted((i.filename, z.read(i)) for i in z.infolist())


def main() -> int:
    check = "--check" in sys.argv[1:]
    out = ROOT / "zips"
    out.mkdir(exist_ok=True)
    stale, wanted = [], set()
    for folder in tool_dirs():
        target = out / f"{folder.name}.zip"
        wanted.add(target.name)
        data = build(folder)
        if not target.exists() or contents(target.read_bytes()) != contents(data):
            stale.append(target.name)
            if not check:
                target.write_bytes(data)
        print(f"{target.name:32} {len(data) / 1024:8.0f} KB")
    for extra in sorted(p for p in out.glob("*.zip") if p.name not in wanted):
        stale.append(f"{extra.name} (no matching tool)")
        if not check:
            extra.unlink()
    print(("out of date: " if check else "rebuilt: ") + (", ".join(stale) or "nothing"))
    return 1 if check and stale else 0


if __name__ == "__main__":
    sys.exit(main())
