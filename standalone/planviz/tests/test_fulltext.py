"""Long text is stored in full; the page shows a preview with the full text one click away."""

import unittest

import pvhtml
import pvmodel
import support
from pvtext import clipped, shown
from support import NOW, run_pv
from test_guard import BAD


class PreviewTests(unittest.TestCase):
    def test_short_text_is_plain_and_has_no_details(self):
        self.assertEqual(shown("short", 120), "short")

    def test_long_text_is_cut_to_cap_with_ellipsis(self):
        preview = clipped("a" * 200, 120)
        self.assertEqual(len(preview), 120)
        self.assertTrue(preview.endswith("\u2026"))

    def test_full_text_is_in_keyboard_details_and_escaped(self):
        text = "<img src=x onerror=alert(1)> " + "b" * 130
        html = shown(text, 120)
        self.assertIn("<details class='full'><summary>Full text</summary>", html)
        self.assertIn("&lt;img src=x onerror=alert(1)&gt;", html)
        self.assertNotIn("<img", html)


class PageTests(unittest.TestCase):
    def test_long_step_title_shows_preview_and_full_text_on_page(self):
        plan = support.small_plan()
        long_title = "T" * 130 + " end-marker"
        pvmodel.add_step(plan, "P1", long_title, [], NOW)
        page = pvhtml.render_html(plan, {}, generated=NOW)
        self.assertIn(long_title, page)
        self.assertIn("<details class='full'><summary>Full text</summary>", page)
        self.assertIn("\u2026", page)

    def test_long_decision_text_is_kept_in_full_in_plan(self):
        plan = support.small_plan()
        what = "Q" * 150
        pvmodel.add_decision(plan, {"what": what, "risk": "irreversible"}, NOW)
        self.assertEqual(plan["decisions"][0]["what"], what)
        self.assertEqual(pvmodel.validate(plan), [])


class CliTests(unittest.TestCase):
    def setUp(self):
        import tempfile
        from pathlib import Path

        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        run_pv(self.dir, "init", "Shop", "Build the shop")

    def tearDown(self):
        self._tmp.cleanup()

    def test_secret_in_long_text_is_still_refused(self):
        run_pv(self.dir, "phase", "add", "Setup")
        before = (self.dir / "plan.json").read_text()
        code, _, err = run_pv(self.dir, "step", "add", "P1", "x" * 130 + " " + BAD["key"])
        self.assertEqual(code, 1)
        self.assertEqual((self.dir / "plan.json").read_text(), before)
        self.assertTrue(err)

    def test_empty_owner_still_uses_default_not_blank(self):
        plan = pvmodel.new_plan("p", "g", NOW, owner="")
        self.assertEqual(plan["owner"], pvmodel.DEFAULT_OWNER)


if __name__ == "__main__":
    unittest.main()
