"""Bug button for Python apps. Standard library only."""

from __future__ import annotations

import datetime as _dt
import json
import platform as _platform
import re
import secrets
import shutil
import sys
import threading
import traceback
from collections.abc import Callable
from pathlib import Path
from typing import Any

SECRET_KEY_RE = re.compile(r"key|token|secret|password|cookie|authorization", re.IGNORECASE)
_URL_LOGIN_RE = re.compile(r"(\b[a-z][a-z0-9+.-]{0,30}://)[^\s/@\"']{1,200}:[^\s/@\"']{1,200}@", re.IGNORECASE)
_SECRET_STRING_RULES: tuple[tuple[re.Pattern[str], Any], ...] = (
    (re.compile(r"\b(bearer)\s+[A-Za-z0-9._~+/=-]+", re.IGNORECASE), lambda m: f"{m.group(1)} [removed]"),
    (re.compile(r"\b(basic)\s+[A-Za-z0-9+/=]{8,}", re.IGNORECASE), lambda m: f"{m.group(1)} [removed]"),
    (
        re.compile(
            r'("(?:[^"]*(?:key|token|secret|password|cookie|authorization)[^"]*)"\s*:\s*)'
            r'(?:"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\')',
            re.IGNORECASE,
        ),
        lambda m: f'{m.group(1)}"[removed]"',
    ),
    (
        re.compile(r"\b(authorization|set-cookie|cookie)(\s*[:=]\s*)[^\r\n]+", re.IGNORECASE),
        lambda m: f"{m.group(1)}{m.group(2)}[removed]",
    ),
    (
        re.compile(
            r"(\b[A-Za-z0-9_.-]*(?:key|token|secret|password|cookie|authorization)"
            r"[A-Za-z0-9_.-]*\s*[:=]\s*)(?!\[removed\](?:$|[\s&,;\"'\]}]))"
            r"(?:\"[^\"]*\"|'[^']*'|[^\s&,;\"'\]}]+)",
            re.IGNORECASE,
        ),
        lambda m: f"{m.group(1)}[removed]",
    ),
    (
        re.compile(
            r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}"
            r"|sk-(?:proj-|ant-|live-|test-)?[A-Za-z0-9_-]{16,}|AKIA[0-9A-Z]{16}"
            r"|xox[baprs]-[A-Za-z0-9-]{10,}|AIza[0-9A-Za-z_-]{20,}"
            r"|eyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,})\b"
        ),
        lambda _m: "[removed]",
    ),
)
MAX_REDACT_CHARS = 4096
_FRAME_PATH_RE = re.compile(r'File "(?:[^"\n]*[/\\])?([^"\n/\\]+)"')
_PERSONAL_RULES: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9-]{1,63}(?:\.[A-Za-z0-9-]{1,63}){1,4}"), "[removed]"),
    (re.compile(r"(^|[^\w.:-])\+?\d(?:[ -]?\d){9,14}(?![\w.:-])"), r"\1[removed]"),
    (re.compile(r"/(?:Users|home)/[^/\s\"']{1,100}"), "~"),
)
_NAMED_RULES = range(2, 5)  # the rules that can only match beside a secret's name
_BACKTRACKS_RE = re.compile(r"key|token|secret|password|cookie|authorization|eyJ", re.IGNORECASE)
ID_RE = re.compile(r"^\d{8}-\d{6}-[a-z0-9]{4}$")
SUFFIX_RE = re.compile(r"^[a-z0-9]{4}$")
APP_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$")

MAX_ACTIONS = 20
MAX_LOGS = 30
MAX_LOG_LINE_BYTES = 2048
MAX_STATE_BYTES = 204800
MAX_REPORT_BYTES = 1048576
MAX_REPORTS = 50

_lock = threading.Lock()
_config: dict[str, Any] = {
    "app": "app",
    "version": "0.0.0",
    "get_state": None,
    "base_dir": Path.home() / ".bugreports",
    "prev_excepthook": None,
    "installed": False,
}
_actions: list[dict[str, Any]] = []
_logs: list[str] = []


def is_secret_key(key: Any) -> bool:
    return bool(SECRET_KEY_RE.search(str(key)))


def is_valid_id(report_id: Any) -> bool:
    return isinstance(report_id, str) and bool(ID_RE.fullmatch(report_id))


def is_safe_app(app: Any) -> bool:
    return isinstance(app, str) and bool(APP_RE.fullmatch(app))


def make_id(now: _dt.datetime | None = None, suffix: str | None = None) -> str:
    ts = now or _dt.datetime.now(_dt.timezone.utc)
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=_dt.timezone.utc)
    ts = ts.astimezone(_dt.timezone.utc)
    if suffix is None:
        hex4 = secrets.token_hex(2)
    else:
        if not isinstance(suffix, str) or not SUFFIX_RE.fullmatch(suffix.lower()):
            raise ValueError(f"Invalid id suffix (expected 4 alphanumeric chars): {suffix!r}")
        hex4 = suffix.lower()
    return f"{ts.strftime('%Y%m%d-%H%M%S')}-{hex4}"


def _json_bytes(value: Any) -> int:
    return len(json.dumps(value, ensure_ascii=False, default=str).encode("utf-8"))


def _truncate_utf8(text: str, max_bytes: int) -> str:
    raw = text.encode("utf-8")
    if len(raw) <= max_bytes:
        return text
    return raw[:max_bytes].decode("utf-8", errors="ignore")


def _mark_truncated(truncated: list[str], name: str) -> None:
    if name not in truncated:
        truncated.append(name)


def redact_string(text: str) -> str:
    """Redact headers, key=value secrets, and known token formats inside free text."""
    # Some rules backtrack badly on long hostile text: run those only on lines that name a secret, bounded.
    return "\n".join(_redact_line(line) for line in text.split("\n"))


def _redact_line(line: str) -> str:
    named = _BACKTRACKS_RE.search(line) is not None
    out = _URL_LOGIN_RE.sub(r"\1[removed]@", line[:MAX_REDACT_CHARS] if named else line)
    for index, (pattern, replacer) in enumerate(_SECRET_STRING_RULES):
        if named or index not in _NAMED_RULES:
            out = pattern.sub(replacer, out)
    for personal, replacement in _PERSONAL_RULES:
        out = personal.sub(replacement, out)
    return out


def redact(value: Any, _seen: set[int] | None = None) -> Any:
    """Recursively replace values under secret-like keys and secret strings with '[removed]'."""
    if isinstance(value, str):
        return redact_string(value)
    if value is None or isinstance(value, (int, float, bool)):
        return value
    seen = _seen if _seen is not None else set()
    obj_id = id(value)
    if obj_id in seen:
        return "[circular]"
    seen.add(obj_id)
    try:
        if isinstance(value, dict):
            return {
                str(k): "[removed]" if is_secret_key(k) else redact(v, seen)
                for k, v in value.items()
            }
        if isinstance(value, (list, tuple)):
            return [redact(item, seen) for item in value]
        return redact_string(str(value))
    finally:
        seen.discard(obj_id)


def _cap_logs(logs: list[Any], truncated: list[str]) -> list[str]:
    items = list(logs)
    if len(items) > MAX_LOGS:
        items = items[-MAX_LOGS:]
        _mark_truncated(truncated, "logs")
    capped: list[str] = []
    for item in items:
        line = item if isinstance(item, str) else json.dumps(item, ensure_ascii=False, default=str)
        if len(line.encode("utf-8")) > MAX_LOG_LINE_BYTES:
            line = _truncate_utf8(line, MAX_LOG_LINE_BYTES)
            _mark_truncated(truncated, "logs")
        capped.append(line)
    return capped


def _cap_state(state: Any, truncated: list[str]) -> Any:
    redacted = redact(state)
    serialized = json.dumps(redacted, ensure_ascii=False, default=str)
    if len(serialized.encode("utf-8")) <= MAX_STATE_BYTES:
        return redacted
    _mark_truncated(truncated, "state")
    return {"_truncated": True, "preview": _truncate_utf8(serialized, MAX_STATE_BYTES - 64)}


def _shrink_to_report_limit(report: dict[str, Any], truncated: list[str]) -> dict[str, Any]:
    while _json_bytes(report) > MAX_REPORT_BYTES and report["logs"]:
        report["logs"].pop(0)
        _mark_truncated(truncated, "logs")
        _mark_truncated(truncated, "report")
    while _json_bytes(report) > MAX_REPORT_BYTES and report["actions"]:
        report["actions"].pop(0)
        _mark_truncated(truncated, "actions")
        _mark_truncated(truncated, "report")
    if _json_bytes(report) > MAX_REPORT_BYTES and report["state"] is not None:
        report["state"] = {"_truncated": True}
        _mark_truncated(truncated, "state")
        _mark_truncated(truncated, "report")
    if _json_bytes(report) > MAX_REPORT_BYTES and report["note"]:
        report["note"] = _truncate_utf8(report["note"], 2048)
        _mark_truncated(truncated, "note")
        _mark_truncated(truncated, "report")
    return report


def cap_report(raw: dict[str, Any]) -> dict[str, Any]:
    """Redact and cap a report dictionary to the spec limits."""
    truncated = list(raw.get("truncated") or [])
    actions = list(raw.get("actions") or [])
    if len(actions) > MAX_ACTIONS:
        actions = actions[-MAX_ACTIONS:]
        _mark_truncated(truncated, "actions")
    raw_logs = raw.get("logs")
    safe_logs = redact(raw_logs) if isinstance(raw_logs, (list, tuple)) else []
    out: dict[str, Any] = {
        "schema": 1,
        "id": raw["id"],
        "time": raw["time"],
        "app": str(raw.get("app", "")),
        "version": str(raw.get("version", "")),
        "platform": raw.get("platform", "python"),
        "note": redact_string(str(raw.get("note", ""))),
        "state": _cap_state(raw.get("state"), truncated),
        "actions": redact(actions),
        "logs": _cap_logs(safe_logs, truncated),
        "device": redact(raw.get("device") or {}),
        "seed": redact(raw.get("seed")),
        "capture_errors": [redact_string(str(e)) for e in (raw.get("capture_errors") or [])],
        "truncated": truncated,
    }
    return _shrink_to_report_limit(out, truncated)


def _is_sent(folder: Path) -> bool:
    return (folder / ".sent").is_file() and not (folder / ".queued").is_file()


def _remove_old_sent(app_dir: Path, sent: list[Path], excess: int) -> int:
    removed = 0
    for oldest in sent:
        if removed >= excess:
            break
        shutil.rmtree(oldest, ignore_errors=False)
        (app_dir / f"{oldest.name}.zip").unlink(missing_ok=True)
        removed += 1
    return removed


def _drop_old_screenshots(app_dir: Path, unsent: list[Path], max_reports: int) -> int:
    with_shots = [p for p in unsent if (p / "screenshot.png").is_file()]
    dropped = 0
    while len(with_shots) > max_reports:
        oldest = with_shots.pop(0)
        (oldest / "screenshot.png").unlink()
        (app_dir / f"{oldest.name}.zip").unlink(missing_ok=True)
        dropped += 1
    return dropped


def _prune_reports(app_dir: Path, max_reports: int = MAX_REPORTS) -> dict[str, Any]:
    if not app_dir.exists():
        return {"removed": 0, "dropped_screenshots": 0, "unsent_over_cap": False}
    folders = sorted(
        p for p in app_dir.iterdir()
        if p.is_dir() and not p.is_symlink() and is_valid_id(p.name)
    )
    if len(folders) <= max_reports:
        return {"removed": 0, "dropped_screenshots": 0, "unsent_over_cap": False}
    sent = [p for p in folders if _is_sent(p)]
    unsent = [p for p in folders if not _is_sent(p)]
    removed = _remove_old_sent(app_dir, sent, len(folders) - max_reports)
    unsent_over_cap = len(unsent) > max_reports
    dropped_screenshots = (
        _drop_old_screenshots(app_dir, unsent, max_reports) if unsent_over_cap else 0
    )
    return {
        "removed": removed,
        "dropped_screenshots": dropped_screenshots,
        "unsent_over_cap": unsent_over_cap,
    }


def _capture_state(get_state: Callable[[], Any] | None, errors: list[str]) -> Any:
    if get_state is None:
        return None
    try:
        return get_state()
    except Exception as exc:  # noqa: BLE001 - user callback must not crash reporting
        errors.append(f"state: {exc}")
        return None


def _format_traceback(exc_info: Any) -> str:
    if exc_info is not None:
        return "".join(traceback.format_exception(*exc_info))
    active = sys.exc_info()
    if active[0] is not None:
        return "".join(traceback.format_exception(*active))
    return ""


def _build_device_info(tb_text: str) -> dict[str, Any]:
    """Only what reproducing needs: no environment, arguments or folders."""
    return {
        "python": f"{sys.version_info.major}.{sys.version_info.minor}",
        "os": _platform.system(),
        "script": Path(sys.argv[0]).name if sys.argv else "",
        "traceback": redact_string(_FRAME_PATH_RE.sub(r'File "\1"', tb_text)),
    }


def log(name: str, detail: Any = None) -> None:
    """Record a recent action and log line."""
    now = _dt.datetime.now(_dt.timezone.utc).isoformat()
    safe_name = redact_string(str(name))
    safe_detail = redact(detail)
    line = f"{now} {safe_name}: {json.dumps(safe_detail, ensure_ascii=False, default=str)}"
    line = _truncate_utf8(line, MAX_LOG_LINE_BYTES)
    with _lock:
        _actions.append({"t": now, "name": safe_name, "detail": safe_detail})
        if len(_actions) > MAX_ACTIONS:
            del _actions[: len(_actions) - MAX_ACTIONS]
        _logs.append(line)
        if len(_logs) > MAX_LOGS:
            del _logs[: len(_logs) - MAX_LOGS]


def report(
    note: str = "",
    *,
    exc_info: tuple[Any, Any, Any] | None = None,
    base_dir: Path | str | None = None,
) -> Path:
    """Capture and write a bug report folder under ~/.bugreports/<app>/<id>/."""
    with _lock:
        app = _config["app"]
        version = _config["version"]
        get_state = _config["get_state"]
        root = Path(base_dir) if base_dir is not None else Path(_config["base_dir"])
        actions = list(_actions)
        logs = list(_logs)

    if not is_safe_app(app):
        raise ValueError(f"Invalid app name: {app!r}")
    errors: list[str] = []
    state = _capture_state(get_state, errors)
    tb_text = _format_traceback(exc_info)
    if tb_text:
        logs.append(_FRAME_PATH_RE.sub(r'File "\1"', tb_text))

    report_id = make_id()
    payload = cap_report(
        {
            "id": report_id,
            "time": _dt.datetime.now(_dt.timezone.utc).isoformat(),
            "app": app,
            "version": version,
            "platform": "python",
            "note": note,
            "state": state,
            "actions": actions,
            "logs": logs,
            "device": _build_device_info(tb_text),
            "seed": None,
            "capture_errors": errors,
        }
    )

    app_dir = root / app
    folder = app_dir / report_id
    folder.mkdir(parents=True, exist_ok=True)
    report_path = folder / "report.json"
    report_path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8",
    )
    pruned = _prune_reports(app_dir, MAX_REPORTS)
    if pruned["dropped_screenshots"] or pruned["unsent_over_cap"]:
        log(
            "prune",
            {
                "dropped_screenshots": pruned["dropped_screenshots"],
                "unsent_over_cap": pruned["unsent_over_cap"],
            },
        )
    return folder


def _excepthook(exc_type: Any, exc_value: Any, exc_tb: Any) -> None:
    try:
        report(f"Uncaught {exc_type.__name__}: {exc_value}", exc_info=(exc_type, exc_value, exc_tb))
    except Exception:
        pass
    prev = _config.get("prev_excepthook")
    if prev is not None:
        prev(exc_type, exc_value, exc_tb)


def _thread_excepthook(args: Any) -> None:
    if args.exc_type is not SystemExit:
        exc_info = (args.exc_type, args.exc_value, args.exc_traceback)
        try:
            report(f"Uncaught in thread {args.exc_type.__name__}: {args.exc_value}", exc_info=exc_info)
        except Exception:
            pass
    prev = _config.get("prev_thread_hook")
    if prev is not None:
        prev(args)


def install(
    app: str,
    version: str,
    get_state: Callable[[], Any] | None = None,
    base_dir: Path | str | None = None,
) -> None:
    """Install the uncaught-exception hook for this Python process."""
    if not is_safe_app(app):
        raise ValueError(f"Invalid app name: {app!r}")
    with _lock:
        if not _config["installed"]:
            _config["prev_excepthook"] = sys.excepthook
            _config["prev_thread_hook"] = threading.excepthook
        _config["app"] = app
        _config["version"] = version
        _config["get_state"] = get_state
        _config["base_dir"] = Path(base_dir) if base_dir is not None else Path.home() / ".bugreports"
        _config["installed"] = True
        sys.excepthook = _excepthook
        threading.excepthook = _thread_excepthook


def reset() -> None:
    """Restore previous excepthook and clear in-memory buffers (for tests)."""
    with _lock:
        if _config["installed"] and _config["prev_excepthook"] is not None:
            sys.excepthook = _config["prev_excepthook"]
            threading.excepthook = _config["prev_thread_hook"]
        _config["installed"] = False
        _config["prev_excepthook"] = None
        _config["get_state"] = None
        _actions.clear()
        _logs.clear()
