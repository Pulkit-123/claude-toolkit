"""Where your own files live: notes, themes and icons.

They sit outside the plugin folder so that a plugin update never overwrites them:
$SLIDECRAFT_HOME if set, else ~/.slidecraft
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

USER_DIR = Path(os.environ.get("SLIDECRAFT_HOME") or Path.home() / ".slidecraft").expanduser()
ICON_PNG_DIR = USER_DIR / "icons"
ICON_LIBRARY_PATH = USER_DIR / "icon_library.json"

_said: set[str] = set()


def warn_once(message: str) -> None:
    if message not in _said:
        _said.add(message)
        print(f"slidecraft: {message}", file=sys.stderr)


def missing_icon(name: str) -> None:
    warn_once(f"icon '{name}' is not installed, so a plain dot was drawn in its place. slidecraft ships no "
              "icons; see BRING-YOUR-OWN.md. Do not deliver a deck with stand-in dots.")
