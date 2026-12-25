"""UserPromptSubmit hook: warn once before waking a large session after a long break.

After an hour the prompt cache has expired, so the next message stores the whole
conversation again. If the session is large, the first message is stopped with a
short note; sending it again goes through. Runs locally and uses no tokens.
Any error lets the message through.
"""
import datetime as dt
import json
import os
import sys

IDLE_SECONDS = 3600
SIZE_LIMIT = 200_000
STATE = os.path.join(os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude"),
                     "usage-idle-guard.json")
AUTOMATED = ("/", "<task-notification", "<ci-monitor-event", "<side-sessions-event",
             "<cross-session-message", "<agent-message", "<<autonomous", "<scheduled-task")


def _tail_lines(path):
    with open(path, "rb") as handle:
        handle.seek(0, os.SEEK_END)
        handle.seek(max(handle.tell() - 4_000_000, 0))
        return handle.read().decode("utf-8", "ignore").splitlines()


def _request_info(row):
    if row.get("type") != "assistant" or row.get("isSidechain"):
        return None
    usage = (row.get("message") or {}).get("usage") or {}
    size = sum((usage.get(key) or 0) for key in
               ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
    stamp = row.get("timestamp")
    return (stamp, size) if size and stamp else None


def last_request(path):
    """Time and size of the newest main-conversation request, from the end of the file."""
    for line in reversed(_tail_lines(path)):
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if row.get("type") == "system" and row.get("subtype") == "compact_boundary":
            return None
        info = _request_info(row)
        if info:
            return info
    return None


def _already_warned(session, stamp):
    try:
        with open(STATE, encoding="utf-8") as handle:
            warned = json.load(handle)
    except (OSError, ValueError):
        warned = {}
    if not isinstance(warned, dict):
        warned = {}
    if warned.get(session) == stamp:
        return True
    warned[session] = stamp
    os.makedirs(os.path.dirname(STATE) or ".", exist_ok=True)
    with open(STATE, "w", encoding="utf-8") as handle:
        json.dump(dict(list(warned.items())[-200:]), handle)
    return False


def main():
    # Claude Code sends UTF-8; Windows would otherwise decode stdin as cp1252.
    reconfigure = getattr(sys.stdin, "reconfigure", None)
    if reconfigure:
        reconfigure(encoding="utf-8", errors="replace")
    event = json.load(sys.stdin)
    if (event.get("prompt") or "").lstrip().startswith(AUTOMATED):
        return
    found = last_request(event["transcript_path"])
    if not found:
        return
    stamp, size = found
    then = dt.datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    idle = (dt.datetime.now(dt.timezone.utc) - then).total_seconds()
    if idle < IDLE_SECONDS or size < SIZE_LIMIT:
        return
    if _already_warned(event.get("session_id") or "", stamp):
        return
    print(json.dumps({"decision": "block", "reason": (
        f"Usage check: this session is about {size // 1000}k tokens and has been idle for "
        f"{idle / 3600:.1f} hours, so continuing stores all of it again. For a new task, start "
        "a new session. To carry on here, send the same message again.")}))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        sys.exit(0)
