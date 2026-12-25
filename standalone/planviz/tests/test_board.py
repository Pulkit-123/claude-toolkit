import os
import re
import shutil
import subprocess
import unittest

import pvassets
import pvhtml
import pvmodel
import support
from support import NOW


def full_plan() -> dict:
    plan = support.small_plan()
    pvmodel.add_step(plan, "P2", "Stuck one", [], NOW)
    pvmodel.add_step(plan, "P2", "Skipped <one>", [], NOW)
    pvmodel.finish_step(plan, "S1", {"did": "built it", "evidence": ["pytest: 3 passed"], "checks": []}, {"f": "h"}, NOW)
    pvmodel.start_step(plan, "S2", NOW)
    pvmodel.set_reason(plan, "S4", "blocked", "waiting on provider", NOW)
    pvmodel.set_reason(plan, "S5", "skipped", "not needed", NOW)
    pvmodel.add_decision(plan, {"what": "Soft?", "recommended": "A", "risk": "reversible"}, "2026-12-01T10:00:00")
    pvmodel.add_decision(plan, {"what": "Hard?", "recommended": "B"}, "2026-12-02T10:00:00")
    return plan


def columns(page: str) -> dict[str, str]:
    board = page.split("id='board'")[1]
    parts = re.split(r"<section class='col[^']*'><h3>", board)[1:]
    return {p.split("<")[0].rsplit(" (", 1)[0]: p for p in parts}


class BoardTests(unittest.TestCase):
    def setUp(self):
        self.page = pvhtml.render_html(full_plan(), {"S1": ["f"]})

    def test_toggle_is_links_not_form_controls(self):
        self.assertIn("data-view='flow'", self.page)
        self.assertIn("data-view='board'", self.page)
        self.assertNotRegex(self.page, r"<(input|button|form|textarea|select)")
        self.assertLess(self.page.index("data-view='flow'"), self.page.index("id='flow'"))

    def test_column_order_and_membership(self):
        cols = columns(self.page)
        self.assertEqual(list(cols), ["To do", "Doing", "Blocked", "Done"])
        self.assertIn("Checkout", cols["To do"])
        self.assertIn("CI", cols["Doing"])
        self.assertIn("Stuck one", cols["Blocked"])
        self.assertIn("waiting on provider", cols["Blocked"])
        self.assertIn("Scaffold", cols["Done"])
        self.assertNotIn("Skipped", cols["Blocked"] + cols["To do"] + cols["Doing"])

    def test_needs_you_is_a_top_section_irreversible_first_and_absent_when_none(self):
        need = self.page.split("id='needs-you'")[1].split("</section>")[0]
        self.assertLess(need.index("Hard?"), need.index("Soft?"))
        self.assertLess(self.page.index("id='needs-you'"), self.page.index("id='flow'"))
        self.assertNotIn("id='needs-you'", pvhtml.render_html(support.small_plan(), {}))
        self.assertNotIn("Needs you", self.page.split("id='board'")[1])

    def test_skipped_is_collapsed_note_under_done(self):
        done = columns(self.page)["Done"]
        self.assertRegex(done, r"<details class='skipped' data-k='b-skipped'><summary>Skipped \(1\)</summary>")
        self.assertIn("Skipped &lt;one&gt;", done)
        self.assertNotIn("Skipped <one>", self.page)

    def test_card_has_stage_tag_details_and_badges(self):
        done = columns(self.page)["Done"]
        self.assertIn("Stage 1: Setup", done)
        self.assertIn("How we checked", done)
        self.assertIn("Reported, not checked", done)
        self.assertIn("class='flag'", done)
        self.assertIn("class='tag'", done)
        self.assertIn("data-k='b-S1'", done)

    def test_css_and_js_support_the_switch(self):
        css = pvassets.CSS
        self.assertIn("body.view-board #flow", css)
        self.assertRegex(css, r"#board\{display:none\}")
        self.assertIn("minmax(", css)
        self.assertIn("view-board", pvassets.JS)
        self.assertIn("document.body", pvassets.JS)


@unittest.skipUnless(shutil.which("node"), "node not installed")
class BoardJsTests(unittest.TestCase):
    DRIVER = """
const store={}; const ls={getItem:k=>(k in store?store[k]:null),setItem:(k,v)=>{store[k]=v},removeItem:k=>{delete store[k]}};
const box={children:[],hidden:true,getAttribute:()=>'[]',appendChild(){},style:{}};
const links=['flow','board'].map(v=>({v,className:'',getAttribute:()=>v,addEventListener(e,f){this.f=f}}));
const doc={body:{className:''},querySelectorAll:s=>s==='[data-view]'?links:[],getElementById:()=>box,createElement:()=>({appendChild(){},addEventListener(){},style:{}})};
const win={localStorage:ls,scrollTo(){}};
const run=()=>new Function('window','document','location','setTimeout','Date','JSON',process.env.PV_JS)(win,doc,{pathname:'/x'},()=>0,Date,JSON);
run(); const first=doc.body.className;
links[1].f({preventDefault(){}}); const second=doc.body.className; const saved=Object.values(store).includes('board');
run(); const third=doc.body.className;
console.log([first,second,saved,third].join('|'));
"""

    def test_toggle_switches_and_is_remembered(self):
        js = re.search(r"<script>(.*)</script>", pvhtml.render_html(support.small_plan(), {}), re.DOTALL).group(1)
        done = subprocess.run(["node", "-e", self.DRIVER], env=dict(os.environ, PV_JS=js), capture_output=True, text=True, timeout=20, check=False)
        self.assertEqual(done.stdout.strip(), "|view-board|true|view-board", done.stderr)


if __name__ == "__main__":
    unittest.main()
