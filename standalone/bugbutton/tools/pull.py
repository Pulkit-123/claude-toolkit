"""Import bug report folders or zips into ~/.bugreports/<app>/ and update index.json."""

from __future__ import annotations

import base64
import json
import re
import shutil
import stat
import sys
import zipfile
from collections.abc import Sequence
from pathlib import Path, PurePosixPath
from typing import Any

ID_RE = re.compile(r"^\d{8}-\d{6}-[a-z0-9]{4}$")
APP_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$")
ALLOWED_FILES = {"report.json", "screenshot.png", "page.html"}
MAX_ZIP_BYTES = 50 * 1024 * 1024
MAX_ZIP_MEMBERS = 1000
_READ_CHUNK = 65536
INDEX_LIMIT = 50
PAGE_POLICY = (
    '<!doctype html>\n<meta http-equiv="Content-Security-Policy" '
    'content="default-src \'none\'; style-src \'unsafe-inline\'; img-src data:">\n'
)


def is_safe_member_path(name: str) -> bool:
    """Return True only for clean relative zip paths with no traversal."""
    if not isinstance(name, str) or not name or "\x00" in name or "\\" in name:
        return False
    if name.startswith("/") or re.match(r"^[A-Za-z]:", name):
        return False
    trimmed = name.removesuffix("/")
    parts = trimmed.split("/")
    return bool(parts) and all(p not in ("", ".", "..") for p in parts)


def _is_symlink_info(info: zipfile.ZipInfo) -> bool:
    mode = info.external_attr >> 16
    return stat.S_ISLNK(mode)


def _validate_metadata(report_bytes: bytes) -> dict[str, Any]:
    data = json.loads(report_bytes.decode("utf-8"))
    if not isinstance(data, dict):
        raise TypeError("report.json must be a JSON object")
    if data.get("schema") != 1:
        raise ValueError("Unsupported schema")
    app = data.get("app")
    report_id = data.get("id")
    if not isinstance(app, str) or not APP_RE.fullmatch(app):
        raise ValueError(f"Invalid app name: {app!r}")
    if not isinstance(report_id, str) or not ID_RE.fullmatch(report_id):
        raise ValueError(f"Invalid report id: {report_id!r}")
    return data


def _validate_zip_members(infos: list[zipfile.ZipInfo]) -> None:
    if len(infos) > MAX_ZIP_MEMBERS:
        raise ValueError("Zip contains too many entries")
    total_size = 0
    for info in infos:
        if _is_symlink_info(info):
            raise ValueError(f"Refusing symlink in zip: {info.filename!r}")
        if not is_safe_member_path(info.filename):
            raise ValueError(f"Unsafe path in zip: {info.filename!r}")
        total_size += max(0, info.file_size)
        if total_size > MAX_ZIP_BYTES:
            raise ValueError("Zip exceeds maximum allowed uncompressed size")


def _read_zip_bounded(zf: zipfile.ZipFile, info: zipfile.ZipInfo, budget: list[int]) -> bytes:
    chunks: list[bytes] = []
    with zf.open(info, "r") as stream:
        while True:
            chunk = stream.read(_READ_CHUNK)
            if not chunk:
                break
            budget[0] -= len(chunk)
            if budget[0] < 0:
                raise ValueError("Zip exceeds maximum allowed uncompressed size")
            chunks.append(chunk)
    return b"".join(chunks)


def _extract_group(
    zf: zipfile.ZipFile,
    infos: list[zipfile.ZipInfo],
    parent: PurePosixPath,
    target_dir: Path,
    budget: list[int],
) -> None:
    target_dir.mkdir(parents=True, exist_ok=True)
    for info in infos:
        if info.is_dir():
            continue
        member_path = PurePosixPath(info.filename)
        if member_path.parent != parent or member_path.name not in ALLOWED_FILES:
            continue
        dest_file = target_dir / member_path.name
        if dest_file.is_symlink():
            raise ValueError(f"Refusing to overwrite symlink: {dest_file}")
        out_path = dest_file.resolve()
        if not out_path.is_relative_to(target_dir):
            raise ValueError(f"Output path escapes report folder: {info.filename!r}")
        out_path.write_bytes(_read_zip_bounded(zf, info, budget))


def _resolve_target_dir(dest_root: Path, dest_resolved: Path, app: str, report_id: str) -> Path:
    raw_target = dest_root / app / report_id
    if raw_target.is_symlink() or raw_target.parent.is_symlink():
        raise ValueError(f"Refusing symlink target directory: {raw_target}")
    target_dir = raw_target.resolve()
    if not target_dir.is_relative_to(dest_resolved):
        raise ValueError(f"Target escapes destination: {target_dir}")
    return target_dir


def _make_page_inert(target_dir: Path) -> None:
    """A report may come from anyone: its saved page must not run or load anything when opened."""
    page = target_dir / "page.html"
    if page.is_file() and not page.is_symlink():
        text = page.read_text(encoding="utf-8", errors="replace")
        if not text.startswith(PAGE_POLICY):
            page.write_text(PAGE_POLICY + text, encoding="utf-8")


def _copy_report_files(src_dir: Path, target_dir: Path) -> None:
    target_dir.mkdir(parents=True, exist_ok=True)
    src_resolved = src_dir.resolve()
    for fname in ALLOWED_FILES:
        src_file = src_dir / fname
        if not src_file.is_file() or src_file.is_symlink():
            continue
        if not src_file.resolve().is_relative_to(src_resolved):
            raise ValueError(f"Source escapes report folder: {src_file}")
        dest_file = target_dir / fname
        if dest_file.is_symlink():
            raise ValueError(f"Refusing to overwrite symlink: {dest_file}")
        shutil.copy2(src_file, dest_file)
    _make_page_inert(target_dir)


def _extract_safe_zip_members(zf: zipfile.ZipFile, dest_root: Path) -> set[str]:
    infos = zf.infolist()
    _validate_zip_members(infos)
    report_infos = [
        info for info in infos
        if not info.is_dir() and PurePosixPath(info.filename).name == "report.json"
    ]
    if not report_infos:
        raise ValueError("No report.json found in zip")

    dest_resolved = dest_root.resolve()
    budget = [MAX_ZIP_BYTES]
    validated: list[tuple[zipfile.ZipInfo, dict[str, Any], Path]] = []
    for rinfo in report_infos:
        meta = _validate_metadata(_read_zip_bounded(zf, rinfo, budget))
        target_dir = _resolve_target_dir(dest_root, dest_resolved, meta["app"], meta["id"])
        validated.append((rinfo, meta, target_dir))

    touched_apps: set[str] = set()
    for rinfo, meta, target_dir in validated:
        _extract_group(zf, infos, PurePosixPath(rinfo.filename).parent, target_dir, budget)
        _make_page_inert(target_dir)
        touched_apps.add(meta["app"])
    return touched_apps


def _import_folder(folder: Path, dest_root: Path) -> set[str]:
    direct = folder / "report.json"
    candidates = [direct] if direct.is_file() else sorted(
        child / "report.json"
        for child in folder.iterdir()
        if child.is_dir() and not child.is_symlink() and (child / "report.json").is_file()
    )
    if not candidates:
        raise ValueError(f"No report.json found in folder: {folder}")

    dest_resolved = dest_root.resolve()
    touched_apps: set[str] = set()
    for report_file in candidates:
        if report_file.is_symlink():
            raise ValueError(f"Refusing symlink report file: {report_file}")
        meta = _validate_metadata(report_file.read_bytes())
        target_dir = _resolve_target_dir(dest_root, dest_resolved, meta["app"], meta["id"])
        _copy_report_files(report_file.parent, target_dir)
        touched_apps.add(meta["app"])
    return touched_apps


def _download_files(entry: dict[str, Any], raw: bytes) -> dict[str, bytes]:
    files = {"report.json": raw}
    if isinstance(entry.get("screenshot"), str):
        png = base64.b64decode(entry["screenshot"], validate=True)
        if png.startswith(b"\x89PNG"):
            files["screenshot.png"] = png
    if isinstance(entry.get("page"), str):
        files["page.html"] = entry["page"].encode("utf-8")
    return files


def _import_download(source: Path, dest_root: Path) -> set[str]:
    """Import the .json file saved by the web button's "Download reports"."""
    if source.stat().st_size > MAX_ZIP_BYTES:
        raise ValueError("Download file is too large")
    entries = json.loads(source.read_text(encoding="utf-8"))
    if not isinstance(entries, list) or not entries:
        raise ValueError("Not a downloaded reports file")
    dest_resolved = dest_root.resolve()
    touched: set[str] = set()
    for entry in entries:
        report = entry.get("report") if isinstance(entry, dict) else None
        raw = json.dumps(report, ensure_ascii=False).encode("utf-8")
        meta = _validate_metadata(raw)
        target = _resolve_target_dir(dest_root, dest_resolved, meta["app"], meta["id"])
        target.mkdir(parents=True, exist_ok=True)
        for name, content in _download_files(entry, raw).items():
            if (target / name).is_symlink():
                raise ValueError(f"Refusing to overwrite symlink: {target / name}")
            (target / name).write_bytes(content)
        _make_page_inert(target)
        touched.add(meta["app"])
    return touched


def _summarize_folder(folder: Path) -> dict[str, Any] | None:
    report_file = folder / "report.json"
    if not report_file.is_file() or report_file.is_symlink():
        return None
    try:
        data = json.loads(report_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict):
        return None
    raw_id = data.get("id")
    safe_id = raw_id if isinstance(raw_id, str) and ID_RE.fullmatch(raw_id) else folder.name
    return {
        "id": safe_id,
        "time": data.get("time", ""),
        "app": data.get("app", ""),
        "version": data.get("version", ""),
        "platform": data.get("platform", ""),
        "note": data.get("note", ""),
        "has_screenshot": (folder / "screenshot.png").is_file(),
        "has_page": (folder / "page.html").is_file(),
        "capture_errors": data.get("capture_errors", []),
        "truncated": data.get("truncated", []),
    }


def write_index(app_dir: Path, limit: int = INDEX_LIMIT) -> Path:
    """Write index.json containing the newest reports in app_dir."""
    entries: list[dict[str, Any]] = []
    if app_dir.is_dir():
        for child in app_dir.iterdir():
            if not child.is_dir() or child.is_symlink() or not ID_RE.fullmatch(child.name):
                continue
            summary = _summarize_folder(child)
            if summary is not None:
                entries.append(summary)
    entries.sort(key=lambda e: (str(e.get("time", "")), str(e.get("id", ""))), reverse=True)
    entries = entries[:limit]
    index_path = app_dir / "index.json"
    index_path.write_text(json.dumps(entries, indent=2, ensure_ascii=False), encoding="utf-8")
    return index_path


def pull(sources: Sequence[str | Path], dest: str | Path | None = None) -> dict[str, Path]:
    """Import folders or zip files into dest/<app>/ and return updated index paths."""
    dest_root = Path(dest) if dest is not None else Path.home() / ".bugreports"
    dest_root.mkdir(parents=True, exist_ok=True)
    touched: set[str] = set()
    for source in sources:
        src_path = Path(source)
        if not src_path.exists():
            raise FileNotFoundError(f"Source not found: {src_path}")
        if src_path.is_dir():
            touched.update(_import_folder(src_path, dest_root))
        elif zipfile.is_zipfile(src_path):
            with zipfile.ZipFile(src_path, "r") as zf:
                touched.update(_extract_safe_zip_members(zf, dest_root))
        elif src_path.suffix == ".json":
            touched.update(_import_download(src_path, dest_root))
        else:
            raise ValueError(f"Unsupported source (expected folder, zip or downloaded .json): {src_path}")
    return {app: write_index(dest_root / app) for app in sorted(touched)}


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if not args:
        print("Usage: python3 pull.py <folder-or-zip>...", file=sys.stderr)
        return 2
    try:
        indexes = pull(args)
    except (OSError, ValueError, TypeError, zipfile.BadZipFile) as exc:
        print(f"pull failed: {exc}", file=sys.stderr)
        return 1
    for app, path in indexes.items():
        print(f"{app}: updated {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
