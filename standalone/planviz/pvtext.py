"""Small shared text helpers for the page: escaping, friendly times, status words."""

from __future__ import annotations

from datetime import datetime
from html import escape as esc

WORDS = {"done": "Done", "doing": "In progress", "todo": "Waiting", "blocked": "Blocked", "skipped": "Skipped", "superseded": "Replaced"}


def friendly_time(iso: str) -> str:
    """'14 Dec, 6 pm' from an ISO time, in the plan's own clock (no zone shift)."""
    try:
        moment = datetime.fromisoformat(iso)
    except (ValueError, TypeError):
        return str(iso)
    hour = moment.hour % 12 or 12
    clock = f"{hour}:{moment.minute:02d}" if moment.minute else str(hour)
    return f"{moment.day} {moment:%b}, {clock} {'am' if moment.hour < 12 else 'pm'}"


def time_tag(iso: str) -> str:
    """<time> element showing friendly text with the ISO time as tooltip."""
    return f"<time title='{esc(iso)}'>{esc(friendly_time(iso))}</time>"


def clipped(text: str, cap: int) -> str:
    """Escaped preview: the text itself if it fits, else cut to cap chars ending in an ellipsis."""
    full = str(text)
    if len(full) <= cap:
        return esc(full)
    return esc(full[: cap - 1] + "\u2026")


def full_details(text: str, cap: int, label: str = "Full text") -> str:
    """Keyboard-accessible <details> with the full text; empty when the text is not clipped."""
    full = str(text)
    if len(full) <= cap:
        return ""
    return f"<details class='full'><summary>{esc(label)}</summary>{esc(full)}</details>"


def shown(text: str, cap: int) -> str:
    """Preview of long text plus the full text behind a <details>; short text is plain."""
    details = full_details(text, cap)
    return f"{clipped(text, cap)} {details}" if details else clipped(text, cap)


__all__ = ["WORDS", "clipped", "esc", "friendly_time", "full_details", "shown", "time_tag"]
