"""Pure plan model: creation, validation and mutation of the plan dict (no I/O)."""

from __future__ import annotations

from datetime import datetime

STEP_STATUSES = ("todo", "doing", "done", "blocked", "skipped", "superseded")
DEFAULT_OWNER = "the assistant"
DECISION_STATUSES = ("open", "answered", "superseded")
RISKS = ("reversible", "irreversible")
SHORT_CAP = 120
TEXT_CAP = 240
EVIDENCE_CAP = 200
REASON_LINES_CAP = 5


class PlanError(ValueError):
    """Raised when a change or a plan file breaks the rules."""


def check_cap(label: str, text: str, cap: int = SHORT_CAP) -> str:
    """Return text unchanged if within the cap, else raise a clear error."""
    if len(text) > cap:
        raise PlanError(f"{label} is {len(text)} chars, limit {cap}: shorten it")
    return text


def check_iso(text: str | None) -> None:
    """Reject a time that is not ISO 8601."""
    if text:
        try:
            datetime.fromisoformat(text)
        except ValueError:
            raise PlanError(f"{text!r} is not an ISO time like 2026-12-10T18:00") from None


def new_plan(project: str, goal: str, now: str, owner: str | None = None) -> dict:
    """Create an empty plan."""
    check_cap("goal", goal)
    return {
        "project": project,
        "goal": goal,
        "owner": check_cap("owner", owner or DEFAULT_OWNER, 60),
        "updated": now,
        "phases": [],
        "decisions": [],
        "log": [],
    }


def all_steps(plan: dict) -> list[dict]:
    """Every step in plan order."""
    return [s for p in plan["phases"] for s in p["steps"]]


def _next_id(prefix: str, existing: list[dict]) -> str:
    numbers = [int(i["id"][len(prefix):]) for i in existing if i["id"][len(prefix):].isdigit()]
    return f"{prefix}{max(numbers, default=0) + 1}"


def find_step(plan: dict, step_id: str) -> dict:
    """Look up a step by id."""
    for step in all_steps(plan):
        if step["id"] == step_id:
            return step
    raise PlanError(f"no step {step_id}")


def find_decision(plan: dict, decision_id: str) -> dict:
    """Look up a decision by id."""
    for decision in plan["decisions"]:
        if decision["id"] == decision_id:
            return decision
    raise PlanError(f"no decision {decision_id}")


def log_line(plan: dict, text: str, now: str) -> None:
    """Append one plain-language line to the append-only log (shortened, never rejected)."""
    short = text if len(text) <= SHORT_CAP else text[: SHORT_CAP - 1] + "\u2026"
    plan["log"].append({"t": now, "text": short})
    plan["updated"] = now


def _begin_work(plan: dict, now: str) -> None:
    """Remember when real work first started; later additions are shown as 'added later'."""
    plan.setdefault("started_at", now)


def add_phase(plan: dict, title: str, now: str) -> str:
    """Add a phase and return its id."""
    check_cap("phase title", title)
    phase_id = _next_id("P", plan["phases"])
    plan["phases"].append({"id": phase_id, "title": title, "steps": []})
    log_line(plan, f"New stage: {title}", now)
    return phase_id


def add_step(plan: dict, phase_id: str, title: str, depends: list[str], now: str, why: str = "") -> str:
    """Add a todo step to a phase and return its id."""
    check_cap("step title", title)
    check_cap("why", why, TEXT_CAP)
    phase = next((p for p in plan["phases"] if p["id"] == phase_id), None)
    if phase is None:
        raise PlanError(f"no phase {phase_id}")
    for dep in depends:
        find_step(plan, dep)
    step_id = _next_id("S", all_steps(plan))
    phase["steps"].append(
        {
            "id": step_id,
            "title": title,
            "status": "todo",
            "did": "",
            "why": why,
            "result": "",
            "evidence": [],
            "touched": [],
            "stamp": {},
            "depends": list(depends),
            "decisions": [],
            "checks": [],
            "updated": now,
            "added_at": now,
        }
    )
    log_line(plan, f"New step: {title}", now)
    return step_id


def start_step(plan: dict, step_id: str, now: str) -> None:
    """Mark a step as doing."""
    step = find_step(plan, step_id)
    step["status"], step["updated"] = "doing", now
    _begin_work(plan, now)
    log_line(plan, f"Started: {step['title']}", now)


def finish_step(
    plan: dict, step_id: str, fields: dict, stamp: dict[str, str], now: str
) -> None:
    """Mark a step done with its did/result/evidence/touched and hash stamp."""
    step = find_step(plan, step_id)
    failed = [c for c in fields.get("checks", []) if not c["ok"]]
    if failed:
        raise PlanError(f"{step_id} not done: check failed ({failed[0]['what']}): {failed[0]['line']}")
    did = check_cap("did", fields.get("did", ""), TEXT_CAP)
    result = check_cap("result", fields.get("result", ""), TEXT_CAP)
    why = check_cap("why", fields.get("why") or step.get("why", ""), TEXT_CAP)
    evidence = [check_cap("evidence", e, EVIDENCE_CAP) for e in fields.get("evidence", [])]
    step["did"], step["result"], step["why"], step["evidence"] = did, result, why, evidence
    step["touched"] = list(fields.get("touched", []))
    step["checks"] = list(fields.get("checks", []))
    for check in step["checks"]:
        log_line(plan, f"Check passed: {check['what']}", now)
    step["stamp"] = dict(stamp)
    step["status"], step["updated"] = "done", now
    _begin_work(plan, now)
    log_line(plan, f"Finished: {step['title']}", now)


def set_reason(plan: dict, step_id: str, status: str, why: str, now: str) -> None:
    """Mark a step blocked or skipped with a short reason kept in `result`."""
    step = find_step(plan, step_id)
    step["result"] = check_cap("reason", why)
    step["status"], step["updated"] = status, now
    _begin_work(plan, now)
    log_line(plan, f"{'Blocked' if status == 'blocked' else 'Skipped'}: {step['title']} ({why})", now)


def supersede_step(plan: dict, step_id: str, why: str, by: str | None, now: str) -> None:
    """Mark a step Replaced because its requirement changed (not its files)."""
    step = find_step(plan, step_id)
    if by:
        find_step(plan, by)
    step["result"] = check_cap("reason", why)
    step["superseded_by"] = by
    step["status"], step["updated"] = "superseded", now
    log_line(plan, f"Replaced: {step['title']} ({why})", now)


def set_files(plan: dict, phase_id: str, files: list[str], now: str) -> None:
    """Record the files used in one stage."""
    phase = next((p for p in plan["phases"] if p["id"] == phase_id), None)
    if phase is None:
        raise PlanError(f"no phase {phase_id}")
    phase["files"] = [check_cap("file", f, EVIDENCE_CAP) for f in files]
    plan["updated"] = now


def add_weak_spot(plan: dict, text: str, now: str) -> None:
    """Add one weak spot to the plan-level list."""
    plan.setdefault("weak_spots", []).append(check_cap("weak spot", text, TEXT_CAP))
    plan["updated"] = now


def set_owner(plan: dict, owner: str, now: str) -> None:
    """Set who keeps the plan (shown at the top of the page)."""
    plan["owner"] = check_cap("owner", owner, 60)
    plan["updated"] = now


def add_decision(plan: dict, fields: dict, now: str) -> str:
    """Create an OPEN decision and return its id."""
    what = check_cap("what", fields["what"])
    why, cons = fields.get("why", ""), fields.get("consequences", "")
    lines = len((why + "\n" + cons).strip().splitlines())
    if lines > REASON_LINES_CAP:
        raise PlanError(f"why + consequences is {lines} lines, limit {REASON_LINES_CAP}")
    step_id = fields.get("step")
    if step_id:
        find_step(plan, step_id)
    check_iso(fields.get("default_at"))
    risk = fields.get("risk", "irreversible")
    if risk not in RISKS:
        raise PlanError(f"risk must be one of {', '.join(RISKS)}")
    if fields.get("default_at") and risk != "reversible":
        raise PlanError("default time is only allowed for reversible decisions (--risk reversible)")
    decision_id = _next_id("D", plan["decisions"])
    plan["decisions"].append(
        {
            "id": decision_id,
            "what": what,
            "why": why,
            "consequences": cons,
            "status": "open",
            "risk": risk,
            "recommended": fields.get("recommended", ""),
            "default_at": fields.get("default_at"),
            "answer": "",
            "step": step_id,
            "superseded_by": None,
            "created": now,
            "answered_at": None,
        }
    )
    if step_id:
        find_step(plan, step_id)["decisions"].append(decision_id)
    log_line(plan, f"New question: {decision_id} {what}", now)
    return decision_id


def answer_decision(plan: dict, decision_id: str, answer: str, now: str) -> None:
    """Record the user's answer."""
    decision = find_decision(plan, decision_id)
    decision["answer"] = check_cap("answer", answer)
    decision["status"] = "answered"
    decision["source"] = "user"
    decision["answered_at"] = now
    log_line(plan, f"You answered {decision_id}: {answer}", now)


def went_default(plan: dict, decision_id: str, now: str) -> str:
    """Record that I went with my suggestion on a reversible, still-open decision."""
    decision = find_decision(plan, decision_id)
    if decision.get("risk") != "reversible":
        raise PlanError(f"{decision_id} is irreversible: only the user can decide it")
    if decision["status"] != "open" or not decision["recommended"]:
        raise PlanError(f"{decision_id} is not open or has no suggestion")
    decision["answer"] = decision["recommended"]
    decision["status"] = "answered"
    decision["source"] = "default"
    decision["answered_at"] = now
    log_line(plan, f"Went with my suggestion on {decision_id}: {decision['answer']}", now)
    return decision["answer"]


def record_override(plan: dict, reason: str, now: str) -> None:
    """Remember that the sensitive-text check was skipped, and why (shown on the page)."""
    plan.setdefault("overrides", []).append({"t": now, "reason": check_cap("reason", reason)})
    log_line(plan, "Sensitive-text check was skipped on purpose", now)


def accept_suggestions(plan: dict, ids: list[str], now: str) -> list[tuple[str, str]]:
    """Record the suggestion as the answer for each listed decision; return (id, answer) pairs."""
    pairs = []
    for decision_id in ids:
        decision = find_decision(plan, decision_id)
        if not decision["recommended"]:
            raise PlanError(f"{decision_id} has no suggestion to accept")
        answer_decision(plan, decision_id, decision["recommended"], now)
        pairs.append((decision_id, decision["recommended"]))
    return pairs


def supersede(plan: dict, old_id: str, new_id: str, now: str) -> None:
    """Mark old decision superseded by new and link both ways."""
    old, new = find_decision(plan, old_id), find_decision(plan, new_id)
    old["status"] = "superseded"
    old["superseded_by"] = new_id
    new["supersedes"] = old_id
    log_line(plan, f"Changed: {old_id} replaced by {new_id}", now)


def _validate_step(step: dict, known: set[str], decision_ids: set[str]) -> list[str]:
    sid = step.get("id", "?")
    errors = []
    if step.get("status") not in STEP_STATUSES:
        errors.append(f"{sid}: bad status {step.get('status')!r}")
    for key, cap in (("title", SHORT_CAP), ("did", TEXT_CAP), ("result", TEXT_CAP), ("why", TEXT_CAP)):
        if len(str(step.get(key, ""))) > cap:
            errors.append(f"{sid}: {key} over {cap} chars")
    if step.get("superseded_by") and step["superseded_by"] not in known:
        errors.append(f"{sid}: unknown superseded_by {step['superseded_by']}")
    errors += [f"{sid}: unknown dependency {d}" for d in step.get("depends", []) if d not in known]
    errors += [f"{sid}: unknown decision {d}" for d in step.get("decisions", []) if d not in decision_ids]
    return errors


def _validate_decision(dec: dict, step_ids: set[str], dec_ids: set[str]) -> list[str]:
    did = dec.get("id", "?")
    errors = []
    if dec.get("status") not in DECISION_STATUSES:
        errors.append(f"{did}: bad status {dec.get('status')!r}")
    if len(str(dec.get("what", ""))) > SHORT_CAP:
        errors.append(f"{did}: what over {SHORT_CAP} chars")
    text = f"{dec.get('why', '')}\n{dec.get('consequences', '')}".strip()
    if len(text.splitlines()) > REASON_LINES_CAP:
        errors.append(f"{did}: why + consequences over {REASON_LINES_CAP} lines")
    if dec.get("risk", "irreversible") not in RISKS:
        errors.append(f"{did}: bad risk")
    if dec.get("default_at") and dec.get("risk", "irreversible") != "reversible":
        errors.append(f"{did}: default time on an irreversible decision")
    if dec.get("step") and dec["step"] not in step_ids:
        errors.append(f"{did}: unknown step {dec['step']}")
    if dec.get("superseded_by") and dec["superseded_by"] not in dec_ids:
        errors.append(f"{did}: unknown superseded_by {dec['superseded_by']}")
    return errors


def validate(plan: object) -> list[str]:
    """Return a list of problems; empty means the plan is valid."""
    if not isinstance(plan, dict):
        return ["plan is not an object"]
    try:
        return _validate_plan(plan)
    except (KeyError, TypeError, AttributeError):
        return ["plan structure is malformed (wrong or missing fields)"]


def _validate_plan(plan: dict) -> list[str]:
    errors = [f"missing key {k}" for k in ("project", "goal", "phases", "decisions", "log") if k not in plan]
    if errors:
        return errors
    if len(str(plan["goal"])) > SHORT_CAP:
        errors.append(f"goal over {SHORT_CAP} chars")
    steps = all_steps(plan)
    step_ids = {s["id"] for s in steps}
    dec_ids = {d["id"] for d in plan["decisions"]}
    if len(step_ids) != len(steps) or len(dec_ids) != len(plan["decisions"]):
        errors.append("duplicate ids")
    for step in steps:
        errors += _validate_step(step, step_ids, dec_ids)
    for dec in plan["decisions"]:
        errors += _validate_decision(dec, step_ids, dec_ids)
    return errors
