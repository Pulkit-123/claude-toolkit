"""Refresh Antigravity's copies of chosen Claude skills (it ignores linked folders).

Off unless AGY_SYNC_SKILLS names them, comma separated: "writecraft,researchcraft".
Each name is a folder in ~/.claude/skills. Antigravity's copy of that name is replaced.
"""
import os
import shutil
from pathlib import Path

HOME = Path.home()
DEST = HOME / ".gemini/config/plugins/migrated-settings/skills"
SKIP = shutil.ignore_patterns(".git", ".venv", "node_modules", "__pycache__", ".pytest_cache", "build")


def sources():
    names = (n.strip() for n in os.environ.get("AGY_SYNC_SKILLS", "").split(","))
    return {n: HOME / ".claude/skills" / n for n in names if n and Path(n).name == n and n != ".."}


def sync():
    if not DEST.is_dir():
        return []
    done = []
    for name, source in sources().items():
        if not (source / "SKILL.md").exists():
            continue
        target = DEST / name
        if target.is_symlink():
            target.unlink()
        elif target.exists():
            shutil.rmtree(target)
        shutil.copytree(source.resolve(), target, ignore=SKIP)
        done.append(name)
    return done


if __name__ == "__main__":
    print("synced:", ", ".join(sync()))
