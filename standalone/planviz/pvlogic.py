"""Pure plan logic: progress, next-up, brief text and staleness (no I/O)."""

from __future__ import annotations

from datetime import datetime

from pvmodel import all_steps

OPEN_STATES = ("todo", "doing", "blocked")


FINISHED = ("done", "skipped", "superseded")


def live_steps(plan: dict) -> list[dict]:
    """Steps that count toward progress (Replaced steps are left out)."""
    return [s for s in all_steps(plan) if s["status"] != "superseded"]


def progress(plan: dict) -> tuple[int, int]:
    """Return (finished steps, total steps); skipped counts as finished, Replaced steps are excluded."""
    steps = live_steps(plan)
    return sum(1 for s in steps if s["status"] in ("done", "skipped")), len(steps)


def next_up(plan: dict) -> dict | None:
    """First doing step, else first todo step whose dependencies are all done."""
    steps = all_steps(plan)
    finished = {s["id"] for s in steps if s["status"] in FINISHED}
    for step in steps:
        if step["status"] == "doing":
            return step
    for step in steps:
        if step["status"] == "todo" and all(d in finished for d in step["depends"]):
            return step
    return None


def headline(plan: dict, step: dict) -> str:
    """The only three headline answers for a step: Done, Blocked, Waiting on you (or nothing)."""
    if step["status"] == "blocked":
        return "Blocked"
    if step["status"] == "done":
        return "Done"
    if step["status"] in ("skipped", "superseded"):
        return ""
    waiting = {d["id"] for d in open_decisions(plan)}
    return "Waiting on you" if any(d in waiting for d in step["decisions"]) else ""


def counts(plan: dict) -> dict[str, int]:
    """How many steps are done, skipped and still planned (todo, doing, stuck)."""
    steps = live_steps(plan)
    done = sum(1 for s in steps if s["status"] == "done")
    skipped = sum(1 for s in steps if s["status"] == "skipped")
    return {"done": done, "skipped": skipped, "planned": len(steps) - done - skipped, "total": len(steps)}


def added_later(plan: dict, step: dict) -> bool:
    """True when the step was added after real work had started."""
    started = plan.get("started_at")
    return bool(started and step.get("added_at") and moment(step["added_at"]) > moment(started))


def pending_questions(plan: dict) -> list[dict]:
    """Open decisions for the Needs-you box: irreversible first, then oldest first."""
    return sorted(open_decisions(plan), key=lambda d: (d.get("risk", "irreversible") == "reversible", d["created"]))


def story(plan: dict) -> str:
    """One plain sentence: what is happening now and whether anything needs the user."""
    step = next_up(plan)
    now = f"Right now: {step['title']}." if step else "Right now: nothing is in progress."
    waiting = len(pending_questions(plan))
    if not waiting:
        return f"{now} Nothing needs you."
    return f"{now} {'1 question needs' if waiting == 1 else f'{waiting} questions need'} you."


def headline_counts(plan: dict) -> dict[str, int]:
    """The three headline numbers: steps done, questions waiting on the user, steps blocked."""
    blocked = sum(1 for s in all_steps(plan) if s["status"] == "blocked")
    return {"done": counts(plan)["done"], "waiting": len(pending_questions(plan)), "blocked": blocked}


def phase_done(phase: dict) -> bool:
    """A phase with steps is finished when none remain open."""
    return bool(phase["steps"]) and all(s["status"] in FINISHED for s in phase["steps"])


def current_phase(plan: dict) -> tuple[int, dict | None]:
    """Return (1-based index, phase) of the first unfinished phase."""
    for index, phase in enumerate(plan["phases"], start=1):
        if not phase_done(phase):
            return index, phase
    last = len(plan["phases"])
    return last, (plan["phases"][-1] if last else None)


def open_decisions(plan: dict) -> list[dict]:
    """Open decisions, oldest first."""
    found = [d for d in plan["decisions"] if d["status"] == "open"]
    return sorted(found, key=lambda d: d["created"])


def stale_steps(plan: dict, current: dict[str, str | None]) -> dict[str, list[str]]:
    """Map step id to touched paths whose hash differs from the stamp.

    `current` maps path to its hash now (None when the file is missing).
    """
    result: dict[str, list[str]] = {}
    for step in all_steps(plan):
        if step["status"] != "done":
            continue
        changed = [p for p, h in step["stamp"].items() if current.get(p) != h]
        if changed:
            result[step["id"]] = changed
    return result


def moment(text: str) -> datetime:
    """Parse ISO time; a time without zone is taken as local."""
    return datetime.fromisoformat(text).astimezone()


STALE_AFTER_SECONDS = 15 * 60


def seconds_between(earlier: str, later: str) -> float:
    """Seconds from the earlier ISO time to the later one."""
    return (moment(later) - moment(earlier)).total_seconds()


def page_is_behind(plan: dict, activity_at: str | None) -> bool:
    """True when work was seen more than 15 minutes after the plan was last updated."""
    return bool(activity_at) and seconds_between(plan["updated"], activity_at) > STALE_AFTER_SECONDS


def overdue_decisions(plan: dict, now: str) -> list[dict]:
    """Open decisions whose default_at has passed."""
    return [
        d for d in open_decisions(plan)
        if d.get("risk") == "reversible" and d.get("default_at") and moment(d["default_at"]) <= moment(now)
    ]


def _decision_line(dec: dict) -> str:
    line = f"  {dec['id']}: {dec['what']} [default: {dec['recommended'] or 'none'}] {dec.get('risk', 'irreversible')}"
    if dec.get("default_at"):
        line += f" (proceeds {dec['default_at']})"
    return line


def brief(plan: dict) -> str:
    """Compact session-start text: current phase, next step, open decisions only."""
    done, total = progress(plan)
    index, phase = current_phase(plan)
    lines = [f"{plan['project']}: {plan['goal']}", f"Progress {done}/{total} steps"]
    if phase:
        lines.append(f"Phase {index} of {len(plan['phases'])}: {phase['title']}")
    step = next_up(plan)
    if step:
        verb = "In progress" if step["status"] == "doing" else "NEXT UP"
        lines.append(f"{verb}: {step['id']} {step['title']}")
    else:
        lines.append("NEXT UP: nothing ready (all done or blocked)")
    blocked = [s for s in all_steps(plan) if s["status"] == "blocked"]
    lines += [f"Blocked: {s['id']} {s['title']} ({s['result']})" for s in blocked[:3]]
    decisions = open_decisions(plan)
    if decisions:
        lines.append(f"Open decisions ({len(decisions)}), oldest first:")
        lines += [_decision_line(d) for d in decisions[:12]]
        if len(decisions) > 12:
            lines.append(f"  ... and {len(decisions) - 12} more")
    return "\n".join(lines[:39])
