"""Render a plan dict to one self-contained, view-only HTML page (pure, no I/O)."""

from __future__ import annotations

import json
import re

from pvassets import CSS, JS
from pvboard import render_board, render_views
from pvflow import need_item, render_stage
from pvlogic import (
    counts,
    current_phase,
    headline_counts,
    page_is_behind,
    pending_questions,
    story,
)
from pvmodel import DEFAULT_OWNER, SHORT_CAP
from pvtable import render_weak_spots
from pvtext import esc, friendly_time, shown, time_tag

HINT = 'Reply in chat, e.g. "{id}: yes" or "go with your suggestion on all"'
SUGGESTION_WORDS = {"my suggestion", "your suggestion", "the suggestion", "suggestion"}


def render_needs_you(plan: dict) -> str:
    """Question cards in plain words (ids small); empty string when nothing is open."""
    pending = pending_questions(plan)
    if not pending:
        return ""
    cards = "".join(need_item(d) for d in pending)
    hint = esc(HINT.format(id=pending[0]["id"]))
    return f"<section class='need' id='needs-you'><h2>Needs you</h2><ul>{cards}</ul><span class='say'>{hint}</span></section>"


def answer_text(dec: dict) -> str:
    """The answer as a short phrase: 'go with SQLite' becomes 'SQLite'."""
    text = re.sub(r"^(let'?s )?(go|going) with\s+", "", dec["answer"].strip(), flags=re.IGNORECASE) or dec["answer"]
    return dec["recommended"] if text.lower() in SUGGESTION_WORDS and dec["recommended"] else text


def _chose(dec: dict) -> str:
    change = " Change it?" if dec.get("risk") == "reversible" else ""
    if dec.get("source") == "default":
        return f"Went with my suggestion on {time_tag(dec['answered_at'])}.{change}"
    return f"You chose {shown(answer_text(dec), SHORT_CAP)}, {time_tag(dec['answered_at'])}.{change}"


def render_decided(plan: dict) -> str:
    """Short group of the most recent recorded answers."""
    answered = sorted((d for d in plan["decisions"] if d["status"] == "answered"), key=lambda d: d["answered_at"])
    if not answered:
        return ""
    rows = "".join(
        f"<li>{shown(d['what'], SHORT_CAP)} <small class='id'>{esc(d['id'])}</small> &mdash; {_chose(d)}</li>"
        for d in reversed(answered[-3:])
    )
    return f"<section class='decided'><h2>Decided</h2><ul>{rows}</ul></section>"


def _decision_row(dec: dict) -> str:
    ident = f"<small class='id'>{esc(dec['id'])}</small>"
    if dec["status"] == "superseded":
        return f"<li><span class='old'>{shown(dec['what'], SHORT_CAP)}</span> {ident} <span class='muted'>Replaced by {esc(dec['superseded_by'])}</span></li>"
    if dec["status"] == "answered":
        return f"<li>{shown(dec['what'], SHORT_CAP)} {ident} <span class='muted'>{_chose(dec)}</span></li>"
    return f"<li>{shown(dec['what'], SHORT_CAP)} {ident} <span class='muted'>waiting for you. My suggestion: {esc(dec['recommended'] or 'none')}</span></li>"


def render_decisions(plan: dict) -> str:
    """Collapsed section: answered and replaced decisions (open ones live on the Board)."""
    rows = [d for d in plan["decisions"] if d["status"] != "open"]
    if not rows:
        return ""
    items = "".join(_decision_row(d) for d in rows)
    return f"<details class='decs' data-k='decisions'><summary>Decisions ({len(rows)})</summary><ul>{items}</ul></details>"


def _render_override_note(plan: dict) -> str:
    """Quiet one-line note (expandable) when a sensitive-text check was skipped on purpose."""
    items = plan.get("overrides", [])
    if not items:
        return ""
    reasons = "; ".join(esc(o["reason"]) for o in items)
    count = "1 safety check" if len(items) == 1 else f"{len(items)} safety checks"
    return (
        f"<details class='note' data-k='override'><summary>{count} skipped on purpose, details</summary>"
        f"<p>Reason: {reasons}. Ask the person who made this before relying on the result.</p></details>"
    )


def _render_stale_banner(plan: dict, activity_at: str | None) -> str:
    if not page_is_behind(plan, activity_at):
        return ""
    return (
        f"<div class='banner stale-banner'>Not updated since {time_tag(plan['updated'])}. "
        "Work may be ahead of this page.</div>"
    )


def _owner_line(plan: dict, generated: str) -> str:
    return (
        f"<p class='owner'>Plan kept by {esc(plan.get('owner', DEFAULT_OWNER))} &middot; "
        f"Plan last changed {time_tag(plan['updated'])} &middot; "
        f"<span class='ago' data-t='{esc(generated)}'>Page refreshed {esc(friendly_time(generated))}</span></p>"
    )


def _render_heads(plan: dict) -> str:
    h = headline_counts(plan)
    rows = (
        ("", h["done"], "step done" if h["done"] == 1 else "steps done"),
        ("", h["waiting"], "question waiting on you" if h["waiting"] == 1 else "questions waiting on you"),
        (" bad" if h["blocked"] else "", h["blocked"], "step blocked" if h["blocked"] == 1 else "steps blocked"),
    )
    body = "".join(f"<p class='hrow{cls}'><b>{n}</b>{label}</p>" for cls, n, label in rows)
    return f"<div class='heads'>{body}</div>"


def _render_progress(plan: dict) -> str:
    c = counts(plan)
    index, phase = current_phase(plan)
    pct = round(100 * c["done"] / c["total"]) if c["total"] else 0
    where = f"Stage {index} of {len(plan['phases'])}: {shown(phase['title'], SHORT_CAP)}" if phase else "No stages yet"
    skipped = f", {c['skipped']} skipped" if c["skipped"] else ""
    return (
        f"<section class='prog'><div class='goal'>{shown(plan['goal'], SHORT_CAP)}</div>"
        f"<div>{where} &middot; {c['done']} done, {c['planned']} planned{skipped}</div>"
        f"<div class='bar'><i style='width:{pct}%'></i></div>"
        "</section>"
    )


def _render_since(plan: dict) -> str:
    """Collapsed log, last on the page. New-question entries are left out: they show as cards."""
    entries = [e for e in plan["log"] if not e["text"].startswith("New question:")][-40:]
    log = json.dumps(entries, ensure_ascii=False)
    return (
        f"<details id='since' class='since' data-k='since' data-log='{esc(log)}' hidden>"
        "<summary>Since you last looked</summary><div id='slist'></div></details>"
    )


def _page(title: str, body: str, extra_head: str = "", script: str = "") -> str:
    return (
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        f"{extra_head}<title>{esc(title)}</title><style>{CSS}</style></head><body><main>{body}</main>{script}</body></html>"
    )


def render_invalid(reason: str) -> str:
    """Honest page for an unreadable plan: says so, never shows old data."""
    short = esc(" ".join(reason.split())[:200])
    body = (
        "<h1>Plan unavailable</h1><div class='banner'>"
        f"The plan file is invalid: {short}. The page is not showing old data.</div>"
    )
    return _page("Plan unavailable", body, "<meta http-equiv='refresh' content='15'>")


def render_html(plan: dict, stale: dict[str, list[str]], activity_at: str | None = None, generated: str | None = None) -> str:
    """Page order: title, owner, counts, story, stale banner, needs you, decided, plan, decisions, log."""
    index, _ = current_phase(plan)
    stages = "".join(
        render_stage(plan, p, i, i == index, stale) for i, p in enumerate(plan["phases"], start=1)
    )
    head = (
        f"<h1>{esc(plan['project'])}</h1>{_owner_line(plan, generated or plan['updated'])}"
        f"{_render_override_note(plan)}{_render_heads(plan)}<p class='story'>{esc(story(plan))}</p>"
    )
    meta = f"<meta name='pv-activity' content='{esc(activity_at)}'>" if activity_at else ""
    body = (
        head + _render_stale_banner(plan, activity_at) + render_needs_you(plan) + render_decided(plan)
        + render_views() + _render_progress(plan)
        + f"<div id='flow'>{stages}</div>" + render_board(plan, stale) + render_decisions(plan) + render_weak_spots(plan) + _render_since(plan)
    )
    return _page(f"{plan['project']} plan", body, meta, f"<script>{JS}</script>")
