import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pvhtml
import pvlogic
import pvmodel
import support
from pvmodel import PlanError
from support import NOW, run_pv


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)
        run_pv(self.dir, "init", "Shop", "Goal")
        run_pv(self.dir, "phase", "add", "Setup")
        run_pv(self.dir, "step", "add", "P1", "Scaffold")

    def page(self):
        return (self.dir / "plan.html").read_text()


class CheckTests(Base):
    def test_passing_check_recorded_and_shown_green(self):
        code, out, _ = run_pv(self.dir, "done", "S1", "--did", "d", "--check", "python3 -c 'print(\"4 passed\")'")
        self.assertEqual(code, 0)
        self.assertEqual(len(out.strip().splitlines()), 1)
        self.assertIn("Test passed:", self.page())
        self.assertIn("4 passed", self.page())
        self.assertIn("class='chk ok'", self.page())

    def test_failing_check_blocks_done(self):
        run_pv(self.dir, "start", "S1")
        code, _, err = run_pv(self.dir, "done", "S1", "--check", "python3 -c 'import sys; print(\"1 failed\"); sys.exit(1)'")
        self.assertEqual(code, 1)
        self.assertIn("1 failed", err)
        self.assertIn("doing", (self.dir / "plan.json").read_text())
        self.assertNotIn('"status": "done"', (self.dir / "plan.json").read_text())

    def test_no_shell_injection(self):
        run_pv(self.dir, "done", "S1", "--check", "echo hi; touch pwned.txt")
        self.assertFalse((self.dir / "pwned.txt").exists())

    def test_missing_command_and_timeout_fail(self):
        self.assertEqual(run_pv(self.dir, "done", "S1", "--check", "no-such-cmd-xyz")[0], 1)
        import subprocess
        with mock.patch("pvstore.subprocess.run", side_effect=subprocess.TimeoutExpired("x", 60)):
            code, _, err = run_pv(self.dir, "done", "S1", "--check", "sleep 1")
        self.assertEqual(code, 1)
        self.assertIn("timed out", err)

    def test_exists_check(self):
        (self.dir / "a.txt").write_text("x")
        self.assertEqual(run_pv(self.dir, "done", "S1", "--exists", "nope.txt")[0], 1)
        self.assertEqual(run_pv(self.dir, "done", "S1", "--exists", "a.txt")[0], 0)

    def test_typed_evidence_is_reported_not_checked(self):
        run_pv(self.dir, "done", "S1", "--evidence", "pytest: 3 passed")
        page = self.page()
        self.assertIn("Reported, not checked", page)
        self.assertNotIn("Test passed:", page)

    def test_step_has_updated_time(self):
        run_pv(self.dir, "start", "S1")
        self.assertIn("updated <time", self.page())


class DecisionTests(Base):
    def test_default_risk_irreversible_and_default_at_rules(self):
        run_pv(self.dir, "decide", "Q?", "--recommended", "A")
        self.assertIn('"risk": "irreversible"', (self.dir / "plan.json").read_text())
        code, _, err = run_pv(self.dir, "decide", "R?", "--recommended", "A", "--default-at", "2030-01-01T10:00")
        self.assertEqual(code, 1)
        self.assertIn("reversible", err)
        self.assertEqual(run_pv(self.dir, "decide", "R?", "--recommended", "A", "--risk", "reversible", "--default-at", "2030-01-01T18:00")[0], 0)

    def test_page_wording_by_risk(self):
        run_pv(self.dir, "decide", "Q?", "--recommended", "A")
        run_pv(self.dir, "decide", "R?", "--recommended", "B", "--risk", "reversible", "--default-at", "2030-01-14T18:00")
        page = self.page()
        self.assertIn("Hard-to-undo choices wait for your answer.", page)
        self.assertIn("If you don&#x27;t answer by <time title=&#x27;2030-01-14T18:00&#x27;>14 Jan, 6 pm</time> I&#x27;ll go with my suggestion; you can change it later.".replace("&#x27;", "'"), page.replace("&#x27;", "'"))

    def test_check_lists_only_overdue_reversible(self):
        run_pv(self.dir, "decide", "R?", "--recommended", "B", "--risk", "reversible", "--default-at", "2020-01-01T10:00")
        run_pv(self.dir, "decide", "Q?", "--recommended", "A")
        out = run_pv(self.dir, "check")[1]
        self.assertIn("OVERDUE D1", out)
        self.assertNotIn("D2", out)

    def test_answer_suggested_and_all(self):
        run_pv(self.dir, "decide", "Q1?", "--recommended", "Google only")
        run_pv(self.dir, "decide", "Q2?", "--recommended", "B", "--risk", "reversible")
        run_pv(self.dir, "decide", "Q3?", "--recommended", "C", "--risk", "reversible")
        out = run_pv(self.dir, "answer", "--suggested", "D1")[1]
        self.assertEqual(out.strip(), "D1 recorded: Google only")
        out = run_pv(self.dir, "answer", "--all-suggested")[1]
        self.assertIn("D2 recorded: B", out)
        self.assertIn("D3 recorded: C", out)
        self.assertEqual(len(out.strip().splitlines()), 1)

    def test_all_suggested_skips_irreversible(self):
        run_pv(self.dir, "decide", "Q1?", "--recommended", "A")
        code, _, err = run_pv(self.dir, "answer", "--all-suggested")
        self.assertEqual(code, 1)
        self.assertIn("nothing", err.lower())

    def test_plain_answer_output_repeats_answer(self):
        run_pv(self.dir, "decide", "Q1?", "--recommended", "A")
        self.assertEqual(run_pv(self.dir, "answer", "D1", "Google only")[1].strip(), "D1 recorded: Google only")

    def test_decided_line_shown(self):
        run_pv(self.dir, "decide", "Which login?", "--recommended", "A")
        run_pv(self.dir, "answer", "D1", "Google only")
        self.assertRegex(self.page(), r"You chose Google only, <time[^>]*>[^<]+</time>")

    def test_board_lists_all_questions_irreversible_first(self):
        plan = support.small_plan()
        for i in range(5):
            risk = "reversible" if i < 3 else "irreversible"
            pvmodel.add_decision(plan, {"what": f"Q{i}", "recommended": "A", "risk": risk}, f"2026-12-0{i + 1}T10:00:00")
        page = pvhtml.render_html(plan, {})
        col = page.split("id='needs-you'")[1].split("</section>")[0]
        self.assertEqual(col.count("<li>"), 5)
        self.assertLess(col.index("Q3"), col.index("Q0"))


class PlainLanguageTests(unittest.TestCase):
    def test_renames_and_ids_after_title(self):
        plan = support.small_plan()
        a = pvmodel.add_decision(plan, {"what": "old", "recommended": "A"}, NOW)
        b = pvmodel.add_decision(plan, {"what": "new", "recommended": "B"}, NOW)
        pvmodel.supersede(plan, a, b, NOW)
        pvmodel.set_reason(plan, "S2", "blocked", "waiting on provider", NOW)
        pvmodel.finish_step(plan, "S1", {"evidence": ["x"], "checks": []}, {"f": "h"}, NOW)
        page = pvhtml.render_html(plan, {"S1": ["f"]})
        for text in ("Stage 1 of 2", "How we checked", "Replaced by D2", "My suggestion",
                     "Blocked", "waiting on provider", "Changed since finished, worth re-checking",
                     "Reply in chat, e.g. &quot;D2: yes&quot;"):
            self.assertIn(text, page.replace("&#x27;", "'"))
        for banned in ("Phase ", "Evidence", "Superseded", "Default:", "say: "):
            self.assertNotIn(banned, page)
        self.assertRegex(page, r"Scaffold</span>.*?<small class='id'>S1</small></span></summary>")

    def test_progress_words_and_added_later(self):
        plan = support.small_plan()
        pvmodel.start_step(plan, "S1", NOW)
        pvmodel.finish_step(plan, "S1", {"checks": []}, {}, NOW)
        pvmodel.add_step(plan, "P2", "Late addition", [], "2026-12-10T10:00:00+05:30")
        page = pvhtml.render_html(plan, {})
        self.assertIn("1 done, 3 planned", page)
        self.assertEqual(page.split("id='board'")[0].count("added later"), 1)

    def test_story_line(self):
        plan = support.small_plan()
        self.assertEqual(pvlogic.story(plan), "Right now: Scaffold. Nothing needs you.")
        pvmodel.start_step(plan, "S2", NOW)
        pvmodel.add_decision(plan, {"what": "q", "recommended": "A"}, NOW)
        pvmodel.add_decision(plan, {"what": "r", "recommended": "A"}, NOW)
        self.assertEqual(pvlogic.story(plan), "Right now: CI. 2 questions need you.")
        self.assertIn("Right now: CI.", pvhtml.render_html(plan, {}))

    def test_log_lines_are_plain_and_embedded_for_since_last_looked(self):
        plan = support.small_plan()
        pvmodel.finish_step(plan, "S1", {"checks": []}, {}, NOW)
        pvmodel.add_decision(plan, {"what": "Which db?", "recommended": "A"}, NOW)
        texts = [e["text"] for e in plan["log"]]
        self.assertIn("Finished: Scaffold", texts)
        self.assertTrue(any(t.startswith("New question: D1") for t in texts))
        page = pvhtml.render_html(plan, {})
        self.assertIn("id='since'", page)
        self.assertIn("Finished: Scaffold", page)

    def test_refresh_and_scroll_preserved(self):
        from pvassets import JS
        self.assertIn("15000", JS)
        self.assertNotIn("5000)", JS.replace("15000", ""))
        self.assertIn("scrollTo", JS)
        self.assertIn("scrollY", JS)

    def test_long_log_text_is_shortened_not_rejected(self):
        plan = support.small_plan()
        pvmodel.add_step(plan, "P1", "t" * 120, [], NOW)
        self.assertLessEqual(len(plan["log"][-1]["text"]), 120)
        with self.assertRaises(PlanError):
            pvmodel.add_decision(plan, {"what": "q", "risk": "maybe"}, NOW)


if __name__ == "__main__":
    unittest.main()
