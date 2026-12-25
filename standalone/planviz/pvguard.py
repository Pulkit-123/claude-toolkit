"""Pure secret/private-data guard: finds key-like strings, emails and phone numbers."""

from __future__ import annotations

import re

SKIP_KEYS = {"stamp", "t", "updated", "created", "answered_at", "default_at", "added_at", "started_at", "overrides"}
PATTERNS = {
    "a secret key": re.compile(r"\bsk-[A-Za-z0-9_-]{16,}|\bgh[pousr]_[A-Za-z0-9]{20,}|\bAKIA[0-9A-Z]{16}\b|\bxox[abprs]-[A-Za-z0-9-]{10,}"),
    "a password": re.compile(r"password\s*[=:]\s*\S", re.IGNORECASE),
    "a private key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "an email address": re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"),
}
LONG_TOKEN = re.compile(r"[A-Za-z0-9_-]{28,}")
PHONE = re.compile(r"(?<![\d-])\+?\d[\d ()-]{8,}\d(?![\d-])")


def _is_random_token(word: str) -> bool:
    if re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", word):
        return False
    return any(c.isdigit() for c in word) and any(c.isalpha() for c in word)


def _is_phone(match: str) -> bool:
    digits = sum(c.isdigit() for c in match)
    return digits >= 10 and not re.fullmatch(r"\d{4}-\d\d-\d\d", match)


def scan_text(text: str) -> list[str]:
    """Names of the kinds of sensitive data found in text (never the data itself)."""
    kinds = [kind for kind, rx in PATTERNS.items() if rx.search(text)]
    if any(_is_random_token(w) for w in LONG_TOKEN.findall(text)):
        kinds.append("a long random token")
    if any(_is_phone(m) for m in PHONE.findall(text)):
        kinds.append("a phone number")
    return kinds


def _walk(node: object, path: str):
    if isinstance(node, str):
        yield path, node
    elif isinstance(node, dict):
        for key, value in node.items():
            if key not in SKIP_KEYS:
                yield from _walk(value, f"{path}.{key}" if path else key)
    elif isinstance(node, list):
        for index, item in enumerate(node):
            yield from _walk(item, _item_path(item, path, index))


def _item_path(item: object, path: str, index: int) -> str:
    """Items with an id (P1, S3, D2) are named by it; others by position."""
    if isinstance(item, dict) and "id" in item:
        return item["id"]
    return f"{path}[{index}]"


def scan(plan: dict) -> set[str]:
    """Findings as 'field: kind' strings; fields are named like S3.did or D2.why."""
    found = set()
    for path, text in _walk(plan, ""):
        for kind in scan_text(text):
            found.add(f"{path}: {kind}")
    return found


def refusal(findings: set[str]) -> str:
    """One-line message for newly found sensitive text."""
    first = min(findings)
    field, kind = first.split(": ", 1)
    more = f" (+{len(findings) - 1} more)" if len(findings) > 1 else ""
    return f"refused: field {field} looks like {kind}{more}; remove it, or rerun with --allow-sensitive \"reason\""
