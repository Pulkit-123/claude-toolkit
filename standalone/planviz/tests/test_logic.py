import unittest

import pvlogic
import pvmodel
import support

NOW = support.NOW


class LogicTests(unittest.TestCase):
    def test_next_up_respects_depends(self):
        plan = support.small_plan()
        self.assertEqual(pvlogic.next_up(plan)["id"], "S1")
        pvmodel.finish_step(plan, "S1", {}, {}, NOW)
        self.assertEqual(pvlogic.next_up(plan)["id"], "S2")
        pvmodel.finish_step(plan, "S2", {}, {}, NOW)
        self.assertEqual(pvlogic.next_up(plan)["id"], "S3")

    def test_next_up_skips_step_with_unmet_depends(self):
        plan = support.small_plan()
        pvmodel.finish_step(plan, "S2", {}, {}, NOW)
        self.assertEqual(pvlogic.next_up(plan)["id"], "S1")

    def test_next_up_none_when_all_blocked_or_done(self):
        plan = support.small_plan()
        for sid in ("S1", "S2", "S3"):
            pvmodel.finish_step(plan, sid, {}, {}, NOW)
        self.assertIsNone(pvlogic.next_up(plan))

    def test_current_phase_and_progress(self):
        plan = support.small_plan()
        pvmodel.finish_step(plan, "S1", {}, {}, NOW)
        pvmodel.finish_step(plan, "S2", {}, {}, NOW)
        self.assertEqual(pvlogic.current_phase(plan)[0], 2)
        self.assertEqual(pvlogic.progress(plan), (2, 3))

    def test_brief_shows_only_open_decisions_and_is_short(self):
        plan = support.big_plan(50, 10)
        pvmodel.answer_decision(plan, "D1", "ok", NOW)
        text = pvlogic.brief(plan)
        self.assertLess(len(text.splitlines()), 40)
        self.assertNotIn("D1:", text)
        self.assertIn("D2:", text)
        self.assertIn("NEXT UP: S1", text)
        self.assertIn("[default: A]", text)

    def test_brief_oldest_first(self):
        plan = support.big_plan(50, 3)
        text = pvlogic.brief(plan)
        self.assertLess(text.index("D1:"), text.index("D2:"))

    def test_brief_bounded_even_with_many_decisions(self):
        text = pvlogic.brief(support.big_plan(50, 40))
        self.assertLess(len(text.splitlines()), 40)

    def test_stale_detection(self):
        plan = support.small_plan()
        pvmodel.finish_step(plan, "S1", {"touched": ["a.py", "b.py"]}, {"a.py": "h1", "b.py": "h2"}, NOW)
        self.assertEqual(pvlogic.stale_steps(plan, {"a.py": "h1", "b.py": "h2"}), {})
        self.assertEqual(pvlogic.stale_steps(plan, {"a.py": "h1", "b.py": "changed"}), {"S1": ["b.py"]})
        self.assertEqual(pvlogic.stale_steps(plan, {"a.py": "h1"}), {"S1": ["b.py"]})

    def test_overdue_decisions(self):
        plan = support.small_plan()
        pvmodel.add_decision(plan, {"what": "q", "risk": "reversible", "default_at": "2026-12-01T00:00:00+05:30"}, NOW)
        pvmodel.add_decision(plan, {"what": "r", "risk": "reversible", "default_at": "2027-01-01T00:00:00+05:30"}, NOW)
        late = pvlogic.overdue_decisions(plan, NOW)
        self.assertEqual([d["id"] for d in late], ["D1"])


if __name__ == "__main__":
    unittest.main()
