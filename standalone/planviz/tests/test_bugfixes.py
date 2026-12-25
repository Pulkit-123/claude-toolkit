import tempfile
import unittest
from pathlib import Path

import pvlogic
import pvmodel
import pvstore
import support
from pvmodel import PlanError
from support import NOW, run_pv


class BugfixTests(unittest.TestCase):
    def test_empty_check_command_fails_cleanly(self):
        with tempfile.TemporaryDirectory() as tmp:
            res = pvstore.run_check("   ", Path(tmp))
            self.assertFalse(res["ok"])
            self.assertIn("empty command", res["line"])

    def test_answer_suggested_and_went_default_require_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            run_pv(d, "init", "Shop", "Goal")
            for flag in ("--suggested", "--went-default"):
                code, _, err = run_pv(d, "answer", flag)
                self.assertEqual(code, 1)
                self.assertIn("usage:", err)

    def test_finish_step_does_not_partially_mutate_on_cap_error(self):
        plan = support.small_plan()
        with self.assertRaises(PlanError):
            pvmodel.finish_step(plan, "S1", {"did": "partial", "evidence": ["x" * 201]}, {}, NOW)
        self.assertEqual(pvmodel.find_step(plan, "S1")["did"], "")

    def test_finished_skipped_or_superseded_step_is_not_waiting_on_you(self):
        plan = support.small_plan()
        pvmodel.add_decision(plan, {"what": "Q?", "step": "S1"}, NOW)
        pvmodel.set_reason(plan, "S1", "skipped", "not needed", NOW)
        self.assertEqual(pvlogic.headline(plan, pvmodel.find_step(plan, "S1")), "")
        pvmodel.supersede_step(plan, "S1", "replaced", None, NOW)
        self.assertEqual(pvlogic.headline(plan, pvmodel.find_step(plan, "S1")), "")


if __name__ == "__main__":
    unittest.main()
