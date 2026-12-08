"""Checks for course_nb.py on a made-up course folder. Never contacts NotebookLM."""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import course_nb  # noqa: E402


def put(root, rel, text="notes"):
    path = os.path.join(root, *rel.split("/"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


class Course(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = os.path.realpath(folder.name)
        put(self.root, "Moodle/week1/caf\u00e9 notes.txt", "reading one")
        put(self.root, "Moodle/week1/groups list.txt", "reading two")
        put(self.root, "Claude/summary.md", "reading three")

    def plan(self):
        upload, skipped = course_nb.plan(self.root, course_nb.load(self.root))
        return sorted(i["rel"] for i in upload), dict(skipped)

    def test_paths_use_forward_slashes_and_people_lists_are_skipped(self):
        upload, skipped = self.plan()
        self.assertEqual(upload, ["Claude/summary.md", "Moodle/week1/caf\u00e9 notes.txt"])
        self.assertIn("Moodle/week1/groups list.txt", skipped)

    def test_lists_written_with_backslashes_still_work(self):
        with open(os.path.join(self.root, course_nb.RECORD), "w", encoding="utf-8") as handle:
            json.dump({"skip": ["Moodle\\week1"], "allow": [], "files": {}}, handle)
        upload, skipped = self.plan()
        self.assertEqual(upload, ["Claude/summary.md"])
        self.assertEqual(skipped["Moodle/week1/groups list.txt"], "on your skip list")

    def test_a_pdf_that_cannot_be_checked_is_not_uploaded(self):
        put(self.root, "Moodle/slides.pdf", "%PDF-1.4 made up")
        with mock.patch.object(course_nb, "can_read_pdfs", return_value=False):
            upload, skipped = self.plan()
        self.assertNotIn("Moodle/slides.pdf", upload)
        self.assertIn("install pypdf", skipped["Moodle/slides.pdf"])

    def test_a_second_sync_is_refused_while_one_holds_the_lock(self):
        target = os.path.join(self.root, "lock")
        with open(target, "w") as first, open(target, "w") as second:
            course_nb.lock_or_stop(first)
            with self.assertRaises(SystemExit):
                course_nb.lock_or_stop(second)

    def test_a_missing_notebooklm_command_is_explained(self):
        with mock.patch.object(course_nb, "CLI", os.path.join(self.root, "nothing-here")):
            with self.assertRaises(RuntimeError) as stop:
                course_nb.run("list", "--json")
        self.assertIn("not found", str(stop.exception))

    def test_plan_prints_on_an_ascii_console(self):
        script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "course_nb.py")
        done = subprocess.run([sys.executable, script, "plan", self.root], capture_output=True,
                              env={**os.environ, "PYTHONIOENCODING": "ascii"})
        self.assertEqual(done.returncode, 0, done.stderr.decode(errors="replace"))
        self.assertIn("caf\u00e9 notes.txt", done.stdout.decode("utf-8"))

    def main(self, *args, **fakes):
        out = io.StringIO()
        out.reconfigure = lambda **_: None
        err = io.StringIO()
        err.reconfigure = lambda **_: None
        with mock.patch.object(sys, "argv", ["course_nb.py", *args]), \
                mock.patch.object(course_nb, "run", **fakes) as run, \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            course_nb.main()
        return run, out.getvalue()

    def test_sync_without_asked_uploads_nothing(self):
        run, out = self.main("sync", self.root)
        run.assert_not_called()
        self.assertIn("Nothing uploaded", out)

    def test_sync_with_a_stand_in_notebooklm(self):
        def fake(*args):
            if args[0] == "list":
                return {"notebooks": []}
            return {"notebook": {"id": "nb1"}} if args[0] == "create" else {"source": {"id": "s"}}

        _, out = self.main("sync", self.root, "--asked", side_effect=fake)
        self.assertIn("added 2 of 2", out)
        self.assertIn("Claude/summary.md", course_nb.load(self.root)["files"])


if __name__ == "__main__":
    unittest.main()
