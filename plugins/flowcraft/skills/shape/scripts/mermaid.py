"""Reading a journey's mermaid diagram: shared by the three scripts that need it."""

import re

# A label ends at the closer that matches its own opener, so "[Export (csv)]"
# keeps its brackets instead of stopping at the first ")".
_SHAPES = [("([", "])"), ("[[", "]]"), ("((", "))"), ("[", "]"), ("{", "}"), ("(", ")")]
_NODE = re.compile(r"([A-Za-z_][\w-]*)[ \t]*(?:" + "|".join(
    re.escape(o) + r'[ \t]*("[^"\n]*"|[^\n]*?)[ \t]*' + re.escape(c) for o, c in _SHAPES) + ")")

# Whole words only: "note", "know" and "permission" are not "no" or "miss".
TROUBLE = re.compile(
    r"\b(no|not|none|nothing|empty|errors?|fail(s|ed|ure)?|invalid|denied|"
    r"reject(s|ed)?|missing|miss(es|ed)?|expire[sd]?|offline|time[sd]? ?out|"
    r"too (large|many)|retry|cancel(s|led|ed)?|unauthori[sz]ed|forbidden|duplicate|"
    r"conflict|wrong|zero|unavailable|limit|refus\w*|block(s|ed)?|spam|stuck|"
    r"broken?|breaks?|lost|loses?|skip(s|ped)?|abandon\w*|ignore[sd]?|pending)\b", re.I)


def nodes(src):
    """(id, label, opener) for each node, in order of first definition."""
    src = re.sub(r"\|[^|\n]*\|", " ", src)  # edge labels are not nodes
    out, seen = [], set()
    for m in _NODE.finditer(src):
        nid = m.group(1)
        if nid in seen:
            continue
        for (opener, _), label in zip(_SHAPES, m.groups()[1:]):
            if label is not None:
                seen.add(nid)
                out.append((nid, label.strip().strip("\"'").strip(), opener))
                break
    return out


def edge_labels(src):
    """(label, target id) for each labelled edge."""
    return re.findall(r"-->\s*\|([^|\n]+)\|\s*([A-Za-z_][\w-]*)", src)
