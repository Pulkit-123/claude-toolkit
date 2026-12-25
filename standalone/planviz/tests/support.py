"""Shared test helpers: path setup and sample-plan builders."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pvmodel

NOW = "2026-12-09T10:00:00+05:30"


def small_plan() -> dict:
    """Two phases, three steps (S3 depends on S1, S2)."""
    plan = pvmodel.new_plan("Shop", "Build the shop", NOW)
    p1 = pvmodel.add_phase(plan, "Setup", NOW)
    p2 = pvmodel.add_phase(plan, "Build", NOW)
    pvmodel.add_step(plan, p1, "Scaffold", [], NOW)
    pvmodel.add_step(plan, p1, "CI", [], NOW)
    pvmodel.add_step(plan, p2, "Checkout", ["S1", "S2"], NOW)
    return plan


def big_plan(steps: int = 50, decisions: int = 10) -> dict:
    """A large plan for size tests."""
    plan = pvmodel.new_plan("Big", "A big project", NOW)
    for i in range(5):
        pid = pvmodel.add_phase(plan, f"Phase {i + 1}", NOW)
        for j in range(steps // 5):
            pvmodel.add_step(plan, pid, f"Step {i}-{j}", [], NOW)
    for i in range(decisions):
        pvmodel.add_decision(plan, {"what": f"Question {i}", "recommended": "A", "risk": "reversible", "default_at": "2027-01-01T00:00:00"}, f"2026-12-0{i % 9 + 1}T10:00:00")
    return plan


def run_pv(folder, *args):
    """Run the CLI against folder/plan.json; return (exit code, stdout, stderr)."""
    import contextlib
    import io

    import pvcli

    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = pvcli.main(["--file", str(folder / "plan.json"), *args])
    return code, out.getvalue(), err.getvalue()
