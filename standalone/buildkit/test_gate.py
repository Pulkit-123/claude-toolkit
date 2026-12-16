"""Unit tests for gate."""

from __future__ import annotations

import importlib.util
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import dataclass
from pathlib import Path

import gate
from checks import parse_outcome, plan_checks
from config import effective_excludes, find_python_files, has_importlinter_config, load_config
from formatter import format_json, format_text
from models import FAIL, SKIPPED, CheckResult, CheckSpec, GateConfig, RunOutcome


@dataclass
class FakeProbe:
    """Configurable ToolProbe for unit tests."""

    python_exe: str = sys.executable
    modules: frozenset[str] = frozenset({"pytest", "ruff", "vulture", "complexipy"})
    importlinter_cmd: tuple[str, ...] | None = ("lint-imports",)
    tach_cmd: tuple[str, ...] | None = ("tach", "check")
    has_cleancheck: bool = True
    ty_cmd: tuple[str, ...] | None = ("ty",)

    def resolve_complexipy(self):
        return ("complexipy",) if self.has_module("complexipy") else None

    def has_module(self, name: str) -> bool:
        return name in self.modules

    def resolve_importlinter(self) -> tuple[str, ...] | None:
        return self.importlinter_cmd

    def resolve_tach(self) -> tuple[str, ...] | None:
        return self.tach_cmd

    def resolve_ty(self) -> tuple[str, ...] | None:
        return self.ty_cmd

    def cleancheck_exists(self, _script_path: Path) -> bool:
        return self.has_cleancheck

    def probe_venv_pytest(self, _folder: Path) -> tuple[str, bool] | None:
        return None


class TestConfigAndDiscovery(unittest.TestCase):
    """Tests for gate.toml loading and .py file discovery."""

    def test_load_config_defaults_and_toml(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(load_config(root), GateConfig())
            (root / "gate.toml").write_text(
                'exclude = ["dist"]\nhook_full = true\nmin_confidence = 90\nskip = ["vulture"]\n',
                encoding="utf-8",
            )
            cfg = load_config(root)
            self.assertEqual(cfg.exclude, ("dist",))
            self.assertTrue(cfg.hook_full)
            self.assertEqual(cfg.min_confidence, 90)
            self.assertEqual(cfg.skip, ("vulture",))

    def test_find_python_files_excludes_ignored_dirs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for rel in (
                "app/main.py",
                "venv/lib.py",
                "node_modules/pkg.py",
                "_backups/old.py",
                "third_party/ext.py",
                "build/gen.py",
                "custom_skip/x.py",
            ):
                p = root / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text("x = 1\n", encoding="utf-8")
            excludes = effective_excludes(GateConfig(exclude=("custom_skip",)))
            found = find_python_files(root, excludes)
            self.assertEqual([p.relative_to(root).as_posix() for p in found], ["app/main.py"])

    def test_has_importlinter_config(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertFalse(has_importlinter_config(root))
            (root / "pyproject.toml").write_text(
                "[tool.importlinter]\nroot_package = 'app'\n", encoding="utf-8"
            )
            self.assertTrue(has_importlinter_config(root))


class TestChecksAndFormatting(unittest.TestCase):
    """Tests for check planning, outcome parsing, and output formatting."""

    def test_plan_checks_order_and_flags(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "vulture_whitelist.py").write_text("", encoding="utf-8")
            (root / ".cleancheck-baseline.json").write_text("{}", encoding="utf-8")
            (root / ".importlinter").write_text("", encoding="utf-8")
            (root / "tach.toml").write_text("", encoding="utf-8")
            specs = plan_checks(
                root,
                GateConfig(min_confidence=85),
                has_tests=True,
                fix=True,
                hook_mode=False,
                tools=FakeProbe(),
            )
            names = [s.name for s in specs]
            self.assertEqual(
                names,
                [
                    "tests", "ruff", "vulture", "complexipy",
                    "import-linter", "cleancheck", "tach", "ty",
                ],
            )
            self.assertIn("--fix", specs[1].cmd)
            self.assertIn("85", specs[2].cmd)
            self.assertIn(str(root / "vulture_whitelist.py"), specs[2].cmd)
            self.assertIn("--baseline", specs[5].cmd)

    def test_plan_checks_skips_missing_and_configured(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            probe = FakeProbe(modules=frozenset(), has_cleancheck=False)
            specs = plan_checks(
                root,
                GateConfig(skip=("ruff",)),
                has_tests=False,
                fix=False,
                hook_mode=False,
                tools=probe,
            )
            by_name = {s.name: s for s in specs}
            self.assertEqual(by_name["tests"].skip_reason, "no test files found")
            self.assertEqual(by_name["ruff"].skip_reason, "skipped in gate.toml")
            self.assertIn("pip install vulture", by_name["vulture"].skip_reason)
            self.assertIn("missing tool", by_name["cleancheck"].skip_reason)

    def test_parse_outcome_missing_and_failure(self) -> None:
        spec = CheckSpec("ruff", ("python3", "-m", "ruff"), Path("."), "fix: x", "pip install ruff")
        skipped = parse_outcome(spec, RunOutcome(1, stderr="No module named ruff"))
        self.assertEqual(skipped.status, SKIPPED)
        lines = "\n".join(f"err {i}" for i in range(15))
        failed = parse_outcome(spec, RunOutcome(1, stdout=lines))
        self.assertEqual(failed.status, FAIL)
        self.assertEqual(failed.count, 15)
        self.assertEqual(len(failed.findings), 10)

    def test_format_text_under_60_lines_and_json(self) -> None:
        results = [
            CheckResult(
                name=f"chk{i}",
                status=FAIL,
                count=12,
                findings=tuple(f"line {j}" for j in range(12)),
                fix_hint="replace bad call with good call",
            )
            for i in range(5)
        ]
        text = format_text(results)
        self.assertLess(len(text.splitlines()), 60)
        self.assertIn("fix: replace bad call with good call", text)
        raw_json = format_json(Path("."), results, 2)
        parsed = json.loads(raw_json)
        self.assertEqual(parsed["exit_code"], 2)
        self.assertEqual(len(parsed["checks"]), 5)


class TestGateAndHookMode(unittest.TestCase):
    """Tests for gate execution, exit codes, and --hook mode."""

    def test_exit_codes_pass_skip_and_fail(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app.py").write_text("x = 1\n", encoding="utf-8")
            _, code_ok, _ = gate.run_gate(
                root,
                tools=FakeProbe(),
                exec_fn=lambda _c, _d, _t: RunOutcome(0),
            )
            self.assertEqual(code_ok, 0)

            def fail_ruff(cmd: tuple[str, ...], _d: Path, _t: float | None) -> RunOutcome:
                if "ruff" in cmd:
                    return RunOutcome(1, stdout="app.py:1:1: F401 unused")
                return RunOutcome(0)

            _, code_fail, _ = gate.run_gate(root, tools=FakeProbe(), exec_fn=fail_ruff)
            self.assertEqual(code_fail, 2)

    def test_ty_findings_are_advisory_and_do_not_block(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app.py").write_text("x = 1\n", encoding="utf-8")

            def ty_complains(cmd: tuple[str, ...], _d: Path, _t: float | None) -> RunOutcome:
                if cmd[0] == "ty":
                    return RunOutcome(1, stdout="app.py:1:5 error[invalid-assignment] bad type")
                return RunOutcome(0)

            results, code, _ = gate.run_gate(root, tools=FakeProbe(), exec_fn=ty_complains)
            by_name = {r.name: r for r in results}
            self.assertEqual(by_name["ty"].status, "ADVISORY")
            self.assertEqual(by_name["ty"].count, 1)
            self.assertEqual(code, 0)
            text = format_text(results)
            self.assertIn("advisory: does not block", text)
            self.assertIn("invalid-assignment", text)

    def test_ty_missing_is_skipped(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            specs = plan_checks(
                Path(tmp), GateConfig(), has_tests=False, fix=False,
                hook_mode=False, tools=FakeProbe(ty_cmd=None),
            )
            ty_spec = next(s for s in specs if s.name == "ty")
            self.assertIn("uv tool install ty", ty_spec.skip_reason)

    def test_hook_stop_hook_active_and_no_py_files(self) -> None:
        called = False

        def boom(_c: tuple[str, ...], _d: Path, _t: float | None) -> RunOutcome:
            nonlocal called
            called = True
            return RunOutcome(1)

        code = gate.run_hook_mode(json.dumps({"stop_hook_active": True}), exec_fn=boom)
        self.assertEqual(code, 0)
        self.assertFalse(called)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "venv").mkdir()
            (root / "venv" / "a.py").write_text("x = 1\n", encoding="utf-8")
            stderr = io.StringIO()
            with redirect_stderr(stderr):
                code2 = gate.run_hook_mode(json.dumps({"cwd": str(root)}), exec_fn=boom)
            self.assertEqual(code2, 0)
            self.assertEqual(stderr.getvalue(), "")
            self.assertFalse(called)

    def test_hook_fast_path_vs_hook_full(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app.py").write_text("x = 1\n", encoding="utf-8")
            (root / "test_app.py").write_text("def test_ok(): pass\n", encoding="utf-8")
            seen: list[tuple[str, ...]] = []

            def rec(cmd: tuple[str, ...], _d: Path, _t: float | None) -> RunOutcome:
                seen.append(cmd)
                return RunOutcome(0)

            gate.run_hook_mode(json.dumps({"cwd": str(root)}), tools=FakeProbe(), exec_fn=rec)
            joined = " ".join(" ".join(c) for c in seen)
            self.assertIn("ruff", joined)
            self.assertNotIn("pytest", joined)
            self.assertNotIn("vulture", joined)
            self.assertNotIn("complexipy", joined)

            seen.clear()
            (root / "gate.toml").write_text("hook_full = true\n", encoding="utf-8")
            gate.run_hook_mode(json.dumps({"cwd": str(root)}), tools=FakeProbe(), exec_fn=rec)
            joined_full = " ".join(" ".join(c) for c in seen)
            self.assertIn("pytest", joined_full)
            self.assertIn("vulture", joined_full)
            self.assertIn("complexipy", joined_full)

    def test_hook_timeout_error_and_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app.py").write_text("x = 1\n", encoding="utf-8")
            self.assertEqual(gate.run_hook_mode("{bad json"), 0)

            code_to = gate.run_hook_mode(
                json.dumps({"cwd": str(root)}),
                tools=FakeProbe(),
                exec_fn=lambda _c, _d, _t: RunOutcome(124, timed_out=True),
            )
            self.assertEqual(code_to, 0)

            stderr = io.StringIO()
            with redirect_stderr(stderr):
                code_fail = gate.run_hook_mode(
                    json.dumps({"cwd": str(root)}),
                    tools=FakeProbe(),
                    exec_fn=lambda _c, _d, _t: RunOutcome(1, stdout="app.py:1: bad"),
                )
            self.assertEqual(code_fail, 2)
            self.assertIn("FAIL", stderr.getvalue())
            self.assertIn("fix:", stderr.getvalue())

    @unittest.skipUnless(importlib.util.find_spec("ruff") is not None, "ruff not installed")
    def test_smoke_real_ruff(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "clean.py").write_text("VALUE = 42\n", encoding="utf-8")
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                code = gate.main([str(root), "--json"])
            self.assertIn(code, (0, 2))
            data = json.loads(stdout.getvalue())
            names = [c["name"] for c in data["checks"]]
            self.assertIn("ruff", names)


def _have(*modules: str) -> bool:
    return all(importlib.util.find_spec(m) is not None for m in modules)


def _run_gate(folder: Path) -> tuple[int, dict]:
    """Run the real gate on folder and return (exit code, parsed --json output)."""
    out = io.StringIO()
    with redirect_stdout(out):
        code = gate.main([str(folder), "--json"])
    return code, json.loads(out.getvalue())


def _status(data: dict, name: str) -> str:
    return next(c["status"] for c in data["checks"] if c["name"] == name)


@unittest.skipUnless(_have("ruff"), "ruff not installed")
class GateBaselineRealToolsTest(unittest.TestCase):
    """Baseline and exclude behaviour with the real ruff, vulture, complexipy and cleancheck."""

    def _folder(self, tmp: str) -> Path:
        folder = Path(tmp)
        (folder / "gate.toml").write_text('skip = ["tests"]\n', encoding="utf-8")
        (folder / "old.py").write_text("import os\n\nVALUE = 1\n", encoding="utf-8")
        return folder

    def test_init_then_pass_then_new_violation_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = self._folder(tmp)
            self.assertEqual(_run_gate(folder)[0], 2)
            with redirect_stdout(io.StringIO()):
                self.assertEqual(gate.main([str(folder), "--init"]), 0)
            baseline = json.loads((folder / ".gate-baseline.json").read_text(encoding="utf-8"))
            self.assertIn("ruff", {e["check"] for e in baseline["findings"]})
            code, data = _run_gate(folder)
            self.assertEqual((code, _status(data, "ruff")), (0, "PASS"))
            # fewer findings than baselined still passes
            (folder / "old.py").write_text("VALUE = 1\n", encoding="utf-8")
            self.assertEqual(_run_gate(folder)[0], 0)
            # a new violation in new code fails; the old one stays suppressed
            (folder / "old.py").write_text("import os\n\nVALUE = 1\n", encoding="utf-8")
            (folder / "new.py").write_text("import sys\n", encoding="utf-8")
            code, data = _run_gate(folder)
            self.assertEqual((code, _status(data, "ruff")), (2, "FAIL"))
            ruff = next(c for c in data["checks"] if c["name"] == "ruff")
            self.assertEqual(ruff["count"], 1)
            # same rule and message again in the old file is also new (ordinal 1)
            (folder / "new.py").unlink()
            (folder / "old.py").write_text("import os\nimport os\n", encoding="utf-8")
            self.assertEqual(_run_gate(folder)[0], 2)

    def test_hook_honours_baseline(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = self._folder(tmp)
            payload = json.dumps({"cwd": str(folder)})
            with redirect_stderr(io.StringIO()):
                self.assertEqual(gate.run_hook_mode(payload), 2)
            with redirect_stdout(io.StringIO()):
                gate.main([str(folder), "--init"])
            self.assertEqual(gate.run_hook_mode(payload), 0)
            (folder / "new.py").write_text("import sys\n", encoding="utf-8")
            with redirect_stderr(io.StringIO()):
                self.assertEqual(gate.run_hook_mode(payload), 2)

    def test_init_refuses_overwrite_without_force(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = self._folder(tmp)
            with redirect_stdout(io.StringIO()):
                self.assertEqual(gate.main([str(folder), "--init"]), 0)
                self.assertEqual(gate.main([str(folder), "--init", "--force"]), 0)
            with redirect_stderr(io.StringIO()) as err:
                self.assertEqual(gate.main([str(folder), "--init"]), 2)
            self.assertIn("--force", err.getvalue())

    @unittest.skipUnless(_have("vulture"), "vulture not installed")
    def test_vulture_baseline(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = self._folder(tmp)
            (folder / "gate.toml").write_text('skip = ["tests", "ruff"]\n', encoding="utf-8")
            self.assertEqual(_status(_run_gate(folder)[1], "vulture"), "FAIL")
            with redirect_stdout(io.StringIO()):
                gate.main([str(folder), "--init"])
            self.assertEqual(_status(_run_gate(folder)[1], "vulture"), "PASS")
            (folder / "new.py").write_text("import json\n", encoding="utf-8")
            self.assertEqual(_status(_run_gate(folder)[1], "vulture"), "FAIL")

    def test_gate_toml_exclude_reaches_cleancheck(self) -> None:
        bad = "def f():\n    try:\n        pass\n    except:\n        pass\n"
        with tempfile.TemporaryDirectory() as tmp:
            folder = self._folder(tmp)
            # cleancheck only inspects the last scanned file for bare except (its own
            # bug), so the bad file lives in gen/, scanned after the clean a.py.
            (folder / "old.py").rename(folder / "a.py")
            (folder / "gen").mkdir()
            (folder / "gen" / "m.py").write_text(bad, encoding="utf-8")
            self.assertEqual(_status(_run_gate(folder)[1], "cleancheck"), "FAIL")
            (folder / "gate.toml").write_text(
                'skip = ["tests", "ruff"]\nexclude = ["gen"]\n', encoding="utf-8"
            )
            self.assertEqual(_status(_run_gate(folder)[1], "cleancheck"), "PASS")


class CleancheckConfigTest(unittest.TestCase):
    def test_merge_keeps_own_settings_and_adds_excludes(self) -> None:
        import tomllib

        from cleancheck_cfg import merged_cleancheck_toml

        own = 'exclude = ["a"]\n[thresholds]\nmax_function_lines = 30\n[layers]\nx = ["y"]\n'
        data = tomllib.loads(merged_cleancheck_toml(own, ("gen", "a")))
        self.assertEqual(data["exclude"], ["a", "gen"])
        self.assertEqual(data["thresholds"], {"max_function_lines": 30})
        self.assertEqual(data["layers"], {"x": ["y"]})


if __name__ == "__main__":
    unittest.main()


class ProjectImportErrorTest(unittest.TestCase):
    """A project's own missing module must be a FAIL, not a skipped tool."""

    def test_project_module_error_is_fail(self):
        from pathlib import Path

        from checks import parse_outcome
        from models import FAIL, CheckSpec, RunOutcome

        spec = CheckSpec(
            name="tests", cmd=("python3", "-m", "pytest", "."), cwd=Path("."), fix_hint="x"
        )
        out = RunOutcome(returncode=1, stderr="ModuleNotFoundError: No module named 'requests'")
        self.assertEqual(parse_outcome(spec, out).status, FAIL)


class InitBaselineEndToEndTest(unittest.TestCase):
    """--init must work with the real cleancheck, not only with fakes."""

    def test_init_writes_baseline_file(self):
        import tempfile
        from pathlib import Path

        import gate

        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "m.py").write_text(
                "def f():\n    try:\n        pass\n    except:\n        pass\n"
            )
            self.assertEqual(gate.init_baseline(folder), 0)
            self.assertTrue((folder / ".cleancheck-baseline.json").is_file())


class TestThirdPartyExcluded(unittest.TestCase):
    """Cloned third-party tools are never linted: every check gets the exclusion."""

    def test_third_party_folder_reaches_every_tool(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            specs = plan_checks(
                Path(tmp), GateConfig(), has_tests=False, fix=False,
                hook_mode=False, tools=FakeProbe(),
            )
            by_name = {s.name: " ".join(s.cmd) for s in specs}
            self.assertIn("--extend-exclude third-party", by_name["ruff"])
            self.assertIn("*/third-party/*", by_name["vulture"])
            self.assertIn("--exclude **/third-party/**", by_name["complexipy"])
            self.assertIn("--exclude **/third-party/", by_name["ty"])

    def test_third_party_python_files_not_discovered(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "third-party" / "clone").mkdir(parents=True)
            (root / "third-party" / "clone" / "x.py").write_text("x=1\n", encoding="utf-8")
            (root / "mine.py").write_text("x = 1\n", encoding="utf-8")
            found = find_python_files(root, effective_excludes(GateConfig()))
            self.assertEqual([p.name for p in found], ["mine.py"])
