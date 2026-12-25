"""Render the stages and step nodes (the vertical flow) as HTML (pure)."""

from __future__ import annotations

from pvlogic import added_later, headline, phase_done
from pvmodel import SHORT_CAP, TEXT_CAP, find_decision
from pvtable import render_step_table
from pvtext import WORDS, clipped, esc, full_details, shown, time_tag

STALE_TEXT = "Changed since finished, worth re-checking"


def _note(dec: dict) -> str:
    """One scoped sentence per card: the rule for hard-to-undo choices, or this card's own deadline."""
    if dec.get("risk", "irreversible") == "irreversible":
        return "Hard-to-undo choices wait for your answer."
    if dec.get("default_at"):
        return (
            f"If you don't answer by {time_tag(dec['default_at'])} I'll go with my suggestion; "
            "you can change it later."
        )
    return ""


def need_item(dec: dict) -> str:
    rec = esc(dec["recommended"] or "none")
    text = _note(dec)
    note = f"<div class='muted'>{text}</div>" if text else ""
    return (
        f"<li>{shown(dec['what'], SHORT_CAP)} <small class='id'>{esc(dec['id'])}</small>"
        f"<div>My suggestion: <b>{rec}</b></div>{note}</li>"
    )


def _chips(values: list[str]) -> str:
    return "".join(f"<span class='chip'>{esc(v)}</span>" for v in values)


def _checks_html(step: dict) -> str:
    rows = "".join(
        f"<p class='chk ok'><span class='pill ok'>Test passed:</span> <code>{esc(c['what'])}</code> {esc(c['line'])}</p>"
        for c in step.get("checks", [])
    )
    if step["evidence"]:
        rows += f"<p class='chk'><span class='pill rep'>Reported, not checked</span> {_chips(step['evidence'])}</p>"
    return f"<p><b>How we checked</b></p>{rows}" if rows else ""


def _step_body(plan: dict, step: dict) -> str:
    parts = [f"<p><b>Status</b> {WORDS[step['status']]}</p>"]
    if step["did"]:
        parts.append(f"<div><b>Did</b> {shown(step['did'], TEXT_CAP)}</div>")
    if step["result"] and step["status"] not in ("blocked", "superseded"):
        parts.append(f"<div><b>Result</b> {shown(step['result'], TEXT_CAP)}</div>")
    parts.append(_checks_html(step))
    for dec_id in step["decisions"]:
        dec = find_decision(plan, dec_id)
        parts.append(f"<div><b>Question</b> {shown(dec['what'], SHORT_CAP)} <small class='id'>{esc(dec_id)}</small> ({esc(dec['status'])})</div>")
    return "".join(parts) or "<p class='muted'>Nothing recorded yet.</p>"


def _tags(plan: dict, step: dict, stale: dict[str, list[str]]) -> str:
    tags = ""
    if step["id"] in stale:
        tags += f"<span class='tag' title='changed: {esc(', '.join(stale[step['id']]))}'>{STALE_TEXT}</span>"
    if added_later(plan, step):
        tags += "<span class='later'>added later</span>"
    return f"<p class='tags'>{tags}</p>" if tags else ""


def replaced_note(step: dict) -> str:
    """Quiet grey note for a Replaced step (requirement changed)."""
    if step["status"] != "superseded":
        return ""
    by = f" by {esc(step['superseded_by'])}" if step.get("superseded_by") else ""
    why = f": {shown(step['result'], TEXT_CAP)}" if step["result"] else ""
    return f"<span class='replaced'>Replaced{by}{why}</span>"


def _rows(plan: dict, step: dict, flag: str) -> str:
    word = headline(plan, step)
    word_html = f"<span class='word'>{word}</span>" if word else ""
    row1 = f"<span class='r1'><span class='title'>{shown(step['title'], SHORT_CAP)}</span>{word_html}{flag}</span>"
    when = f"<span class='when'>updated {time_tag(step['updated'])}</span>" if step.get("updated") else ""
    after = f"<span class='after'>after {esc(', '.join(step['depends']))}</span>" if step["depends"] else ""
    row2 = f"<span class='r2'>{when}{after}{replaced_note(step)}<small class='id'>{esc(step['id'])}</small></span>"
    why = ""
    if step["status"] == "blocked" and step["result"]:
        why = f"<span class='r3 why'>{shown(step['result'], TEXT_CAP)}</span>"
    return row1 + row2 + why


def step_details(plan: dict, step: dict, stale: dict[str, list[str]]) -> tuple[str, str]:
    """(attention flag, expanded content) for a step, shared by the Flow and Board views."""
    return _flag(step, stale), f"{_tags(plan, step, stale)}{_step_body(plan, step)}"


def _flag(step: dict, stale: dict[str, list[str]]) -> str:
    """The amber mark means one thing only: files changed since the step was finished."""
    if step["id"] not in stale:
        return ""
    return f"<span class='flag' title='{STALE_TEXT}' aria-label='needs a look'>!</span>"


def render_step(plan: dict, step: dict, stale: dict[str, list[str]]) -> str:
    """One step node: three rows at most; tags live in the expanded view."""
    tags = _tags(plan, step, stale)
    return (
        f"<li class='step st-{step['status']}'><span class='dot'></span>"
        f"<details class='step' data-k='{esc(step['id'])}'><summary>{_rows(plan, step, _flag(step, stale))}</summary>"
        f"<div class='body'>{tags}{_step_body(plan, step)}</div></details></li>"
    )


def _stage_marks(phase: dict, stale: dict[str, list[str]]) -> str:
    marks = ""
    if any(s["status"] == "blocked" for s in phase["steps"]):
        marks += "<span class='mark bad'>Blocked</span>"
    if any(s["id"] in stale for s in phase["steps"]):
        marks += f"<span class='mark warn'>{STALE_TEXT}</span>"
    return f"<span class='marks'>{marks}</span>" if marks else ""


def render_stage(plan: dict, phase: dict, number: int, is_current: bool, stale: dict[str, list[str]]) -> str:
    """One stage (phase) group; the current unfinished one is open."""
    live = [s for s in phase["steps"] if s["status"] != "superseded"]
    done = sum(1 for s in live if s["status"] in ("done", "skipped"))
    is_open = " open" if is_current and not phase_done(phase) else ""
    steps = "".join(render_step(plan, s, stale) for s in phase["steps"])
    return (
        f"<details class='phase'{is_open} data-k='{esc(phase['id'])}'><summary>"
        f"<span class='sh'>Stage {number}: {clipped(phase['title'], SHORT_CAP)}"
        f"<span class='count'>{done} of {len(live)} done</span></span>{_stage_marks(phase, stale)}</summary>"
        f"{full_details(phase['title'], SHORT_CAP, 'Full stage title')}{render_step_table(phase)}<ol class='flow'>{steps}</ol></details>"
    )
