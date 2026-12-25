import unittest

import pvmodel
import support
from pvmodel import PlanError, validate

NOW = support.NOW


class ModelTests(unittest.TestCase):
    def test_ids_auto_increment_across_phases(self):
        plan = support.small_plan()
        self.assertEqual([s["id"] for s in pvmodel.all_steps(plan)], ["S1", "S2", "S3"])
        self.assertEqual(pvmodel.add_phase(plan, "More", NOW), "P3")

    def test_valid_plan_passes(self):
        self.assertEqual(validate(support.small_plan()), [])

    def test_long_text_is_stored_in_full(self):
        plan = support.small_plan()
        pvmodel.add_step(plan, "P1", "x" * 121, [], NOW)
        self.assertEqual(pvmodel.find_step(plan, "S4")["title"], "x" * 121)
        self.assertEqual(pvmodel.new_plan("p", "g" * 121, NOW)["goal"], "g" * 121)
        self.assertEqual(validate(plan), [])

    def test_owner_cap_still_enforced_with_clear_error(self):
        with self.assertRaises(PlanError) as ctx:
            pvmodel.new_plan("p", "g", NOW, owner="o" * 61)
        self.assertIn("limit 60", str(ctx.exception))

    def test_finish_step_keeps_full_did(self):
        plan = support.small_plan()
        pvmodel.finish_step(plan, "S1", {"did": "d" * 241, "checks": []}, {}, NOW)
        self.assertEqual(pvmodel.find_step(plan, "S1")["did"], "d" * 241)
        self.assertEqual(validate(plan), [])

    def test_decision_why_consequences_line_cap(self):
        plan = support.small_plan()
        fields = {"what": "q", "why": "a\nb\nc", "consequences": "d\ne\nf"}
        with self.assertRaises(PlanError):
            pvmodel.add_decision(plan, fields, NOW)

    def test_unknown_references_rejected(self):
        plan = support.small_plan()
        with self.assertRaises(PlanError):
            pvmodel.add_step(plan, "P1", "x", ["S99"], NOW)
        with self.assertRaises(PlanError):
            pvmodel.add_step(plan, "P9", "x", [], NOW)

    def test_validate_flags_bad_status_and_malformed(self):
        plan = support.small_plan()
        plan["phases"][0]["steps"][0]["status"] = "weird"
        self.assertTrue(any("bad status" in e for e in validate(plan)))
        self.assertTrue(validate({"project": 1, "goal": "", "phases": [5], "decisions": [], "log": []}))
        self.assertTrue(validate([]))

    def test_decide_answer_supersede_flow(self):
        plan = support.small_plan()
        d1 = pvmodel.add_decision(plan, {"what": "DB?", "recommended": "A", "step": "S1"}, NOW)
        self.assertEqual(pvmodel.find_decision(plan, d1)["status"], "open")
        self.assertEqual(pvmodel.find_step(plan, "S1")["decisions"], [d1])
        pvmodel.answer_decision(plan, d1, "go with A", NOW)
        self.assertEqual(pvmodel.find_decision(plan, d1)["status"], "answered")
        d2 = pvmodel.add_decision(plan, {"what": "DB again?", "recommended": "B"}, NOW)
        pvmodel.supersede(plan, d1, d2, NOW)
        old = pvmodel.find_decision(plan, d1)
        self.assertEqual((old["status"], old["superseded_by"]), ("superseded", d2))
        self.assertEqual(pvmodel.find_decision(plan, d2)["supersedes"], d1)
        self.assertEqual(validate(plan), [])

    def test_log_is_append_only(self):
        plan = support.small_plan()
        before = list(plan["log"])
        pvmodel.start_step(plan, "S1", NOW)
        self.assertEqual(plan["log"][: len(before)], before)
        self.assertGreater(len(plan["log"]), len(before))


if __name__ == "__main__":
    unittest.main()
