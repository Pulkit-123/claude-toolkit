"""Board view (Kanban): the same plan as columns. Pure HTML builders, view-only."""

from __future__ import annotations

from pvflow import replaced_note, step_details
from pvmodel import SHORT_CAP, TEXT_CAP, all_steps
from pvtext import esc, shown, time_tag

COLUMNS = (("To do", "todo"), ("Doing", "doing"), ("Blocked", "blocked"), ("Done", "done"))


def render_views() -> str:
    """The Flow / Board switch (plain links; the page script swaps the view)."""
    return "<nav class='views'><a href='#flow' data-view='flow' class='on'>Flow</a><a href='#board' data-view='board'>Board</a></nav>"


def _card(plan: dict, step: dict, stale: dict[str, list[str]], stage: str) -> str:
    flag, content = step_details(plan, step, stale)
    why = f"<span class='r3 why'>{shown(step['result'], TEXT_CAP)}</span>" if step["status"] == "blocked" and step["result"] else ""
    return (
        f"<details class='card' data-k='b-{esc(step['id'])}'><summary>"
        f"<span class='r1'><span class='title'>{shown(step['title'], SHORT_CAP)}</span>{flag}</span>"
        f"<span class='r2'><span class='ptag'>{esc(stage)}</span><span class='when'>updated {time_tag(step['updated'])}</span>"
        f"{replaced_note(step)}<small class='id'>{esc(step['id'])}</small></span>{why}</summary>"
        f"<div class='body'>{content}</div></details>"
    )


def _column(title: str, cards: list[str], extra: str = "") -> str:
    body = "".join(cards) or "<p class='muted'>Nothing here.</p>"
    return f"<section class='col'><h3>{title}<span class='n'>{len(cards)}</span></h3>{body}{extra}</section>"


def _note(label: str, key: str, cards: list[str]) -> str:
    if not cards:
        return ""
    return f"<details class='skipped' data-k='b-{key}'><summary>{label} ({len(cards)})</summary>{''.join(cards)}</details>"


def render_board(plan: dict, stale: dict[str, list[str]]) -> str:
    """Columns: To do, Doing, Blocked, Done (+ collapsed Skipped and Replaced notes)."""
    stage_of = {s["id"]: f"Stage {n}: {p['title']}" for n, p in enumerate(plan["phases"], 1) for s in p["steps"]}
    steps = all_steps(plan)
    keys = [k for _, k in COLUMNS] + ["skipped", "superseded"]
    cards = {key: [_card(plan, s, stale, stage_of[s["id"]]) for s in steps if s["status"] == key] for key in keys}
    notes = _note("Skipped", "skipped", cards["skipped"]) + _note("Replaced", "replaced", cards["superseded"])
    cols = "".join(_column(t, cards[k], notes if k == "done" else "") for t, k in COLUMNS)
    return f"<div id='board' class='board'>{cols}</div>"
