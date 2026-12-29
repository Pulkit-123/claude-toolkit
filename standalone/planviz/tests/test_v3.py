import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

import pvassets
import pvcli
import pvhtml
import pvmodel
import support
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

    def json_text(self):
        return (self.dir / "plan.json").read_text()


class PulseTests(Base):
    def test_banner_only_when_gap_over_15_minutes(self):
        plan = support.small_plan()
        late = pvhtml.render_html(plan, {}, "2026-12-09T10:20:00+05:30")
        self.assertIn("Not updated since", late)
        self.assertIn("Work may be ahead of this page.", late)
        self.assertNotIn("Not updated since", pvhtml.render_html(plan, {}, "2026-12-09T10:10:00+05:30"))
        self.assertNotIn("Not updated since", pvhtml.render_html(plan, {}))

    def test_pulse_without_plan_does_nothing(self):
        empty = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, empty)
        self.assertEqual(run_pv(empty, "pulse")[0], 0)
        self.assertEqual(list(empty.iterdir()), [])

    def test_pulse_changes_html_only_and_is_throttled(self):
        before = self.json_text()
        run_pv(self.dir, "pulse")
        self.assertEqual(self.json_text(), before)
        self.assertRegex(self.page(), r"name='pv-activity' content='[^']+'")
        first = self.page()
        run_pv(self.dir, "pulse")
        self.assertEqual(self.page(), first)
        old = re.sub(r"(name='pv-activity' content=')[^']+", r"\g<1>2020-01-01T00:00:00+00:00", first)
        (self.dir / "plan.html").write_text(old)
        run_pv(self.dir, "pulse")
        self.assertNotIn("2020-01-01", self.page())
        self.assertEqual(self.json_text(), before)

    def test_pulse_shows_banner_when_plan_is_old(self):
        with mock.patch("pvcli.now_iso", return_value="2099-01-01T10:00:00+05:30"):
            run_pv(self.dir, "pulse")
        self.assertIn("Not updated since", self.page())


class CheckSafetyTests(Base):
    def test_empty_test_runs_do_not_count_as_pass(self):
        for text in ("0 passed", "no tests ran", "collected 0 items", "Ran 0 tests", "NO TESTS RAN"):
            code, _, err = run_pv(self.dir, "done", "S1", "--check", f"python3 -c \"print('{text}')\"")
            self.assertEqual(code, 1, text)
            self.assertTrue(err.strip())
        self.assertEqual(run_pv(self.dir, "done", "S1", "--check", "python3 -c \"print('10 passed')\"")[0], 0)

    def test_command_shown_in_code_and_logged(self):
        run_pv(self.dir, "done", "S1", "--check", "python3 -c \"print('4 passed')\"")
        self.assertIn("<code>python3 -c", self.page())
        self.assertTrue(any("Check passed" in e["text"] for e in json.loads(self.json_text())["log"]))

    def test_exists_outside_folder_fails(self):
        self.assertEqual(run_pv(self.dir, "done", "S1", "--exists", "../outside.txt")[0], 1)


class SensitiveOverrideTests(Base):
    def test_reason_required_and_shown(self):
        self.assertEqual(run_pv(self.dir, "--allow-sensitive", "", "step", "add", "P1", "mail a@b.com")[0], 1)
        self.assertEqual(run_pv(self.dir, "--allow-sensitive", "public sample address", "step", "add", "P1", "mail a@b.com")[0], 0)
        self.assertIn("1 safety check skipped on purpose, details", self.page())
        self.assertIn("Reason: public sample address.", self.page())
        self.assertNotIn("<div class='banner'>One safety", self.page())
        self.assertIn("overrides", self.json_text())

    def test_share_proceeds_while_override_exists(self):
        run_pv(self.dir, "--allow-sensitive", "why", "step", "add", "P1", "mail a@b.com")
        self.assertEqual(run_pv(self.dir, "share")[0], 0)


class WentDefaultTests(Base):
    def test_went_default_flow(self):
        run_pv(self.dir, "decide", "Q?", "--recommended", "Email only", "--risk", "reversible", "--default-at", "2026-12-14T18:00")
        code, out, _ = run_pv(self.dir, "answer", "--went-default", "D1")
        self.assertEqual((code, len(out.strip().splitlines())), (0, 1))
        data = json.loads(self.json_text())["decisions"][0]
        self.assertEqual((data["status"], data["source"], data["answer"]), ("answered", "default", "Email only"))
        self.assertRegex(self.page(), r"Went with my suggestion on <time[^>]*>[^<]+</time>\. Change it\?")
        self.assertTrue(any("Went with my suggestion" in e["text"] for e in json.loads(self.json_text())["log"]))

    def test_irreversible_cannot_go_default(self):
        run_pv(self.dir, "decide", "Q?", "--recommended", "A")
        code, _, err = run_pv(self.dir, "answer", "--went-default", "D1")
        self.assertEqual(code, 1)
        self.assertIn("reversible", err)


@unittest.skipUnless(shutil.which("node"), "node not installed")
class SinceFallbackTests(unittest.TestCase):
    DRIVER = """
const js = process.env.PV_JS; let kids = [];
function el(tag){return {tag, children:[], hidden:true, style:{}, options:[], appendChild(c){this.children.push(c);return c},
  setAttribute(){}, addEventListener(){}, getAttribute(){return JSON.stringify([{t:new Date(Date.now()-3600e3).toISOString(),text:'Finished: X'}])}}}
const box = el('div'); const window = {}; let doc = {querySelectorAll:()=>[], getElementById:()=>box, createElement:el};
Object.defineProperty(window,'localStorage',{get(){throw new Error('SecurityError')}});
new Function('window','document','location','setTimeout','Date','JSON', js)(window, doc, {pathname:'/x', reload(){}}, ()=>0, Date, JSON);
const flat = n => [n.tag, ...n.children.flatMap(flat)]; const tags = flat(box);
console.log(box.hidden===false && tags.includes('select') ? 'fallback ok' : 'bad '+tags+' '+box.hidden);
"""

    def test_blocked_storage_does_not_throw_and_offers_range(self):
        match = re.search(r"<script>(.*)</script>", pvhtml.render_html(support.small_plan(), {}), re.DOTALL)
        env = dict(os.environ, PV_JS=match.group(1))
        done = subprocess.run(["node", "-e", self.DRIVER], env=env, capture_output=True, text=True, timeout=20, check=False)
        self.assertEqual(done.stdout.strip(), "fallback ok", done.stderr)


class PhoneLayoutTests(unittest.TestCase):
    def plan(self):
        plan = support.small_plan()
        pvmodel.finish_step(plan, "S1", {"checks": []}, {"f": "h"}, NOW)
        pvmodel.add_step(plan, "P2", "Later", [], "2026-12-10T10:00:00+05:30")
        return plan

    def test_step_rows_and_tags_in_body_with_flag(self):
        page = pvhtml.render_html(self.plan(), {"S1": ["f"]})
        item = page.split("data-k='S1'")[1].split("</details>")[0]
        summary, body = item.split("</summary>")
        self.assertIn("class='r1'", summary)
        self.assertIn("class='r2'", summary)
        self.assertIn("class='flag'", summary)
        self.assertNotIn("class='tag'", summary)
        self.assertIn("class='tag'", body)
        self.assertRegex(summary, r"<small class='id'>S1</small></span>$")

    def test_stage_header_marks_on_own_line(self):
        page = pvhtml.render_html(self.plan(), {"S1": ["f"]})
        head = page.split("<ol class='flow'>")[0].split("<details class='phase'")[1]
        self.assertIn("1 of 2 done", head)
        self.assertRegex(head, r"</span><span class='marks'><span class='mark warn'>")
        self.assertIn("overflow-wrap", pvassets.CSS)
        self.assertIn("min-width:0", pvassets.CSS)

    def test_shapes_and_bigger_open_stage(self):
        css = pvassets.CSS
        for needle in ("st-done .dot", "st-doing .dot", "st-blocked .dot", "st-skipped .dot", "dashed", "\\00d7", ".phase[open]>summary"):
            self.assertIn(needle, css)

    def test_contrast_meets_4_5(self):
        css = pvassets.CSS
        light = dict(re.findall(r"--([\w-]+):(#[0-9a-fA-F]{6})", css.split("@media")[0]))
        dark = dict(re.findall(r"--([\w-]+):(#[0-9a-fA-F]{6})", css.split("@media")[1].split("*{box-sizing")[0]))
        pairs = [("fg", "bg"), ("muted", "bg"), ("muted", "card"), ("done-text", "bg"), ("done-text", "card"),
                 ("blocked", "bg"), ("blocked", "card"), ("need", "needbg"), ("on-warn", "warn"), ("on-bad", "blocked"), ("fg", "card")]
        for name, palette in (("light", light), ("dark", dark)):
            for fg, bg in pairs:
                self.assertGreaterEqual(contrast(palette[fg], palette[bg]), 4.5, f"{name} {fg} on {bg}")

    def test_reported_not_checked_is_amber_outlined_not_muted(self):
        plan = self.plan()
        pvmodel.finish_step(plan, "S2", {"evidence": ["pytest: 3 passed"], "checks": []}, {}, NOW)
        page = pvhtml.render_html(plan, {})
        self.assertIn("class='pill rep'>Reported, not checked", page)
        rule = re.search(r"\.pill\.rep\{([^}]*)\}", pvassets.CSS).group(1)
        self.assertIn("var(--warn)", rule)
        self.assertNotIn("muted", rule)

    def test_page_order(self):
        plan = self.plan()
        pvmodel.add_decision(plan, {"what": "Q?", "recommended": "A", "risk": "reversible"}, NOW)
        pvmodel.answer_decision(plan, "D1", "A", NOW)
        pvmodel.add_decision(plan, {"what": "R?", "recommended": "A"}, NOW)
        page = pvhtml.render_html(plan, {}, "2026-12-09T11:00:00+05:30")
        order = ["<h1>", "class='owner'", "class='heads'", "class='story'", "stale-banner", "id='needs-you'", "class='decided'", "class='views'", "<details class='phase'", "id='since'"]
        positions = [page.index(x) for x in order]
        self.assertEqual(positions, sorted(positions))

    def test_replaced_by_wording(self):
        plan = support.small_plan()
        a = pvmodel.add_decision(plan, {"what": "o"}, NOW)
        b = pvmodel.add_decision(plan, {"what": "n"}, NOW)
        pvmodel.supersede(plan, a, b, NOW)
        page = pvhtml.render_html(plan, {})
        self.assertIn("Replaced by D2", page)
        self.assertNotIn("Changed (replaced", page)


class QuietFailureTests(Base):
    def test_parallel_writers_do_not_interleave(self):
        errors = []

        def add(i):
            try:
                pvcli.run(["--file", str(self.dir / "plan.json"), "step", "add", "P1", f"Step {i}"])
            except Exception as err:  # noqa: BLE001 - collect thread errors to assert empty
                errors.append(err)

        threads = [threading.Thread(target=add, args=(i,)) for i in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(errors, [])
        steps = json.loads(self.json_text())["phases"][0]["steps"]
        self.assertEqual(len(steps), 9)
        self.assertEqual(len({s["id"] for s in steps}), 9)
        self.assertTrue((self.dir / "plan.json.lock").exists())

    def test_invalid_plan_makes_honest_page(self):
        (self.dir / "plan.json").write_text("{broken")
        code, out, err = run_pv(self.dir, "build")
        self.assertEqual(code, 1)
        self.assertEqual(len((out + err).strip().splitlines()), 1)
        self.assertIn("The plan file is invalid:", self.page())
        self.assertIn("The page is not showing old data.", self.page())
        self.assertNotIn("Scaffold", self.page())

    def test_missing_plan_build_page(self):
        (self.dir / "plan.json").unlink()
        self.assertEqual(run_pv(self.dir, "build")[0], 1)
        self.assertIn("The plan file is invalid:", self.page())


def luminance(hex_color: str) -> float:
    rgb = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(a: str, b: str) -> float:
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


if __name__ == "__main__":
    unittest.main()
