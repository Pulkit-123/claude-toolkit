"""Tests for reuse_map using real files in a temp folder."""

import tempfile
import unittest
from pathlib import Path

import reuse_map

UTIL = '''"""Date helpers.

More text."""


def parse_date(text, *, strict=False, **opts):
    """Parse a date string.

    Details."""


def _hidden(x):
    """Private."""


class Formatter:
    """Format money values."""
'''


def write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class ReuseMapTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        write(self.root, "pkg/util.py", UTIL)
        write(self.root, "pkg/other.py", "def zeta(a, b):\n    return a\n")

    def run_tool(self, *extra):
        args = reuse_map.build_parser().parse_args([str(self.root), *extra])
        return reuse_map.run(args)

    def test_map_content(self):
        out = self.run_tool()
        self.assertIn("pkg/util.py - Date helpers.", out)
        self.assertIn("def parse_date(text, *, strict, **opts) - Parse a date string.", out)
        self.assertIn("class Formatter - Format money values.", out)
        self.assertNotIn("_hidden", out)
        self.assertLess(out.index("pkg/other.py"), out.index("pkg/util.py"))

    def test_private_flag(self):
        self.assertIn("_hidden", self.run_tool("--private"))

    def test_find_ranking(self):
        out = self.run_tool("--find", "date")
        lines = out.splitlines()
        self.assertTrue(lines[1].startswith("pkg/util.py: def parse_date"))
        self.assertNotIn("zeta", out)
        self.assertIn("No entries match", self.run_tool("--find", "nothingmatches"))

    def test_truncation(self):
        out = self.run_tool("--max-chars", "80")
        self.assertIn("truncated:", out)
        self.assertIn("entries omitted", out)
        self.assertIn("--find", out)

    def test_unparsable(self):
        write(self.root, "broken.py", "def (:\n")
        out = self.run_tool()
        self.assertIn("Unparsable files: broken.py", out)
        self.assertIn("parse_date", out)

    def test_exclusion_and_skips(self):
        write(self.root, "test_x.py", "def in_test(): pass\n")
        write(self.root, ".hidden/h.py", "def in_dot(): pass\n")
        write(self.root, "venv/v.py", "def in_venv(): pass\n")
        write(self.root, "gen/g.py", "def in_gen(): pass\n")
        out = self.run_tool("--exclude", "gen")
        for name in ("in_test", "in_dot", "in_venv", "in_gen"):
            self.assertNotIn(name, out)

    def test_config_exclude(self):
        write(self.root, "reuse-map.toml", 'exclude = ["pkg"]\n')
        self.assertNotIn("parse_date", self.run_tool())


if __name__ == "__main__":
    unittest.main()
