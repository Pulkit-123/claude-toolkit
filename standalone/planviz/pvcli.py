"""Command line interface: parses arguments, calls pure logic, does the I/O."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pvguard
import pvlogic
import pvmodel
from pvhtml import render_html, render_invalid
from pvmodel import PlanError
from pvparser import build_parser
from pvstore import (
    check_exists,
    hash_paths,
    load_plan,
    locked,
    make_zip,
    now_iso,
    read_activity,
    run_check,
    save_plan,
    write_atomic,
)

PULSE_SECONDS = 60


def _do_phase(plan: dict, a: argparse.Namespace, now: str, base: Path) -> str:
    if a.action == "files":
        pvmodel.set_files(plan, a.args[0], a.args[1:], now)
        return f"{a.args[0]} files: {len(a.args) - 1}"
    if len(a.args) != 1:
        raise PlanError('usage: pv phase add "<title>"')
    return f"added {pvmodel.add_phase(plan, a.args[0], now)}"


def _do_step(plan: dict, a: argparse.Namespace, now: str, base: Path) -> str:
    return f"added {pvmodel.add_step(plan, a.phase, a.title, a.depends, now, a.why)}"


def _do_start(plan: dict, a: argparse.Namespace, now: str, base: Path) -> str:
    pvmodel.start_step(plan, a.step, now)
    return f"{a.step} doing"


def _do_done(plan: dict, a: argparse.Namespace, now: str, base: Path) -> str:
    hashes = hash_paths(base, a.touched)
    stamp = {p: h for p, h in hashes.items() if h}
    checks = [run_check(c, base) for c in a.check] + [check_exists(p, base) for p in a.exists]
    fields = {"did": a.did, "result": a.result, "why": a.why, "evidence": a.evidence, "touched": a.touched, "checks": checks}
    pvmodel.finish_step(plan, a.step, fields, stamp, now)
    return f"{a.step} done"


def _do_block(plan: dict, a: argparse.Namespace, now: str, base: Path) -> str:
    pvmodel.set_reason(plan, a.step, "blocked", a.why, now)
    return f"{a.step} blocked"


def _do_skip(plan: dict, a: argparse.Namespace, now: str, base: Path) -> str:
    pvmodel.set_reason(plan, a.step, "skipped", a.why, now)
    return f"{a.step} skipped"


def _do_decide(plan: dict, a: argparse.Namespace, now: str, base: Path) -> str:
    fields = {k: getattr(a, k) for k in ("why", "consequences", "recommended", "default_at", "step", "risk")}
    fields["what"] = a.what
    return f"{pvmodel.add_decision(plan, fields, now)} open"


def _do_answer(plan: dict, a: argparse.Namespace, now: str, base: Path) -> str:
    if a.all_suggested:
        ids = [d["id"] for d in pvlogic.open_decisions(plan) if d.get("risk") == "reversible" and d["recommended"]]
        if not ids:
            raise PlanError("nothing to accept: no open reversible decisions with a suggestion")
        pairs = pvmodel.accept_suggestions(plan, ids, now)
    elif a.went_default and a.decisions:
        pairs = [(i, f"went with my suggestion ({pvmodel.went_default(plan, i, now)})") for i in a.decisions]
    elif a.suggested and a.decisions:
        pairs = pvmodel.accept_suggestions(plan, a.decisions, now)
    elif len(a.decisions) == 2:
        pvmodel.answer_decision(plan, a.decisions[0], a.decisions[1], now)
        pairs = [(a.decisions[0], a.decisions[1])]
    else:
        raise PlanError('usage: pv answer D3 "answer"  |  pv answer --suggested D3 D5  |  pv answer --all-suggested')
    return "; ".join(f"{i} recorded: {text}" for i, text in pairs)


def _do_supersede_step(plan: dict, a: argparse.Namespace, now: str, base: Path) -> str:
    pvmodel.supersede_step(plan, a.step, a.why, a.by, now)
    return f"{a.step} replaced" + (f" by {a.by}" if a.by else "")


def _do_weak(plan: dict, a: argparse.Namespace, now: str, base: Path) -> str:
    pvmodel.add_weak_spot(plan, a.text, now)
    return f"weak spot {len(plan['weak_spots'])} added"


def _do_set(plan: dict, a: argparse.Namespace, now: str, base: Path) -> str:
    pvmodel.set_owner(plan, a.value, now)
    return f"owner set to {a.value}"


def _do_supersede(plan: dict, a: argparse.Namespace, now: str, base: Path) -> str:
    pvmodel.supersede(plan, a.old, a.by, now)
    return f"{a.old} replaced by {a.by}"


MUTATORS = {
    "phase": _do_phase, "step": _do_step, "start": _do_start, "done": _do_done,
    "block": _do_block, "skip": _do_skip, "decide": _do_decide, "answer": _do_answer,
    "supersede": _do_supersede, "supersede-step": _do_supersede_step, "set": _do_set, "weak": _do_weak,
}


def current_hashes(plan: dict, base: Path) -> dict[str, str | None]:
    """Hash every file any done step stamped."""
    paths = [p for s in pvmodel.all_steps(plan) for p in s["stamp"]]
    return hash_paths(base, paths)


def build_html(plan: dict, plan_path: Path, activity: str | None = None, generated: str | None = None) -> Path:
    """Write plan.html next to the plan file (activity_at lives only in the html)."""
    base = plan_path.parent
    stale = pvlogic.stale_steps(plan, current_hashes(plan, base))
    target = base / "plan.html"
    write_atomic(target, render_html(plan, stale, activity, generated or now_iso()))
    return target


def check_report(plan: dict, base: Path, now: str) -> str:
    """Text report of stale steps and overdue decisions."""
    stale = pvlogic.stale_steps(plan, current_hashes(plan, base))
    late = pvlogic.overdue_decisions(plan, now)
    lines = ["plan file valid"]
    lines += [f"STALE {sid}: changed {', '.join(files)}" for sid, files in stale.items()]
    lines += [f"OVERDUE {d['id']} (reversible): time passed; you may go with '{d['recommended']}' and record it" for d in late]
    if not stale and not late:
        lines.append("nothing stale, nothing overdue")
    return "\n".join(lines)


def _guard(plan: dict, before: set[str], allow: str | None, now: str) -> None:
    """Refuse a write that adds key-like text, emails or phone numbers, unless overridden with a reason."""
    new = pvguard.scan(plan) - before
    if not new:
        return
    if allow is None:
        raise PlanError(pvguard.refusal(new))
    if not allow.strip():
        raise PlanError('--allow-sensitive needs a reason, e.g. --allow-sensitive "public sample address"')
    pvmodel.record_override(plan, allow.strip(), now)


def _run_init(a: argparse.Namespace, path: Path, now: str) -> str:
    if path.exists():
        raise PlanError(f"{path} already exists")
    plan = pvmodel.new_plan(a.project, a.goal, now, a.owner)
    _guard(plan, set(), a.allow_sensitive, now)
    with locked(path):
        save_plan(path, plan)
        build_html(plan, path, now)
    return f"created {path}"


def _share(plan: dict, path: Path) -> str:
    found = pvguard.scan(plan)
    if found and not plan.get("overrides"):
        raise PlanError(pvguard.refusal(found))
    build_html(plan, path, read_activity(path.parent / "plan.html"))
    zipped = make_zip(path.parent, ["plan.html", path.name])
    return (
        f"zip at {zipped} (local only, nothing uploaded)\n"
        "Warning: anyone with the zip sees everything in it; check it before sending."
    )


def _load_or_page(path: Path) -> dict:
    """Load the plan; if it cannot be read, replace plan.html with an honest notice and re-raise."""
    try:
        return load_plan(path)
    except PlanError as err:
        reason = str(err).replace(str(path), path.name)
        with locked(path):
            write_atomic(path.parent / "plan.html", render_invalid(reason))
        raise


def _run_readonly(a: argparse.Namespace, plan: dict, path: Path, now: str) -> str:
    if a.cmd == "brief":
        return pvlogic.brief(plan)
    if a.cmd == "check":
        return check_report(plan, path.parent, now)
    if a.cmd == "build":
        return f"built {build_html(plan, path, read_activity(path.parent / 'plan.html'))}"
    return _share(plan, path)


def _run_pulse(path: Path, now: str) -> str:
    """Heartbeat for a hook: record activity time in plan.html only; throttled to once a minute."""
    if not path.exists():
        return ""
    last = read_activity(path.parent / "plan.html")
    if last and 0 <= pvlogic.seconds_between(last, now) < PULSE_SECONDS:
        return ""
    plan = _load_or_page(path)
    with locked(path):
        build_html(plan, path, now)
    return ""


def _mutate(a: argparse.Namespace, path: Path, now: str) -> str:
    with locked(path):
        plan = load_plan(path)
        before = pvguard.scan(plan)
        message = MUTATORS[a.cmd](plan, a, now, path.parent)
        _guard(plan, before, a.allow_sensitive, now)
        save_plan(path, plan)
        build_html(plan, path, now)
    return message


def run(argv: list[str]) -> str:
    """Execute one command and return the line(s) to print."""
    a = build_parser().parse_args(argv)
    path, now = Path(a.file).resolve(), now_iso()
    if a.cmd == "init":
        return _run_init(a, path, now)
    if a.cmd == "pulse":
        return _run_pulse(path, now)
    if a.cmd in MUTATORS:
        return _mutate(a, path, now)
    return _run_readonly(a, _load_or_page(path) if a.cmd == "build" else load_plan(path), path, now)


def main(argv: list[str] | None = None) -> int:
    """Entry point: print the result, report errors on stderr."""
    try:
        text = run(sys.argv[1:] if argv is None else argv)
        if text:
            print(text)
    except PlanError as err:
        print(f"error: {err}", file=sys.stderr)
        return 1
    except OSError as err:
        print(f"error: {err}", file=sys.stderr)
        return 1
    return 0
