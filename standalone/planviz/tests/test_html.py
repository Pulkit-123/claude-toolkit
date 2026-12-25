import re
import unittest

import pvhtml
import pvmodel
import pvtext
import support

NOW = support.NOW


class HtmlTests(unittest.TestCase):
    def test_needs_you_only_when_open_decisions(self):
        plan = support.small_plan()
        self.assertNotIn("id='needs-you'", pvhtml.render_html(plan, {}))
        d = pvmodel.add_decision(plan, {"what": "Pick DB", "recommended": "A", "risk": "reversible", "default_at": "2027-01-01T00:00"}, NOW)
        page = pvhtml.render_html(plan, {})
        self.assertIn("id='needs-you'", page)
        self.assertIn("Pick DB", page.split("id='needs-you'")[1])
        self.assertIn("<b>A</b>", page)
        self.assertIn(f"Reply in chat, e.g. &quot;{d}: yes&quot;", page)
        self.assertIn("answer by <time title='2027-01-01T00:00'>1 Jan, 12 am</time>", page)
        pvmodel.answer_decision(plan, d, "A", NOW)
        self.assertNotIn("id='needs-you'", pvhtml.render_html(plan, {}))

    def test_escaping(self):
        plan = pvmodel.new_plan("<script>alert(1)</script>", "a & b", NOW)
        pid = pvmodel.add_phase(plan, "<img src=x>", NOW)
        sid = pvmodel.add_step(plan, pid, "<b>bold</b>'", [], NOW)
        pvmodel.finish_step(plan, sid, {"did": "<i>", "evidence": ["<x onerror=1>"]}, {}, NOW)
        pvmodel.add_decision(plan, {"what": "<u>?", "recommended": "<a>"}, NOW)
        page = pvhtml.render_html(plan, {})
        for raw in ("<script>alert", "<img src=x>", "<b>bold</b>", "<i>", "<x onerror", "<u>?"):
            self.assertNotIn(raw, page)
        self.assertIn("&lt;script&gt;", page)

    def test_no_external_urls(self):
        page = pvhtml.render_html(support.big_plan(), {})
        self.assertNotRegex(page, r"https?://|//cdn|src=|@import|<link")
        self.assertEqual(len(re.findall(r"<script", page)), 1)

    def test_stale_tag_depends_and_statuses(self):
        plan = support.small_plan()
        pvmodel.finish_step(plan, "S1", {"did": "x"}, {"a": "h"}, NOW)
        pvmodel.start_step(plan, "S2", NOW)
        page = pvhtml.render_html(plan, {"S1": ["a"]})
        self.assertEqual(page.split("id='board'")[0].count("class='tag'"), 1)
        self.assertIn("after S1, S2", page)
        self.assertIn("st-done", page)
        self.assertIn("st-doing", page)
        self.assertIn("st-todo", page)

    def test_current_phase_open_finished_collapsed(self):
        plan = support.small_plan()
        pvmodel.finish_step(plan, "S1", {}, {}, NOW)
        pvmodel.finish_step(plan, "S2", {}, {}, NOW)
        page = pvhtml.render_html(plan, {})
        self.assertIn("<details class='phase' data-k='P1'>", page)
        self.assertIn("<details class='phase' open data-k='P2'>", page)
        self.assertIn("Stage 2 of 2: Build", page)

    def test_superseded_struck_and_collapsed(self):
        plan = support.small_plan()
        a = pvmodel.add_decision(plan, {"what": "old"}, NOW)
        b = pvmodel.add_decision(plan, {"what": "new"}, NOW)
        pvmodel.supersede(plan, a, b, NOW)
        page = pvhtml.render_html(plan, {})
        self.assertIn("class='old'", page)
        self.assertIn("replaced by D2", page)
        self.assertNotRegex(page, r"class='decs'[^>]* open")

    def test_view_only_no_inputs(self):
        page = pvhtml.render_html(support.big_plan(), {})
        self.assertNotRegex(page, r"<(input|button|form|textarea|select)")

    def test_empty_plan_renders(self):
        page = pvhtml.render_html(pvmodel.new_plan("P", "G", NOW), {})
        self.assertIn("No stages yet", page)

    def test_times_are_friendly_with_iso_tooltip(self):
        self.assertEqual(pvtext.friendly_time("2026-12-14T18:00:00+05:30"), "14 Dec, 6 pm")
        self.assertEqual(pvtext.friendly_time("2026-12-09T14:03:57+05:30"), "9 Dec, 2:03 pm")
        self.assertEqual(pvtext.friendly_time("2026-12-09T00:00"), "9 Dec, 12 am")
        self.assertEqual(pvtext.friendly_time("garbage"), "garbage")
        plan = support.small_plan()
        d = pvmodel.add_decision(plan, {"what": "q", "recommended": "A", "risk": "reversible", "default_at": "2026-12-14T18:00:00+05:30"}, NOW)
        pvmodel.answer_decision(plan, pvmodel.add_decision(plan, {"what": "r"}, NOW), "ok", NOW)
        page = pvhtml.render_html(plan, {})
        self.assertIn("14 Dec, 6 pm", page)
        self.assertIn("title='2026-12-14T18:00:00+05:30'", page)
        self.assertIn("9 Dec, 10 am", page)
        self.assertNotRegex(page, r">[^<]*\d{4}-\d\d-\d\dT")
        self.assertTrue(d)

    def test_collapsed_phase_header_shows_problem_marks(self):
        plan = support.small_plan()
        pvmodel.finish_step(plan, "S1", {}, {"a": "h"}, NOW)
        pvmodel.finish_step(plan, "S2", {}, {}, NOW)
        head = pvhtml.render_html(plan, {"S1": ["a"]}).split("<ol class='flow'>")[0]
        self.assertIn("class='mark warn'", head)
        plan = support.small_plan()
        pvmodel.set_reason(plan, "S1", "blocked", "why", NOW)
        self.assertIn("class='mark bad'", pvhtml.render_html(plan, {}).split("<ol class='flow'>")[0])
        clean = pvhtml.render_html(support.small_plan(), {})
        self.assertNotIn("class='mark", clean)

    def test_connector_line_is_visible(self):
        from pvassets import CSS
        self.assertIn("--link:", CSS)
        self.assertRegex(CSS, r"ol\.flow\{[^}]*border-left:3px solid var\(--link\)")
        self.assertEqual(CSS.count("--link:"), 2)

    def test_status_words_and_progress_in_words(self):
        plan = support.small_plan()
        pvmodel.finish_step(plan, "S1", {}, {}, NOW)
        pvmodel.start_step(plan, "S2", NOW)
        pvmodel.add_step(plan, "P2", "Blocked one", [], NOW)
        pvmodel.set_reason(plan, "S4", "blocked", "w", NOW)
        pvmodel.add_step(plan, "P2", "Skipped one", [], NOW)
        pvmodel.set_reason(plan, "S5", "skipped", "w", NOW)
        page = pvhtml.render_html(plan, {})
        for word in ("Done", "Blocked"):
            self.assertIn(f"<span class='word'>{word}</span>", page)
        for word in ("In progress", "Waiting", "Skipped"):
            self.assertIn(f"<b>Status</b> {word}", page)
        self.assertIn("1 done, 3 planned, 1 skipped", page)


if __name__ == "__main__":
    unittest.main()
