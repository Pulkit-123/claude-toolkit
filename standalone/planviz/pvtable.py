"""Step table per stage, files used and weak spots (pure HTML builders)."""

from __future__ import annotations

from pvtext import esc

HEADS = ("#", "Step", "Reasoning", "Finding / output")
FINISHED = ("done", "skipped")


def _row(number: int, step: dict) -> str:
    what = f"<b>{esc(step['title'])}</b>" + (f"<div>{esc(step['did'])}</div>" if step["did"] else "")
    cells = (str(number), what, esc(step.get("why", "")) or "<span class='muted'>not recorded</span>",
             esc(step["result"]) or "<span class='muted'>not yet</span>")
    return "<tr>" + "".join(f"<td data-l='{label}'>{cell}</td>" for label, cell in zip(HEADS, cells, strict=True)) + "</tr>"


def render_step_table(phase: dict) -> str:
    """Collapsed table for one stage; finished steps first, Replaced steps left out."""
    steps = sorted((s for s in phase["steps"] if s["status"] != "superseded"), key=lambda s: s["status"] not in FINISHED)
    if not steps:
        return ""
    head = "".join(f"<th>{h}</th>" for h in HEADS)
    rows = "".join(_row(n, s) for n, s in enumerate(steps, 1))
    files = "".join(f"<span class='chip'>{esc(f)}</span>" for f in phase.get("files", []))
    used = f"<p>Files used: {files}</p>" if files else ""
    return (
        f"<details class='steptable' data-k='t-{esc(phase['id'])}'><summary>Step table</summary>"
        f"<table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table>{used}</details>"
    )


def render_weak_spots(plan: dict) -> str:
    """Collapsed plan-level list of weak spots; empty when none."""
    spots = plan.get("weak_spots", [])
    if not spots:
        return ""
    items = "".join(f"<li>{esc(s)}</li>" for s in spots)
    return f"<details class='weak' data-k='weak'><summary>Weak spots ({len(spots)})</summary><ul>{items}</ul></details>"
