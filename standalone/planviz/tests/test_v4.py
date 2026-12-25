import json
import re
import tempfile
import unittest
import zipfile
from pathlib import Path

import pvassets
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
        run_pv(self.dir, "step", "add", "P1", "Old plan")

    def page(self):
        return (self.dir / "plan.html").read_text()


class ShareOverrideTests(Base):
    def test_share_proceeds_and_note_stays_in_shared_page(self):
        run_pv(self.dir, "--allow-sensitive", "public address", "step", "add", "P1", "mail a@b.com")
        code, out, _ = run_pv(self.dir, "share")
        self.assertEqual(code, 0)
        self.assertIn("plan-share.zip", out)
        with zipfile.ZipFile(self.dir / "plan-share.zip") as z:
            html = z.read("plan.html").decode()
        self.assertIn("1 safety check skipped on purpose, details", html)
        self.assertIn("Reason: public address. Ask the person who made this before relying on the result.", html)

    def test_share_still_refuses_new_sensitive_text_without_override(self):
        data = json.loads((self.dir / "plan.json").read_text())
        data["phases"][0]["steps"][0]["did"] = "mail a@b.com"
        (self.dir / "plan.json").write_text(json.dumps(data))
        self.assertEqual(run_pv(self.dir, "share")[0], 1)

    def test_override_wording_is_not_a_safeguard_claim(self):
        text = (Path(__file__).resolve().parent.parent / "README.md").read_text().lower()
        self.assertNotIn("safeguard", text)
        self.assertNotIn("blocks `share`", text)


class StatusVocabularyTests(unittest.TestCase):
    def plan(self):
        plan = support.small_plan()
        pvmodel.finish_step(plan, "S1", {"checks": []}, {}, NOW)
        pvmodel.start_step(plan, "S2", NOW)
        pvmodel.add_decision(plan, {"what": "Q?", "recommended": "A", "step": "S3"}, NOW)
        pvmodel.add_step(plan, "P2", "Blocked one", [], NOW)
        pvmodel.set_reason(plan, "S4", "blocked", "why", NOW)
        return plan

    def test_headline_words_are_only_three(self):
        flow = pvhtml.render_html(self.plan(), {}).split("id='board'")[0]
        words = re.findall(r"<span class='word'>([^<]+)</span>", flow)
        self.assertEqual(sorted(set(words)), ["Blocked", "Done", "Waiting on you"])

    def test_other_statuses_sit_in_expanded_body(self):
        flow = pvhtml.render_html(self.plan(), {}).split("id='board'")[0]
        self.assertIn("<b>Status</b> In progress", flow)
        self.assertIn("<b>Status</b> Waiting", flow)
        self.assertNotIn("<span class='word'>In progress", flow)


class QuestionsAtTopTests(unittest.TestCase):
    def test_cards_in_words_ids_secondary_no_summary_ids(self):
        plan = support.small_plan()
        self.assertNotIn("id='needs-you'", pvhtml.render_html(plan, {}))
        pvmodel.add_decision(plan, {"what": "Which login?", "recommended": "A"}, NOW)
        pvmodel.add_decision(plan, {"what": "Which db?", "recommended": "B"}, NOW)
        page = pvhtml.render_html(plan, {})
        self.assertIn("Right now: Scaffold. 2 questions need you.", page)
        self.assertNotIn("questions need you: D", page)
        card = page.split("id='needs-you'")[1].split("</section>")[0]
        self.assertRegex(card, r"Which login\? <small class='id'>D1</small>")
        self.assertIn("Reply in chat, e.g.", card)
        self.assertIn("Hard-to-undo choices wait for your answer.", card)

    def test_headline_counts_first_and_loud(self):
        plan = support.small_plan()
        pvmodel.finish_step(plan, "S1", {"checks": []}, {}, NOW)
        pvmodel.set_reason(plan, "S2", "blocked", "x", NOW)
        pvmodel.add_decision(plan, {"what": "Q?", "recommended": "A"}, NOW)
        page = pvhtml.render_html(plan, {})
        self.assertIn("<b>1</b>step done", page)
        self.assertIn("<b>1</b>question waiting on you", page)
        self.assertIn("<b>1</b>step blocked", page)
        self.assertNotIn("sep", page.split("class='heads'")[1].split("class='story'")[0])
        self.assertLess(page.index("class='heads'"), page.index("class='story'"))
        self.assertIn("white-space:nowrap", re.search(r"\.hrow\{([^}]*)\}", pvassets.CSS).group(1))

    def test_decided_change_it_only_when_reversible(self):
        plan = support.small_plan()
        pvmodel.add_decision(plan, {"what": "Soft?", "recommended": "A", "risk": "reversible"}, NOW)
        pvmodel.add_decision(plan, {"what": "Hard?", "recommended": "B"}, NOW)
        pvmodel.answer_decision(plan, "D1", "go with SQLite", NOW)
        pvmodel.answer_decision(plan, "D2", "go with your suggestion", NOW)
        decided = pvhtml.render_html(plan, {}).split("class='decided'")[1].split("</section>")[0]
        soft, hard = decided.split("Soft?")[1].split("<li>")[0], decided.split("Hard?")[1].split("<li>")[0]
        self.assertIn("You chose SQLite", soft)
        self.assertIn("Change it?", soft)
        self.assertIn("You chose B", hard)
        self.assertNotIn("Change it?", hard)
        self.assertNotIn("go with", decided)

    def test_new_question_log_entries_are_dropped_from_since(self):
        plan = support.small_plan()
        pvmodel.add_decision(plan, {"what": "Q?", "recommended": "A"}, NOW)
        pvmodel.finish_step(plan, "S1", {"checks": []}, {}, NOW)
        page = pvhtml.render_html(plan, {})
        data = page.split("data-log='")[1].split("'")[0]
        self.assertNotIn("New question", data)
        self.assertIn("Finished: Scaffold", data)

    def test_log_is_last_and_collapsed_with_quiet_select_styles(self):
        page = pvhtml.render_html(support.small_plan(), {})
        self.assertRegex(page, r"<details id='since' class='since' data-k='since'[^>]* hidden><summary>")
        self.assertNotIn("<details id='since' class='since' data-k='since' open", page)
        self.assertGreater(page.index("id='since'"), page.index("id='flow'"))
        self.assertIn("color-scheme:light dark", pvassets.CSS)
        self.assertIn(".since select{", pvassets.CSS)
        self.assertIn("id='slist'", page)


class IrreversibleTests(Base):
    def test_no_default_or_went_default_for_irreversible(self):
        plan = support.small_plan()
        with self.assertRaises(PlanError):
            pvmodel.add_decision(plan, {"what": "Q?", "recommended": "A", "default_at": "2030-01-01T10:00"}, NOW)
        pvmodel.add_decision(plan, {"what": "Q?", "recommended": "A"}, NOW)
        with self.assertRaises(PlanError):
            pvmodel.went_default(plan, "D1", NOW)
        self.assertEqual(run_pv(self.dir, "decide", "Q?", "--recommended", "A", "--default-at", "2030-01-01T10:00")[0], 1)
        run_pv(self.dir, "decide", "Q?", "--recommended", "A")
        self.assertEqual(run_pv(self.dir, "answer", "--went-default", "D1")[0], 1)

    def test_rule_sentence_only_on_irreversible_cards_and_deadline_only_on_its_card(self):
        rule = "Hard-to-undo choices wait for your answer."
        deadline = "If you don't answer by"
        plan = support.small_plan()
        pvmodel.add_decision(plan, {"what": "Soft?", "recommended": "A", "risk": "reversible", "default_at": "2030-01-14T18:00"}, NOW)
        page = pvhtml.render_html(plan, {})
        self.assertIn(deadline, page)
        self.assertNotIn(rule, page)
        pvmodel.add_decision(plan, {"what": "Hard?", "recommended": "B"}, NOW)
        cards = pvhtml.render_html(plan, {}).split("id='needs-you'")[1].split("</section>")[0].split("<li>")[1:]
        soft = next(c for c in cards if "Soft?" in c)
        hard = next(c for c in cards if "Hard?" in c)
        self.assertIn(deadline, soft)
        self.assertNotIn(rule, soft)
        self.assertIn(rule, hard)
        self.assertNotIn(deadline, hard)
        pvmodel.answer_decision(plan, "D2", "B", NOW)
        self.assertNotIn(rule, pvhtml.render_html(plan, {}))

    def test_needs_section_is_not_red(self):
        light = dict(re.findall(r"--([\w-]+):(#[0-9a-fA-F]{6})", pvassets.CSS.split("@media")[0]))
        dark = dict(re.findall(r"--([\w-]+):(#[0-9a-fA-F]{6})", pvassets.CSS.split("@media")[1].split("*{box-sizing")[0]))
        for palette in (light, dark):
            self.assertNotEqual(palette["need"], palette["blocked"])
        self.assertNotRegex(pvassets.CSS, r"\.need\{[^}]*--blocked")


class ReplacedStepTests(Base):
    def test_cli_replaces_step_and_excludes_from_counts(self):
        code, out, _ = run_pv(self.dir, "supersede-step", "S2", "--why", "Requirement changed", "--by", "S1")
        self.assertEqual((code, len(out.strip().splitlines())), (0, 1))
        plan = json.loads((self.dir / "plan.json").read_text())
        step = plan["phases"][0]["steps"][1]
        self.assertEqual((step["status"], step["superseded_by"]), ("superseded", "S1"))
        self.assertEqual(pvlogic.counts(plan)["total"], 1)
        self.assertEqual(pvlogic.progress(plan), (0, 1))
        self.assertIn("0 done, 1 planned", self.page())
        self.assertEqual(self.page().count("Replaced by S1"), 2)
        self.assertIn("0 of 1 done", self.page())

    def test_replaced_note_in_flow_and_board_and_unknown_by_rejected(self):
        run_pv(self.dir, "supersede-step", "S2", "--why", "Requirement changed")
        page = self.page()
        self.assertIn("class='replaced'", page.split("id='board'")[0])
        self.assertIn("Replaced (1)", page.split("id='board'")[1])
        self.assertEqual(run_pv(self.dir, "supersede-step", "S1", "--why", "x", "--by", "S99")[0], 1)

    def test_replaced_does_not_block_next_up_or_phase_done(self):
        plan = support.small_plan()
        pvmodel.supersede_step(plan, "S2", "changed", None, NOW)
        pvmodel.finish_step(plan, "S1", {"checks": []}, {}, NOW)
        self.assertEqual(pvlogic.next_up(plan)["id"], "S3")
        self.assertTrue(pvlogic.phase_done(plan["phases"][0]))
        self.assertEqual(pvmodel.validate(plan), [])
        pvmodel.supersede_step(plan, "S1", "x" * 130, None, NOW)
        self.assertEqual(pvmodel.find_step(plan, "S1")["result"], "x" * 130)


class OwnerAndAgoTests(Base):
    def test_default_owner_line_and_set_owner(self):
        self.assertRegex(self.page(), r"Plan kept by the assistant &middot; Plan last changed <time")
        self.assertEqual(run_pv(self.dir, "set", "owner", "Asha")[1].strip(), "owner set to Asha")
        self.assertIn("Plan kept by Asha", self.page())

    def test_init_owner_option(self):
        other = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(other))
        run_pv(other, "init", "X", "Y", "--owner", "Ravi")
        self.assertIn("Plan kept by Ravi", (other / "plan.html").read_text())

    def test_owner_line_is_near_top_and_suggestion_wording_kept(self):
        run_pv(self.dir, "decide", "Q?", "--recommended", "A")
        page = self.page()
        self.assertLess(page.index("Plan kept by"), page.index("id='needs-you'"))
        self.assertIn("My suggestion", page)

    def test_ago_text_next_to_switch_and_updates_live(self):
        page = self.page()
        self.assertRegex(page, r"class='owner'>.*class='ago' data-t='[^']+'>Page refreshed ")
        self.assertIn("'.ago'", pvassets.JS)
        self.assertIn("setInterval", pvassets.JS)


class TestPassedLabelTests(Base):
    def test_label_and_inline_command(self):
        run_pv(self.dir, "done", "S1", "--check", "python3 -c \"print('4 passed')\"")
        self.assertRegex(self.page(), r"Test passed:</span> <code>python3 -c")
        self.assertNotIn("Checked:", self.page())


if __name__ == "__main__":
    unittest.main()
