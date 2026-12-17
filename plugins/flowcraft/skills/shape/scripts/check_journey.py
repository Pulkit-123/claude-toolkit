#!/usr/bin/env python3
"""Check a journey file for the gaps that matter, before anyone builds from it.

Two kinds of problem. Things that will visibly break — a `click` directive makes
GitHub refuse to render the whole diagram, and an oversized graph fails to lay
out. And things that are quietly incomplete — a flow with no failure branches
means nobody has thought about what goes wrong yet, which is the single most
common reason a feature ships badly.

Advisory, not a gate. A thin journey for a small feature is a reasonable choice;
the point is that it should be a choice rather than an oversight.

Usage: check_journey.py journeys/<slug>.md [more.md ...]
"""

import re
import os
import sys

# -I drops the script's own folder from the path, so add it back.
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from mermaid import TROUBLE, edge_labels, nodes as parse_nodes

MAX_NODES = 40
PLACEHOLDER = re.compile(r"<[a-z][^>]{2,}>")

def mermaid_blocks(md):
    return re.findall(r"```mermaid\s*\n(.*?)```", md, re.S)


def diagram_nodes(src):
    """Node ids appearing in the diagram, however they're bracketed."""
    ids = set()
    for m in re.finditer(r"([A-Za-z_][\w-]*)\s*(?:\[|\(|\{|>)", src):
        ids.add(m.group(1))
    for m in re.finditer(r"-->\s*(?:\|[^|]*\|)?\s*([A-Za-z_][\w-]*)", src):
        ids.add(m.group(1))
    ids.discard("flowchart")
    ids.discard("graph")
    return ids


def has_trouble_branch(src):
    """Does the diagram acknowledge anything going wrong?"""
    texts = [label for label, _ in edge_labels(src)]
    texts += [label for _, label, _ in parse_nodes(src)]
    return bool(TROUBLE.search(" | ".join(texts)))


# A first-time user who is asked for something before seeing anything work, or
# who lands on a blank screen, tends to leave. House rules, not measured figures.
GATE = re.compile(r"\b(sign\s?up|signup|register|create an account|log\s?in|login|"
                  r"sign\s?in|authenticate|verify your email|subscribe|payment|"
                  r"credit card|paywall)\b", re.I)
VALUE = re.compile(r"\b(see|view|browse|try|use|create|add|make|start|explore|"
                   r"result|works|preview|demo)\b", re.I)
BLANK_OK = re.compile(r"\b(empty|nothing yet|no .{0,20} yet|first one|get started|"
                      r"add your first|sample|example|placeholder|onboard)\b", re.I)


def check_onboarding(md, out):
    """Does a first-time user reach anything worthwhile before being asked for something?"""
    src = "".join(mermaid_blocks(md))
    if not src:
        return

    # Decisions are branch points, not steps a user performs, so they don't
    # count toward the length of the path.
    nodes = {nid: (text, opener == "{") for nid, text, opener in parse_nodes(src)}
    ordered = [text for text, _ in nodes.values()]
    if len(ordered) < 3:
        return

    gate_at = next((i for i, s in enumerate(ordered) if GATE.search(s)), None)
    value_at = next((i for i, s in enumerate(ordered) if VALUE.search(s)), None)

    if gate_at is not None and (value_at is None or gate_at < value_at):
        out.append(
            f"GATE BEFORE VALUE: \"{ordered[gate_at]}\" comes before the user has seen "
            f"anything work.\n  Asking for an account, payment or verification before "
            f"delivering value loses people before they have a reason to stay. Let them see it work first if there's any way to."
        )

    # Count only the path a user walks when things go right. Counting every node
    # would penalise a journey for handling failures well, which is precisely
    # backwards — the error branches are the part we want more of.
    off_path = {tgt for lbl, tgt in edge_labels(src) if TROUBLE.search(lbl)}
    happy = [text for nid, (text, is_decision) in nodes.items()
             if nid not in off_path
             and not is_decision
             and not TROUBLE.search(text)]

    if len(happy) > 9:
        out.append(
            f"LONG PATH: about {len(happy)} steps before the user is done, not counting "
            f"the failure branches.\n  Past about seven, "
            f"each extra step is another place to lose someone. Worth asking which of "
            f"these could happen later, or not at all."
        )

    if not BLANK_OK.search(md):
        out.append(
            "NO EMPTY STATE: nothing here says what a first-time user sees before there "
            "is any data.\n  A blank screen with no guidance is where first-time users give up, "
            "and it is the screen most often forgotten."
        )


def section(md, name):
    m = re.search(rf"^##\s+{name}\s*$(.*?)(?=^##\s|\Z)", md, re.M | re.S)
    return m.group(1) if m else ""


def check(path):
    try:
        with open(path, encoding="utf-8") as fh:
            md = fh.read()
    except OSError as e:
        return [f"can't read {path}: {e}"], []

    problems, notes = [], []
    check_onboarding(md, problems)
    blocks = mermaid_blocks(md)

    if not blocks:
        problems.append(
            "No mermaid diagram. The picture is the thing people actually look at — "
            "without it this is just a document."
        )

    for src in blocks:
        if re.search(r"^\s*click\s", src, re.M):
            problems.append(
                "Diagram contains a `click` directive. GitHub blocks the entire diagram "
                "when it sees one — it renders as \"This content is blocked\". Remove it."
            )
        if re.search(r"^\s*journey\s*$", src, re.M):
            problems.append(
                "Diagram uses mermaid's `journey` type, which cannot branch at all. "
                "Failure and empty states can't be expressed in it. Use `flowchart TD`."
            )
        n = len(diagram_nodes(src))
        if n > MAX_NODES:
            problems.append(
                f"Diagram has ~{n} nodes (over {MAX_NODES}). Mermaid layout degrades and "
                f"often fails past this, and a journey this big is really several "
                f"journeys — split it."
            )
        elif n and not has_trouble_branch(src):
            problems.append(
                "Every path through the diagram succeeds. Nothing is empty, nothing is "
                "refused, nothing fails. That's almost never true — the missing branches "
                "are usually where the real requirements are hiding."
            )

    # Unresolved template scaffolding left behind
    stripped = re.sub(r"```mermaid.*?```", "", md, flags=re.S)
    leftovers = {m.group(0) for m in PLACEHOLDER.finditer(stripped)}
    if len(leftovers) > 3:
        problems.append(
            f"{len(leftovers)} template placeholders still unfilled "
            f"(e.g. {', '.join(sorted(leftovers)[:3])}). Delete the ones that don't apply "
            f"rather than leaving them — otherwise nobody can tell what was considered."
        )

    rules = re.findall(r"^\s*-\s*\[[ x]\]", section(md, "Rules"), re.M)
    qs = re.findall(r"^\s*-\s*\[[ x]\]", section(md, "Open questions"), re.M)

    if not rules:
        problems.append("No acceptance rules yet — nothing says when this is finished.")
    if len(qs) > len(rules) and qs:
        notes.append(
            f"{len(qs)} open questions against {len(rules)} rules. More unknowns than "
            f"decisions usually means this isn't understood well enough to build yet."
        )
    if len(rules) > 12:
        notes.append(
            f"{len(rules)} rules is a lot for one journey — worth splitting into "
            f"separate features."
        )
    # Real assumptions are often written with a bold lead-in, so excluding every
    # bold line skips them all. Exclude the marker line specifically.
    assumptions = re.findall(r"^\s*-\s+(.+)", section(md, "Assumptions"), re.M)
    real = [a for a in assumptions
            if not a.strip().startswith("<") and not a.startswith("**Riskiest:")]
    if len(real) > 1 and "**Riskiest:**" not in md:
        notes.append(
            f"{len(real)} assumptions, none marked riskiest. Two axes decide which to "
            f"check: how badly it hurts if wrong, and how little evidence there is. The "
            f"overlap is worth ten minutes before building on top of it."
        )

    if not section(md, "First slice").strip():
        notes.append("No first slice identified — nothing says what to build first.")

    return problems, notes


def main():
    paths = sys.argv[1:]
    if not paths:
        print(__doc__.strip().splitlines()[-1])
        return 2

    worst = 0
    for path in paths:
        problems, notes = check(path)
        print(f"\n=== {path} ===")
        if not problems and not notes:
            print("looks complete")
            continue
        for p in problems:
            print(f"  [gap]  {p}")
        for n in notes:
            print(f"  [note] {n}")
        worst = max(worst, 1 if problems else 0)

    print("\nAdvisory only — a deliberately thin journey is fine. An accidental one isn't.")
    return worst


if __name__ == "__main__":
    sys.exit(main())
