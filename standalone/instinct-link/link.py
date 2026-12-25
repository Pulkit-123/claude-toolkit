#!/usr/bin/env python3
"""Talk to one iMessage contact (Instinct) and nobody else.

  link.py setup <handle>      save Instinct's number or Apple ID
  link.py watch [--after ID]  print new messages from that chat, one JSON line each
  link.py send "text"         send to that chat, labelled as from Claude
  link.py sendfile PATH       send one file, any type, to that chat

The watcher is off unless a session starts it. Only one can run at a time, it
starts from "now" (no history), and it stops itself after 30 minutes.
--after ID is for the same session to resume its own watch without a gap.
"""
import fcntl
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.environ.get("LINK_STATE", os.path.join(HERE, "state.json"))
DB = os.environ.get("LINK_DB", os.path.expanduser("~/Library/Messages/chat.db"))
LABEL = "[From Claude] "
MAX_SENDS_PER_HOUR = 20  # stops two agents looping
WATCH_SECONDS = 30 * 60  # a forgotten watcher cannot outlive this

# Direct chat (style 45) with the saved handle only; skips reactions.
QUERY = """
SELECT m.ROWID, m.text, m.attributedBody
FROM message m
JOIN chat_message_join j ON j.message_id = m.ROWID
JOIN chat c ON c.ROWID = j.chat_id
WHERE m.ROWID > ? AND m.is_from_me = 0 AND c.style = 45
  AND lower(c.chat_identifier) = lower(?)
  AND COALESCE(m.associated_message_type, 0) = 0
ORDER BY m.ROWID
"""

SEND_SCRIPT = """
on run argv
  tell application "Messages"
    set svc to 1st account whose service type = iMessage
    send (item 2 of argv) to participant (item 1 of argv) of svc
  end tell
end run
"""


def load():
    try:
        with open(STATE) as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def save(state):
    with open(STATE + ".tmp", "w") as f:
        json.dump(state, f)
    os.replace(STATE + ".tmp", STATE)


def body_text(text, blob):
    """Newer macOS often leaves `text` empty and stores it in attributedBody."""
    if text:
        return text
    if not blob or b"NSString" not in blob:
        return "(attachment or unreadable message)"
    s = blob.split(b"NSString", 1)[1][5:]
    if not s:
        return "(attachment or unreadable message)"
    if s[0] == 0x81:
        n, s = int.from_bytes(s[1:3], "little"), s[3:]
    elif s[0] == 0x82:
        n, s = int.from_bytes(s[1:5], "little"), s[5:]
    else:
        n, s = s[0], s[1:]
    return s[:n].decode("utf-8", "replace")


def connect():
    return sqlite3.connect("file:%s?mode=ro" % DB, uri=True, timeout=5)


def new_messages(db, handle, after):
    return [(r, body_text(t, b)) for r, t, b in db.execute(QUERY, (after, handle))]


def fail(message):
    print("ERROR: " + message, flush=True)  # stdout, so a monitor sees it
    sys.exit(1)


def watch(after=None, once=False):
    handle = load().get("handle") or fail("run setup first")
    lock = open(STATE + ".lock", "a")  # released automatically when we exit
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        lock.close()
        fail("another session has the watcher on; leave it to that session")
    with lock:
        try:
            db = connect()
            if after is None:  # never replay what arrived while off
                after = db.execute("SELECT COALESCE(MAX(ROWID),0) FROM message").fetchone()[0]
        except sqlite3.Error as e:
            fail("cannot read Messages (%s). Grant Full Disk Access." % e)
        print("watching after id %d" % after, flush=True)
        deadline = time.time() + WATCH_SECONDS
        failures = 0
        while True:
            try:
                for rowid, text in new_messages(db, handle, after):
                    print(json.dumps({"id": rowid, "from": "instinct", "text": text},
                                     ensure_ascii=False), flush=True)
                    after = rowid
                failures = 0
            except sqlite3.Error as e:
                failures += 1
                if failures >= 30:
                    fail("watcher stopped: %s" % e)
            if once or time.time() >= deadline:
                break
            time.sleep(1)
        db.close()
        print("watcher off, last id %d" % after, flush=True)


FILE_SCRIPT = """
on run argv
  tell application "Messages"
    set svc to 1st account whose service type = iMessage
    send (POSIX file (item 2 of argv) as alias) to participant (item 1 of argv) of svc
  end tell
end run
"""


def recent_sends():
    """The saved handle and this hour's send times; stops when the limit is reached."""
    state = load()
    handle = state.get("handle") or sys.exit("ERROR: run setup first")
    now = time.time()
    recent = [t for t in state.get("sent", []) if now - t < 3600]
    if len(recent) >= MAX_SENDS_PER_HOUR:
        sys.exit("ERROR: hourly send limit reached (%d)" % MAX_SENDS_PER_HOUR)
    return handle, recent, now


def count_send(recent, now):
    state = load()
    state["sent"] = recent + [now]
    save(state)


def send(message, dry_run=False):
    handle, recent, now = recent_sends()
    if not dry_run:
        subprocess.run(["osascript", "-e", SEND_SCRIPT, handle, LABEL + message], check=True, timeout=60)
    count_send(recent, now)
    print("dry run" if dry_run else "sent")


def send_file(path, dry_run=False):
    """One file to the saved chat only; counts towards the same hourly limit as text."""
    path = os.path.abspath(path)
    if not os.path.isfile(path):
        sys.exit("ERROR: give an existing file")
    handle, recent, now = recent_sends()
    if not dry_run:
        # Messages cannot read hidden folders such as ~/.claude, so send a copy from Pictures.
        outbox = os.path.expanduser("~/Pictures/instinct-link-outbox")
        os.makedirs(outbox, exist_ok=True)
        staged = os.path.join(outbox, "%d_%s" % (now, os.path.basename(path)))
        shutil.copyfile(path, staged)
        subprocess.run(["osascript", "-e", FILE_SCRIPT, handle, staged], check=True, timeout=60)
    count_send(recent, now)
    print("dry run" if dry_run else "sent file")


def main(argv):
    if len(argv) == 2 and argv[0] == "setup":
        state = load()
        state.pop("last", None)  # left over from the first version
        state["handle"] = argv[1].replace(" ", "")
        save(state)
        print("saved")
    elif argv == ["watch"]:
        watch()
    elif len(argv) == 3 and argv[:2] == ["watch", "--after"] and argv[2].isdigit():
        watch(after=int(argv[2]))
    elif len(argv) == 2 and argv[0] == "send":
        send(argv[1])
    elif len(argv) == 2 and argv[0] == "sendfile":
        send_file(argv[1])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
