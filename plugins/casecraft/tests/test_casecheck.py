import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "skills" / "casecraft" / "scripts"))
from casecheck import check

PAGES = {1: "Asha Rao must decide by 2027. Revenue was 1,200 and costs 900.\n" + "story " * 200,
         2: "Exhibit 1\nUnits 40\n" + "story " * 200}
INFO = {"pages": 2, "words": 420, "exhibits": {"Exhibit 1": [2]}}
GOOD = """## Core facts
- Revenue was 1,200 (p. 1)
- Margin is 25% (calc: (1200-900)/1200) (p. 1)
| Fact | Page |
|---|---|
| Units 40, Exhibit 1 | p. 2 |
## Coverage
| Part | Use |
|---|---|
| pp. 1-2, Exhibit 1 | used |
"""


def fails(notes):
    return check(notes, INFO, PAGES)[0]


class CheckTest(unittest.TestCase):
    def test_good_notes_pass(self):
        self.assertEqual(fails(GOOD), [])

    def test_invented_number(self):
        self.assertIn("1500 is not", " ".join(fails(GOOD.replace("was 1,200", "was 1,500"))))

    def test_number_cited_to_wrong_page(self):
        self.assertTrue(fails(GOOD.replace("1,200 (p. 1)", "1,200 (p. 2)")))

    def test_wrong_arithmetic_and_invented_input(self):
        self.assertTrue(fails(GOOD.replace("25%", "35%")))
        self.assertTrue(fails(GOOD.replace("(1200-900)/1200", "(1200-777)/1200")))

    def test_two_calcs_deep_brackets_and_reuse(self):
        line = "- Gap 300 (calc: 1200-900) and share 0.25 (calc: (((1200-900))/1200)) (p. 1)\n- The 300 gap again (p. 1)\n"
        self.assertEqual(fails(GOOD.replace("## Core facts\n", "## Core facts\n" + line)), [])

    def test_calc_reuses_results_and_percentages(self):
        pages = {**PAGES, 1: PAGES[1] + " Success is 60%."}
        line = "- Gap 300 (calc: 1200-900) (p. 1)\n- Expected 180 (calc: 300*0.6) (p. 1)\n"
        self.assertEqual(check(GOOD.replace("## Core facts\n", "## Core facts\n" + line), INFO, pages)[0], [])

    def test_short_big_numbers_and_hidden_workings(self):
        notes = GOOD.replace("was 1,200", "was 1.2k") + "## Workings\n| Gap | 1.2k less 900 | 300 <!-- calc: 1200-900 --> |\n"
        self.assertEqual(fails(notes), [])
        self.assertTrue(fails(notes.replace("| 300 <!--", "| 350 <!--")))

    def test_core_fact_without_page(self):
        self.assertTrue(fails(GOOD.replace("1,200 (p. 1)", "1,200")))

    def test_missing_coverage(self):
        out = " ".join(fails(GOOD.replace("| pp. 1-2, Exhibit 1 |", "| p. 1 |")))
        self.assertIn("page 2 is not listed", out)
        self.assertIn("Exhibit 1 is not listed", out)

    def test_too_long(self):
        long_case = {**INFO, "words": 4000}
        bad, warns = check(GOOD + "## Summary\n" + "word " * 2100, long_case, PAGES)
        self.assertNotIn("ceiling", " ".join(bad))
        self.assertIn("ceiling", " ".join(warns))
        self.assertEqual(fails(GOOD + "## Summary\n" + "word " * 300), [])


if __name__ == "__main__":
    unittest.main()
