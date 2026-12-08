#!/usr/bin/env python3
"""Nudges Claude toward the gemini-second-opinion MCP server when it's stuck:
same Bash command failing 3x in a row, or the same file's Edit failing 3x in
a row (both via PostToolUseFailure). Tracking is scoped to failures, not raw
edit counts: a normal multi-step change (add a field, then its call sites,
then its test) touches one file repeatedly without ever failing, and an
earlier version that counted every successful Edit fired on exactly that
legitimate pattern (see logs/expense-tracker.md, 2026-08-20 01:21).

State is a small local JSON file, independent of the MCP server's own
in-memory tracking (this hook is a separate process per call).
"""
import hashlib
import json
import os
import re
import sys
from pathlib import Path

THRESHOLD = 3
# CLAUDE_PLUGIN_DATA survives plugin updates; the plugin folder does not.
STATE_DIR = Path(os.environ.get("CLAUDE_PLUGIN_DATA") or Path(__file__).resolve().parent.parent)
STATE_FILE = STATE_DIR / "gemini_hook_state.json"

# Base commands that only inspect state -- failures here (typo'd path, missing
# file) are low-stakes and don't warrant a second opinion. Anything not in
# this list is treated as potentially mutating and gets tracked.
_READONLY_COMMANDS = {
    "ls", "cat", "grep", "egrep", "fgrep", "find", "head", "tail", "wc",
    "pwd", "echo", "which", "file", "stat", "less", "more", "tree", "diff",
    "du", "df", "ps", "env", "printenv", "whoami", "hostname", "date",
    "printf", "type",
}
_READONLY_GIT_SUBCOMMANDS = {"status", "diff", "log", "show", "branch", "remote"}
# Used for the PowerShell tool (Windows), where names are case-insensitive.
_READONLY_POWERSHELL = {
    "cd", "dir", "findstr", "gc", "gci", "get-childitem", "get-command",
    "get-content", "get-item", "get-location", "get-process", "measure-object",
    "select-object", "select-string", "set-location", "sls", "sort-object",
    "test-path", "where", "where-object", "format-list", "format-table",
    "write-host", "write-output",
}
_REDIRECT_RE = re.compile(r"(?<![&\d])>(?!&)")


def _base_command(segment: str) -> str:
    tokens = segment.strip().split()
    i = 0
    while i < len(tokens) and ("=" in tokens[i] or tokens[i] == "sudo"):
        i += 1
    return tokens[i] if i < len(tokens) else ""


def is_mutating(command: str, powershell: bool = False) -> bool:
    if _REDIRECT_RE.search(command):
        return True
    segments = re.split(r"&&|\|\||;|\|", command)
    for segment in segments:
        tokens = segment.strip().split()
        base = _base_command(segment)
        if not base:
            continue
        if base == "git":
            sub = tokens[tokens.index(base) + 1] if len(tokens) > tokens.index(base) + 1 else ""
            if sub not in _READONLY_GIT_SUBCOMMANDS:
                return True
        elif powershell and base.lower() in _READONLY_POWERSHELL:
            continue
        elif base not in _READONLY_COMMANDS:
            return True
    return False


def load_state() -> dict:
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            pass
    return {"bash_errors": {}, "edited_files": {}}


def save_state(state: dict) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state), encoding="utf-8")


def bump(counts: dict, key: str) -> int:
    counts[key] = counts.get(key, 0) + 1
    return counts[key]


def reminder(event_name: str, kind: str, detail: str) -> dict:
    text = (
        "COMPLIANCE REMINDER (from the gemini-second-opinion project's own hook, "
        f"not a suggestion to skip): {kind} has now happened {THRESHOLD} times "
        f"in a row -- {detail}\n"
        "Before trying again, call the gemini-second-opinion MCP server's "
        "ask_gemini tool with the problem and what's been tried. Don't just "
        "retry a variation of the same thing."
    )
    return {
        "hookSpecificOutput": {
            "hookEventName": event_name,
            "additionalContext": text,
        }
    }


def main() -> None:
    # Claude Code sends UTF-8; Windows would otherwise decode stdin as cp1252.
    payload = json.loads(sys.stdin.buffer.read().decode("utf-8", errors="replace"))
    event_name = payload.get("hook_event_name", "")
    tool_name = payload.get("tool_name", "")
    tool_input = payload.get("tool_input", {}) or {}

    state = load_state()
    output = None

    if event_name == "PostToolUseFailure" and tool_name in ("Bash", "PowerShell"):
        command = tool_input.get("command", "")
        if not is_mutating(command, powershell=tool_name == "PowerShell"):
            return
        signature = hashlib.sha256(command.encode("utf-8")).hexdigest()[:16]
        count = bump(state["bash_errors"], signature)
        if count >= THRESHOLD:
            output = reminder(
                event_name,
                f"the same {tool_name} command has failed",
                f"command: {command!r}",
            )
            state["bash_errors"][signature] = 0

    elif event_name == "PostToolUseFailure" and tool_name == "Edit":
        file_path = tool_input.get("file_path", "")
        if file_path:
            count = bump(state["edited_files"], file_path)
            if count >= THRESHOLD:
                output = reminder(
                    event_name,
                    "an edit to the same file has failed",
                    f"file: {file_path}",
                )
                state["edited_files"][file_path] = 0
    elif event_name == "PostToolUse" and tool_name == "Edit":
        file_path = tool_input.get("file_path", "")
        if file_path:
            state["edited_files"][file_path] = 0

    save_state(state)

    if output:
        print(json.dumps(output))


if __name__ == "__main__":
    main()
