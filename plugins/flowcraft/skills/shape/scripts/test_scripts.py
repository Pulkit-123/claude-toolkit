"""python3 -m unittest test_scripts"""

import unittest

from check_journey import has_trouble_branch
from mermaid import nodes


class Diagrams(unittest.TestCase):
    def test_words_containing_no_or_miss_are_not_failures(self):
        src = "flowchart TD\n A([Open]) --> B[Write a note now]\n B --> C[Submit permission]"
        self.assertFalse(has_trouble_branch(src))

    def test_failure_branch_is_found(self):
        src = "flowchart TD\n A --> B[Save]\n B -->|network fails| C[Banner]"
        self.assertTrue(has_trouble_branch(src))

    def test_brackets_inside_a_label_are_kept(self):
        src = 'A["Nothing to export yet (csv)"] -->|no rows (all)| B([Done])'
        self.assertEqual([n[1] for n in nodes(src)], ["Nothing to export yet (csv)", "Done"])


if __name__ == "__main__":
    unittest.main()
