"""Unit tests for cleancheck."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import cleancheck


def _write(base: Path, rel: str, content: str) -> Path:
    """Write a text file under base, creating parent directories."""
    target = base / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return target


def _run_cli(args: list[str]) -> tuple[int, str]:
    """Invoke cleancheck.main and capture stdout + exit code."""
    buf = io.StringIO()
    with redirect_stdout(buf):
        code = cleancheck.main(args)
    return code, buf.getvalue()


class CleancheckTests(unittest.TestCase):
    """End-to-end fixture tests for all cleancheck rules and CLI modes."""

    def test_file_long_and_func_long(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            body = "\n".join("    x += 1" for _ in range(62))
            pad = "\n".join("y = 1" for _ in range(445))
            _write(
                root, "big.py", f"def huge():\n    x = 0\n{body}\n    return x\n{pad}\n"
            )
            code, out = _run_cli([str(root), "--json"])
            self.assertEqual(code, 1)
            data = json.loads(out)
            rules = [f["rule"] for f in data["findings"]]
            self.assertIn("FILE_LONG", rules)
            self.assertIn("FUNC_LONG", rules)

    def test_func_complex(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            lines = ["def branchy(a, b, items):"]
            for idx in range(13):
                lines.append(f"    if a == {idx} and b > 0:")
                lines.append("        return 1")
            lines.append("    return [x for x in items if x > 0]")
            _write(root, "comp.py", "\n".join(lines) + "\n")
            code, out = _run_cli([str(root)])
            self.assertEqual(code, 1)
            self.assertIn("FUNC_COMPLEX", out)

    def test_nest_deep_and_elif_exempt(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(
                root,
                "nest.py",
                (
                    "def ok_elif(x):\n"
                    "    if x == 1:\n        return 1\n"
                    "    elif x == 2:\n        return 2\n"
                    "    elif x == 3:\n        return 3\n"
                    "    elif x == 4:\n        return 4\n"
                    "    elif x == 5:\n        return 5\n"
                    "    return 0\n\n"
                    "def too_deep(a, b, c, d, e):\n"
                    "    if a:\n"
                    "        if b:\n"
                    "            if c:\n"
                    "                if d:\n"
                    "                    if e:\n"
                    "                        return 1\n"
                    "    return 0\n"
                ),
            )
            code, out = _run_cli([str(root), "--json"])
            self.assertEqual(code, 1)
            names = [
                f["name"]
                for f in json.loads(out)["findings"]
                if f["rule"] == "NEST_DEEP"
            ]
            self.assertEqual(names, ["too_deep"])

    def test_args_many(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(
                root,
                "args.py",
                (
                    "class Box:\n"
                    "    def ok(self, a, b, c, d, e, f, g):\n"
                    "        return a + b + c + d + e + f + g\n\n"
                    "def bad(a, b, c, d, e, f, g, h):\n"
                    "    return a + b + c + d + e + f + g + h\n"
                ),
            )
            code, out = _run_cli([str(root), "--json"])
            self.assertEqual(code, 1)
            names = [
                f["name"]
                for f in json.loads(out)["findings"]
                if f["rule"] == "ARGS_MANY"
            ]
            self.assertEqual(names, ["bad"])

    def test_dup_body_across_siblings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fn_a = (
                "def compute_a(items):\n"
                "    total = 0\n"
                "    for val in items:\n"
                "        if val > 0:\n"
                "            total += val\n"
                "        else:\n"
                "            total -= 1\n"
                "    total *= 2\n"
                "    return total\n"
            )
            fn_b = (
                fn_a.replace("compute_a", "compute_b")
                .replace("items", "nums")
                .replace("val", "n")
            )
            _write(root, "proj_a/mod.py", fn_a)
            _write(root, "proj_b/mod.py", fn_b)
            code, out = _run_cli([str(root), "--json"])
            self.assertEqual(code, 1)
            dups = [f for f in json.loads(out)["findings"] if f["rule"] == "DUP_BODY"]
            self.assertEqual(len(dups), 2)

    def test_import_cycle(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root, "pkg/__init__.py", "")
            _write(root, "pkg/a.py", "from . import b\nVAL_A = b.VAL_B\n")
            _write(root, "pkg/b.py", "import pkg.a\nVAL_B = 1\n")
            code, out = _run_cli([str(root), "--json"])
            self.assertEqual(code, 1)
            rules = [f["rule"] for f in json.loads(out)["findings"]]
            self.assertIn("IMPORT_CYCLE", rules)

    def test_layer_break(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(
                root,
                "cleancheck.toml",
                '[layers]\nshared = []\nfeatures = ["shared"]\n',
            )
            _write(root, "shared/__init__.py", "")
            _write(root, "features/__init__.py", "")
            _write(root, "features/ui.py", "X = 1\n")
            _write(root, "shared/util.py", "from features import ui\nY = ui.X\n")
            code, out = _run_cli([str(root), "--json"])
            self.assertEqual(code, 1)
            rules = [f["rule"] for f in json.loads(out)["findings"]]
            self.assertIn("LAYER_BREAK", rules)

    def test_dead_private_and_broad_except(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(
                root,
                "mod.py",
                (
                    "_unused = 1\n"
                    "_imported = 2\n"
                    "_local = 3\n\n"
                    "def run():\n"
                    "    try:\n"
                    "        return _local\n"
                    "    except Exception:\n"
                    "        pass\n"
                    "    try:\n"
                    "        return 1\n"
                    "    except:\n"
                    "        return 0\n"
                ),
            )
            _write(root, "consumer.py", "from mod import _imported\nZ = _imported\n")
            code, out = _run_cli([str(root), "--json"])
            self.assertEqual(code, 1)
            findings = json.loads(out)["findings"]
            dead = [f["name"] for f in findings if f["rule"] == "DEAD_PRIVATE"]
            broad = [f for f in findings if f["rule"] == "BROAD_EXCEPT"]
            self.assertEqual(dead, ["_unused"])
            self.assertEqual(len(broad), 2)

    def test_suppress_baseline_and_exit_codes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root, "app.py", "_dead = 1\n")
            base_file = root / "baseline.json"

            code_write, _ = _run_cli([str(root), "--write-baseline", str(base_file)])
            self.assertEqual(code_write, 0)

            _write(root, "app.py", "# shifted down\n\n_dead = 1\n")
            code_base, _ = _run_cli([str(root), "--baseline", str(base_file)])
            self.assertEqual(code_base, 0)

            _write(root, "app.py", "# cleancheck: ignore DEAD_PRIVATE\n_dead = 1\n")
            code_sup, _ = _run_cli([str(root)])
            self.assertEqual(code_sup, 0)

    def test_per_folder_override_skip_and_js_ts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root, ".git/ignored.py", "_dead = 1\n")
            _write(root, "sub/cleancheck.toml", "func_long = 3\n")
            _write(
                root,
                "sub/short.py",
                "def f():\n    a = 1\n    b = 2\n    return a + b\n",
            )
            ts_body = "\n".join("  x += 1;" for _ in range(5))
            _write(
                root,
                "sub/app.ts",
                f"function bigTs() {{\n  let x = 0;\n{ts_body}\n}}\n",
            )
            code, out = _run_cli([str(root), "--json"])
            self.assertEqual(code, 1)
            findings = json.loads(out)["findings"]
            paths = {f["path"] for f in findings}
            self.assertNotIn(".git/ignored.py", paths)
            self.assertIn("sub/short.py", paths)
            js_msgs = [f["message"] for f in findings if f["path"] == "sub/app.ts"]
            self.assertTrue(any("approximate" in m for m in js_msgs))


if __name__ == "__main__":
    unittest.main()


class BroadExceptBaselineTest(unittest.TestCase):
    """Baseline keys must not depend on line numbers; new findings must still fail."""

    def test_baseline_survives_line_shift_and_new_finding_fails(self):
        import subprocess
        import sys
        import tempfile
        from pathlib import Path

        here = Path(__file__).parent / "cleancheck.py"
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            src = d / "m.py"
            src.write_text(
                "def f():\n    try:\n        x = 1\n    except:\n        pass\n"
            )
            base = d / "base.json"

            def run(*a):
                return subprocess.run(
                    [sys.executable, str(here), str(d), *a],
                    check=False,
                    capture_output=True,
                    text=True,
                )

            run("--write-baseline", str(base))
            src.write_text("# shifted\n\n" + src.read_text())
            self.assertEqual(run("--baseline", str(base)).returncode, 0)
            src.write_text(
                src.read_text()
                + "\ndef g():\n    try:\n        y = 1\n    except:\n        pass\n"
            )
            self.assertEqual(run("--baseline", str(base)).returncode, 1)


class BroadExceptEveryFileTest(unittest.TestCase):
    """A bare except must be found in every scanned file, not only the last one."""

    def test_all_files_checked_and_empty_folder_does_not_crash(self):
        import subprocess
        import sys

        here = Path(__file__).parent / "cleancheck.py"
        bad = "def f():\n    try:\n        x = 1\n    except:\n        pass\n"
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "a.py").write_text(bad)
            (root / "b.py").write_text("x = 1\n")
            done = subprocess.run(
                [sys.executable, str(here), str(root)],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
            self.assertIn("a.py", done.stdout)
        with tempfile.TemporaryDirectory() as d:
            done = subprocess.run(
                [sys.executable, str(here), d], check=False, capture_output=True, text=True
            )
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)


class BugfixRegressionTests(unittest.TestCase):
    """Regression tests for false positives and missed cases."""

    def test_import_cycle_inside_except_handler(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root, "pkg/__init__.py", "")
            _write(
                root,
                "pkg/a.py",
                "try:\n    import missing_fast_mod\nexcept ImportError:\n    from . import b\n",
            )
            _write(root, "pkg/b.py", "from . import a\n")
            code, out = _run_cli([str(root), "--json"])
            self.assertEqual(code, 1)
            rules = [f["rule"] for f in json.loads(out)["findings"]]
            self.assertIn("IMPORT_CYCLE", rules)

    def test_match_case_counts_towards_func_complex(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cases = "\n".join(
                f"        case {i}:\n            return {i}" for i in range(13)
            )
            _write(
                root,
                "matcher.py",
                f"def dispatch(val):\n    match val:\n{cases}\n    return -1\n",
            )
            code, out = _run_cli([str(root), "--json"])
            self.assertEqual(code, 1)
            rules = [f["rule"] for f in json.loads(out)["findings"]]
            self.assertIn("FUNC_COMPLEX", rules)

    def test_starred_dead_private(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(
                root,
                "unpack.py",
                "_head, *_unused_tail = [1, 2, 3]\nPUBLIC = _head\n",
            )
            code, out = _run_cli([str(root), "--json"])
            self.assertEqual(code, 1)
            dead = [
                f["name"]
                for f in json.loads(out)["findings"]
                if f["rule"] == "DEAD_PRIVATE"
            ]
            self.assertEqual(dead, ["_unused_tail"])

    def test_js_ts_block_comment_and_ts_signatures(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root, "cleancheck.toml", "func_long = 4\n")
            pad = "\n".join("const k = 1;" for _ in range(10))
            _write(
                root,
                "app.ts",
                (
                    "function shortWithComment(x: number) {\n"
                    "  /* ignore { brace */\n"
                    "  return x + 1;\n"
                    "}\n"
                    "export function bigGeneric<T>(x: T): T {\n"
                    "  const a = 1;\n  const b = 2;\n  const c = 3;\n  return x;\n"
                    "}\n"
                    "const bigArrow = (x: number): number => {\n"
                    "  const a = 1;\n  const b = 2;\n  const c = 3;\n  return x;\n"
                    "};\n"
                    f"{pad}\n"
                ),
            )
            code, out = _run_cli([str(root), "--json"])
            self.assertEqual(code, 1)
            names = [
                f["name"]
                for f in json.loads(out)["findings"]
                if f["rule"] == "FUNC_LONG"
            ]
            self.assertNotIn("shortWithComment", names)
            self.assertIn("bigGeneric", names)
            self.assertIn("bigArrow", names)

    def test_js_ts_quotes_in_block_comments_and_slash_star_in_string(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root, "cleancheck.toml", "func_long = 4\n")
            _write(
                root,
                "comments.ts",
                (
                    "function shortWithStringMarker() {\n"
                    "  const s = '/*';\n"
                    "  return s;\n"
                    "}\n"
                    "function shortWithQuotedComments() {\n"
                    "  const a = 1;\n"
                    "  return a;\n"
                    '/* "first */ } /* second" */\n'
                    "function bigAfter() {\n"
                    "  const x = 1;\n"
                    "  const y = 2;\n"
                    "  const z = 3;\n"
                    "  return x + y + z;\n"
                    "}\n"
                ),
            )
            code, out = _run_cli([str(root), "--json"])
            self.assertEqual(code, 1)
            names = [
                f["name"]
                for f in json.loads(out)["findings"]
                if f["rule"] == "FUNC_LONG"
            ]
            self.assertEqual(names, ["bigAfter"])
