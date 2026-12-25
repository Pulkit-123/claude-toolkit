"""Command-line definition for pv (argument parser only)."""

from __future__ import annotations

import argparse
import os

DESCRIPTION = (
    "pv: keep one plan.json and render plan.html (view-only). "
    "Use only for big multi-phase projects. `pv share` makes a LOCAL zip only; "
    "nothing is ever uploaded or deployed by this tool."
)


def _csv(text: str) -> list[str]:
    return [t.strip() for t in text.split(",") if t.strip()]


def build_parser() -> argparse.ArgumentParser:
    """Define all commands."""
    top = argparse.ArgumentParser(prog="pv", description=DESCRIPTION)
    top.add_argument("--allow-sensitive", metavar="REASON", default=None, help="allow emails, keys or phone numbers in this one call; the reason is recorded and shown on the page")
    top.add_argument("--file", default=os.environ.get("PV_FILE", "plan.json"), help="plan file (default ./plan.json or $PV_FILE)")
    sub = top.add_subparsers(dest="cmd", required=True)
    init = sub.add_parser("init", help="create plan.json")
    init.add_argument("project")
    init.add_argument("goal")
    init.add_argument("--owner", default=None, help="who keeps the plan (default: the assistant)")
    phase = sub.add_parser("phase", help="phase add <title>  |  phase files <P> <file>...")
    phase.add_argument("action", choices=["add", "files"])
    phase.add_argument("args", nargs="+")
    weak = sub.add_parser("weak", help="add a weak spot")
    weak.add_argument("text")
    step = sub.add_parser("step", help="step add <phase> <title> [--depends S1,S2]")
    step.add_argument("action", choices=["add"])
    step.add_argument("phase")
    step.add_argument("title")
    step.add_argument("--depends", type=_csv, default=[])
    step.add_argument("--why", default="", help="reasoning, shown in the step table")
    for name in ("start", "done", "block", "skip"):
        sp = sub.add_parser(name, help=f"{name} a step")
        sp.add_argument("step")
        if name in ("block", "skip"):
            sp.add_argument("why")
    sub.choices["done"].add_argument("--did", default="")
    sub.choices["done"].add_argument("--result", default="")
    sub.choices["done"].add_argument("--why", default="", help="reasoning, shown in the step table")
    sub.choices["done"].add_argument("--evidence", action="append", default=[], help="reported by me, shown as not checked")
    sub.choices["done"].add_argument("--check", action="append", default=[], help="command pv runs itself (60 s limit)")
    sub.choices["done"].add_argument("--exists", action="append", default=[], help="path that must exist")
    sub.choices["done"].add_argument("--touched", nargs="*", default=[])
    _add_decision_parsers(sub)
    for name, text in (("brief", "compact session-start text"), ("check", "stale steps and overdue decisions"),
                       ("build", "write plan.html"), ("pulse", "cheap heartbeat for a hook: re-renders plan.html only"), ("share", "ONLY when asked: local plan-share.zip, no upload")):
        sub.add_parser(name, help=text)
    return top


def _add_decision_parsers(sub: argparse._SubParsersAction) -> None:
    rep = sub.add_parser("supersede-step", help="mark a step Replaced because its requirement changed")
    rep.add_argument("step")
    rep.add_argument("--why", required=True)
    rep.add_argument("--by", default=None, help="the step that replaces it")
    setter = sub.add_parser("set", help="set owner")
    setter.add_argument("key", choices=["owner"])
    setter.add_argument("value")
    dec = sub.add_parser("decide", help="record an OPEN decision before acting")
    dec.add_argument("what")
    dec.add_argument("--why", default="")
    dec.add_argument("--consequences", default="")
    dec.add_argument("--recommended", default="")
    dec.add_argument("--risk", choices=["reversible", "irreversible"], default="irreversible")
    dec.add_argument("--default-at", dest="default_at", default=None)
    dec.add_argument("--step", default=None)
    ans = sub.add_parser("answer", help="record the user's answer")
    ans.add_argument("decisions", nargs="*", help='D3 "answer"; or ids with --suggested')
    ans.add_argument("--suggested", action="store_true", help="accept my suggestion for the listed decisions")
    ans.add_argument("--went-default", action="store_true", help="record that I went with my suggestion (reversible decisions only)")
    ans.add_argument("--all-suggested", action="store_true", help="accept my suggestion for all open reversible decisions")
    sup = sub.add_parser("supersede", help="supersede OLD with --by NEW")
    sup.add_argument("old")
    sup.add_argument("--by", required=True)
