"""Per-calling-project feedback log, kept in this tool's own data folder rather
than in the calling project.
"""
import os
import re
from datetime import datetime
from pathlib import Path

# As an installed plugin, logs go in CLAUDE_PLUGIN_DATA (kept across updates).
_LOGS_DIR = Path(
    os.environ.get("CLAUDE_PLUGIN_DATA") or Path(__file__).resolve().parent.parent
) / "logs"


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")
    return slug or "unknown-project"


def log(project_name: str, category: str, note: str) -> str:
    _LOGS_DIR.mkdir(parents=True, exist_ok=True)
    path = _LOGS_DIR / f"{_slugify(project_name)}.md"

    is_new = not path.exists()
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    entry = f"## {timestamp} — {category}\n{note.strip()}\n\n"

    with path.open("a", encoding="utf-8") as f:
        if is_new:
            f.write(f"# Feedback log: {project_name}\n\n")
        f.write(entry)

    return f"Logged to {path}"
