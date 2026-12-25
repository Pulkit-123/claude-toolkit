#!/usr/bin/env python3
"""Offline test against a fake Messages database. Sends nothing."""
import contextlib
import fcntl
import io
import json
import os
import sqlite3
import tempfile
import unittest

import link


def blob(text):
    raw = text.encode()
    size = bytes([len(raw)]) if len(raw) < 128 else b"\x81" + len(raw).to_bytes(2, "little")
    return b"\x04\x0bstreamtyped..NSString\x01\x94\x84\x01+" + size + raw + b"\x86\x84"


class LinkTest(unittest.TestCase):
    def setUp(self):
        d = tempfile.mkdtemp()
        link.DB, link.STATE = os.path.join(d, "chat.db"), os.path.join(d, "state.json")
        self.db = sqlite3.connect(link.DB)
        self.db.executescript(
            "CREATE TABLE message(ROWID INTEGER PRIMARY KEY, text TEXT, attributedBody BLOB,"
            " is_from_me INT, associated_message_type INT);"
            "CREATE TABLE chat(ROWID INTEGER PRIMARY KEY, chat_identifier TEXT, style INT);"
            "CREATE TABLE chat_message_join(chat_id INT, message_id INT);"
            "INSERT INTO chat VALUES(1,'+15550000001',45),(2,'+15550000002',45),(3,'group',43);"
        )
        self.add(1, "old history")  # id 1
        link.main(["setup", "+1 555 000 0001"])

    def add(self, chat, text=None, body=None, mine=0, reaction=0):
        cur = self.db.execute("INSERT INTO message VALUES(NULL,?,?,?,?)", (text, body, mine, reaction))
        self.db.execute("INSERT INTO chat_message_join VALUES(?,?)", (chat, cur.lastrowid))
        self.db.commit()

    def run_once(self, after=None):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            link.watch(after=after, once=True)
        return [json.loads(l)["text"] for l in out.getvalue().splitlines() if l.startswith("{")]

    def test_only_incoming_messages_from_the_saved_chat(self):
        self.add(1, "hello")
        self.add(1, body=blob("from blob \u20b9"))
        self.add(1, body=blob("x" * 400))
        self.add(1, "my own", mine=1)
        self.add(1, "a reaction", reaction=2000)
        self.add(2, "someone else")
        self.add(3, "group chatter")
        self.assertEqual(self.run_once(after=1), ["hello", "from blob \u20b9", "x" * 400])

    def test_fresh_watch_reads_no_history(self):
        self.add(1, "arrived while off")
        self.assertEqual(self.run_once(), [])

    def test_only_one_watcher_at_a_time(self):
        with open(link.STATE + ".lock", "a") as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            with self.assertRaises(SystemExit):
                self.run_once(after=0)
        self.assertEqual(self.run_once(), [])  # free again once released

    def test_send_file_needs_a_real_file_and_counts_towards_the_limit(self):
        with contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(SystemExit):
                link.send_file("/no/such/file", dry_run=True)
            for _ in range(link.MAX_SENDS_PER_HOUR):
                link.send_file(__file__, dry_run=True)
        with self.assertRaises(SystemExit):
            link.send("one too many", dry_run=True)

    def test_send_limit(self):
        with contextlib.redirect_stdout(io.StringIO()):
            for _ in range(link.MAX_SENDS_PER_HOUR):
                link.send("hi", dry_run=True)
        with self.assertRaises(SystemExit):
            link.send("one too many", dry_run=True)


if __name__ == "__main__":
    unittest.main()
