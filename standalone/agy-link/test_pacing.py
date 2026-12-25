import unittest

from pacing import decide

PLENTY = (90, 4)


class DecideTest(unittest.TestCase):
    def mode(self, agy_week, claude_week=None, agy_five=PLENTY, claude_five=PLENTY):
        return decide(agy_week, agy_five, claude_week, claude_five if claude_week else None)[0]

    def test_antigravity_used_up(self):
        self.assertEqual(self.mode((60, 100), (50, 80), agy_five=(2, 3)), "NONE")
        self.assertEqual(self.mode((3, 100), (50, 80)), "NONE")

    def test_expiring_antigravity_takes_everything(self):
        self.assertEqual(self.mode((70, 20), (95, 20)), "ALL")

    def test_claude_low(self):
        self.assertEqual(self.mode((93, 159), (19, 33)), "ALL")
        self.assertEqual(self.mode((93, 159), (80, 100), claude_five=(10, 2)), "ALL")

    def test_antigravity_low_and_reset_far(self):
        self.assertEqual(self.mode((12, 120), (70, 100)), "LARGE")
        self.assertEqual(self.mode((12, 120), (10, 100)), "SIZEABLE")

    def test_pace_balance(self):
        self.assertEqual(self.mode((60, 100), (60, 100)), "ALL")
        self.assertEqual(self.mode((45, 100), (60, 100)), "SIZEABLE")
        self.assertEqual(self.mode((40, 150), (80, 30)), "LARGE")

    def test_claude_unknown(self):
        self.assertEqual(self.mode((80, 120)), "SIZEABLE")


if __name__ == "__main__":
    unittest.main()
