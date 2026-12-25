import json
import tempfile
import unittest
from pathlib import Path

import pvassets
import pvhtml
import pvmodel
import support
from pvmodel import PlanError
from support import NOW, run_pv


class ModelTests(unittest.TestCase):
    def test_why_is_stored_kept_on_done_and_capped(self):
        plan = support.small_plan()
        pvmodel.add_step(plan, "P1", "With why", [], NOW, why="because")
        step = pvmodel.find_step(plan, "S4")
        self.assertEqual(step["why"], "because")
        pvmodel.finish_step(plan, "S4", {"did": "d", "result": "r", "checks": []}, {}, NOW)
        self.assertEqual(step["why"], "because")
        pvmodel.add_step(plan, "P1", "Long", [], NOW, why="x" * (pvmodel.TEXT_CAP + 1))
        self.assertEqual(pvmodel.find_step(plan, "S5")["why"], "x" * (pvmodel.TEXT_CAP + 1))
        self.assertEqual(pvmodel.validate(plan), [])

    def test_files_and_weak_spots(self):
        plan = support.small_plan()
        pvmodel.set_files(plan, "P1", ["a.xlsx", "b.py"], NOW)
        pvmodel.add_weak_spot(plan, "Small sample", NOW)
        self.assertEqual(plan["phases"][0]["files"], ["a.xlsx", "b.py"])
        self.assertEqual(plan["weak_spots"], ["Small sample"])
        self.assertEqual(pvmodel.validate(plan), [])
        with self.assertRaises(PlanError):
            pvmodel.set_files(plan, "P9", ["a"], NOW)


class TableRenderTests(unittest.TestCase):
    def plan(self):
        plan = support.small_plan()
        pvmodel.add_step(plan, "P1", "<Merge>", [], NOW, why="why & how")
        pvmodel.finish_step(plan, "S4", {"did": "joined", "result": "100 rows", "checks": []}, {}, NOW)
        pvmodel.supersede_step(plan, "S2", "old", None, NOW)
        pvmodel.set_files(plan, "P1", ["data.csv"], NOW)
        pvmodel.add_weak_spot(plan, "One <source>", NOW)
        return plan

    def test_table_per_stage_collapsed_with_four_columns(self):
        page = pvhtml.render_html(self.plan(), {})
        block = page.split("data-k='t-P1'")[1].split("</table>")[0]
        for head in ("#", "Step", "Reasoning", "Finding / output"):
            self.assertIn(f"<th>{head}</th>", block)
        self.assertNotIn("data-k='t-P1' open", page)
        self.assertIn("why &amp; how", block)
        self.assertIn("&lt;Merge&gt;", block)
        self.assertIn("joined", block)
        self.assertIn("data.csv", page.split("data-k='t-P1'")[1].split("</details>")[0])

    def test_finished_rows_first_and_replaced_left_out(self):
        block = pvhtml.render_html(self.plan(), {}).split("data-k='t-P1'")[1].split("</table>")[0]
        self.assertNotIn(">CI<", block)
        self.assertLess(block.index("Merge"), block.index("Scaffold"))
        self.assertIn("<td data-l='#'>1</td>", block)

    def test_weak_spots_near_end_and_escaped(self):
        page = pvhtml.render_html(self.plan(), {})
        self.assertIn("Weak spots (1)", page)
        self.assertIn("One &lt;source&gt;", page)
        self.assertGreater(page.index("Weak spots"), page.index("id='board'"))
        self.assertNotIn("Weak spots", pvhtml.render_html(support.small_plan(), {}))

    def test_stacks_on_narrow_screens(self):
        css = pvassets.CSS
        self.assertIn("@media(max-width:600px)", css)
        self.assertIn("content:attr(data-l)", css)
        self.assertIn("table-layout:fixed", css)


class TableCliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)
        run_pv(self.dir, "init", "P", "G")
        run_pv(self.dir, "phase", "add", "Q1")

    def data(self):
        return json.loads((self.dir / "plan.json").read_text())

    def test_why_files_and_weak_commands(self):
        for args in (("step", "add", "P1", "A", "--why", "w1"), ("done", "S1", "--did", "d", "--why", "w2"),
                     ("phase", "files", "P1", "a.csv", "b.py"), ("weak", "thin data")):
            code, out, err = run_pv(self.dir, *args)
            self.assertEqual((code, err, len(out.strip().splitlines())), (0, "", 1), args)
        self.assertEqual(self.data()["phases"][0]["steps"][0]["why"], "w2")
        self.assertEqual(self.data()["phases"][0]["files"], ["a.csv", "b.py"])
        self.assertEqual(self.data()["weak_spots"], ["thin data"])

    def test_guard_applies_to_why_and_weak_spots(self):
        for args in (("step", "add", "P1", "A", "--why", "ask a@b.com"), ("weak", "call a@b.com")):
            self.assertEqual(run_pv(self.dir, *args)[0], 1, args)


class AmberMeansStaleTests(unittest.TestCase):
    def test_added_later_alone_is_not_flagged(self):
        plan = support.small_plan()
        pvmodel.start_step(plan, "S1", NOW)
        pvmodel.add_step(plan, "P1", "Recorded afterwards", [], "2026-12-10T10:00:00+05:30")
        page = pvhtml.render_html(plan, {})
        self.assertNotIn("class='flag'", page)
        self.assertIn("class='later'>added later", page)
        pvmodel.finish_step(plan, "S4", {"checks": []}, {"f": "h"}, NOW)
        self.assertIn("class='flag'", pvhtml.render_html(plan, {"S4": ["f"]}))


if __name__ == "__main__":
    unittest.main()
