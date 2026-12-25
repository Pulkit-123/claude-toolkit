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


__all__ = ["WORDS", "esc", "friendly_time", "time_tag"]
