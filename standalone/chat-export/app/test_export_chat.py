"""Checks for export_chat.py using made-up chats only; your own chats are never opened."""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from unittest import mock

if sys.version_info >= (3, 11):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import export_chat as app
else:
    sys.exit("Python 3.11 or newer is needed.")

ROOT_PARENT = "00000000-0000-4000-8000-000000000000"


def message(uuid, parent, sender, minute, **extra):
    return {"uuid": uuid, "parent_message_uuid": parent, "sender": sender,
            "created_at": f"2026-01-05T10:{minute:02d}:00Z", **extra}


CHAT = {"uuid": "c-1", "name": "Trip plan", "updated_at": "2026-01-05T10:09:00Z", "chat_messages": [
    message("a", ROOT_PARENT, "human", 0, text="old fallback", content=[],
            attachments=[{"file_name": "notes_v2.txt", "extracted_content": "pack boots"}]),
    message("b", "a", "assistant", 1, content=[{"type": "text", "text": "first try"}]),
    message("c", "a", "assistant", 2, content=[
        {"type": "thinking", "thinking": "weigh it"},
        {"type": "tool_use", "name": "web_search", "input": {"query": "hills"}},
        {"type": "tool_result", "content": [{"type": "text", "text": "found"}]},
        {"type": "text", "text": "Plan:\n- walk <script>alert(1)</script>"}])]}


def zipped(chats, name="conversations.json"):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as pack:
        pack.writestr(name, json.dumps(chats))
        pack.writestr("users.json", "[]")
    return buf.getvalue()


class ClaudeChatExport(unittest.TestCase):
    def setUp(self):
        app.IMPORTED.clear()
        self.addCleanup(app.IMPORTED.clear)

    def test_reads_a_zip_or_the_bare_file(self):
        self.assertEqual(app.add_export(zipped([CHAT])), 1)
        self.assertEqual(app.add_export(json.dumps([CHAT]).encode("utf-8-sig")), 1)
        self.assertEqual(len(app.IMPORTED), 1)  # the same chat twice is listed once
        self.assertEqual(app.chat_row("chat-c-1", CHAT)["title"], "Trip plan")

    def test_refuses_other_files_with_a_plain_message(self):
        for data in (zipped([CHAT], "other.json"), b"not json", b'{"a": 1}', b"[]"):
            with self.assertRaises(ValueError):
                app.add_export(data)

    def test_newest_branch_files_and_hidden_kinds(self):
        msgs = app.chat_messages(CHAT)
        self.assertEqual([m["role"] for m in msgs], ["user", "assistant"])
        page = app.render_messages(msgs)
        self.assertIn("old fallback", page)
        self.assertNotIn("first try", page)  # the replaced answer
        self.assertIn('<span class="file">notes_v2.txt</span>', page)
        for part in ("seg-thinking", "seg-tool", "seg-system", "pack boots", "<li>walk"):
            self.assertIn(part, page)

    def test_a_broken_link_keeps_everything(self):
        rows = [message("a", "gone", "human", 0, text="one"), message("b", "a", "assistant", 1, text="two")]
        self.assertEqual(len(app.chat_messages({"chat_messages": rows})), 2)


class SafePages(unittest.TestCase):
    def render(self, text, role="user"):
        return app.render_messages([{"role": role, "ts": None, "segs": [{"kind": "text", "text": text}]}])

    def test_markup_in_a_chat_is_shown_not_run(self):
        page = self.render('hi <img src=x onerror="go()"> <script>x()</script> <a href="javascript:x()">l</a>')
        self.assertNotIn("<img", page)
        self.assertNotIn("<script", page)
        self.assertNotIn("javascript:", page)
        self.assertIn("&lt;script&gt;", page)

    def test_nothing_that_was_typed_disappears(self):
        self.assertIn("a&lt;b and c&gt;d", self.render("if a<b and c>d", "assistant"))
        self.assertIn("&lt;![CDATA[ z", self.render("<![CDATA[ z", "assistant"))

    def test_ordinary_formatting_is_kept(self):
        page = self.render("a<br>b **c** `x<y` [w](https://example.com)\n\n| h |\n|---:|\n| 1 |", "assistant")
        for part in ("<br>", "<strong>c</strong>", "<code>x&lt;y</code>", 'href="https://example.com"',
                     "<table>", "text-align: right"):
            self.assertIn(part, page)

    def test_attached_paths_become_short_names(self):
        page = self.render('see @"C:\\Users\\username\\my_file.txt" and @/home/username/a_b.md')
        self.assertIn('<span class="file">my_file.txt</span>', page)
        self.assertIn('<span class="file">a_b.md</span>', page)
        self.assertNotIn("username", page)


class Titles(unittest.TestCase):
    def test_a_title_from_the_first_message_has_no_full_path(self):
        with tempfile.TemporaryDirectory() as projects:
            os.makedirs(os.path.join(projects, "p"))
            row = {"type": "user", "message": {"content": "check @/home/username/plan.md\nplease"}}
            with open(os.path.join(projects, "p", "s.jsonl"), "w", encoding="utf-8") as handle:
                handle.write(json.dumps(row))
            with mock.patch.object(app, "PROJECTS", projects), mock.patch.object(app, "desktop_meta_files", list):
                self.assertEqual(app.discover_sessions()[0]["title"], "check plan.md please")


@unittest.skipUnless(shutil.which("node"), "needs Node to run the page's own code")
class ShortenPaths(unittest.TestCase):
    def test_mac_and_windows_paths(self):
        script = app.APP[app.APP.index("const QUOTED_PATH"):app.APP.index("$('#paths').onclick")]
        cases = ["open /Users/username/work/a.txt now", "C:\\Users\\username\\work\\a.txt",
                 '"C:\\\\Users\\\\username\\\\work\\\\a.txt"', "C:/Users/username/work/a.txt",
                 '"C:\\\\Users\\\\username"', "https://example.com/Users/username/x"]
        script += ("const run = v => v.replace(QUOTED_PATH, (all, q, p) => q + shortPath(p) + q)"
                   ".replace(BARE_PATH, p => shortPath(p));\n"
                   f"console.log(JSON.stringify({json.dumps(cases)}.map(run)));")
        with tempfile.TemporaryDirectory() as tmp:
            source = os.path.join(tmp, "p.js")
            with open(source, "w", encoding="utf-8") as handle:
                handle.write(script)
            out = subprocess.run(["node", source], capture_output=True, encoding="utf-8", check=True).stdout
        self.assertEqual(json.loads(out), ["open a.txt now", "a.txt", '"a.txt"', "a.txt", '"~"', cases[-1]])


if __name__ == "__main__":
    unittest.main()
