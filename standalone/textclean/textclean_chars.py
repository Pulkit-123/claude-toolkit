"""Hidden-character rules and text helpers shared by textclean modules."""

import unicodedata
from collections import Counter

REMOVE_CPS = {0x200B, 0x2060, 0xFEFF, 0xAD, 0x180E, 0x200E, 0x200F}


SPACE_CPS = {0xA0, 0x202F, 0x205F}


JOINERS = {0x200C, 0x200D}


FLAG_BASE = 0x1F3F4


ACTION_OUT = {"removed": "", "space": " "}


class CleanError(Exception):
    """A problem with one file; reported and the run goes on."""


def _is_tag_char(ch):
    return 0xE0000 <= ord(ch) <= 0xE007F


def _in_flag(text, i):
    """True if the tag run holding text[i] follows an emoji flag base."""
    j = i
    while j > 0 and _is_tag_char(text[j - 1]):
        j -= 1
    return j > 0 and ord(text[j - 1]) == FLAG_BASE


def _joiner_action(text, i, edge_keep):
    prev = text[i - 1] if i > 0 else ""
    nxt = text[i + 1] if i + 1 < len(text) else ""
    if not prev or not nxt:
        return "kept" if edge_keep else "removed"
    return "kept" if ord(prev) > 127 and ord(nxt) > 127 else "removed"


def _classify(text, i, keep_spaces, edge_keep):
    """Return the action for text[i], or None for an ordinary character."""
    cp = ord(text[i])
    if _is_tag_char(text[i]):
        return "kept" if _in_flag(text, i) else "removed"
    if (cp in REMOVE_CPS or 0x2061 <= cp <= 0x2064
            or 0x202A <= cp <= 0x202E or 0x2066 <= cp <= 0x2069):
        return "removed"
    if cp in SPACE_CPS or 0x2000 <= cp <= 0x200A:
        return "kept" if keep_spaces else "space"
    if cp in JOINERS:
        return _joiner_action(text, i, edge_keep)
    return None


def clean_chars(text, keep_spaces=False, edge_keep=False):
    """Return (cleaned text, Counter of (code point, action)) for text."""
    tally = Counter()
    out = []
    for i, ch in enumerate(text):
        action = _classify(text, i, keep_spaces, edge_keep)
        if action is None:
            out.append(ch)
            continue
        tally[(ord(ch), action)] += 1
        out.append(ch if action == "kept" else ACTION_OUT[action])
    return "".join(out), tally


def hidden_findings(tally):
    rows = []
    for (cp, action), n in sorted(tally.items()):
        name = unicodedata.name(chr(cp), "UNNAMED")
        rows.append({"section": "hidden", "item": f"U+{cp:04X} {name}"[:40],
                     "action": action, "count": n,
                     "code": f"U+{cp:04X}", "name": name})
    return rows


def decode_text(raw):
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError as e:
        raise CleanError("not UTF-8 text") from e
