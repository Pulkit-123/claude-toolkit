#!/usr/bin/env python3
"""Record a finished build in your own notes so slidecraft gets more personal over time.

Usage:  python3 scripts/log_build.py <deck.pptx> [--note "what was asked and what changed"]
                                     [--feedback "what you corrected or disliked"]
Writes to my_notes/ in your slidecraft folder ($SLIDECRAFT_HOME, else ~/.slidecraft; created if missing): BUILD_LOG.md (human-readable, newest last) and
build_log.jsonl (one JSON object per build). That folder is yours: updates never overwrite it.
Prints a short summary. Measures slide count, words per slide, visual forms used (from shape
names), pictures/charts/tables, and runs qa/geometry_check.py for WARN/FAIL counts.
"""
import argparse
import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path

from pptx import Presentation

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dsl.userdata import USER_DIR  # noqa: E402

NOTES = USER_DIR / "my_notes"
FORM_PREFIXES = ("process_arc", "pyramid", "cycle", "fbar", "glyph", "icon", "waterfall", "doughnut", "diverging", "scatter")


def slide_stats(prs):
    rows = []
    for i, s in enumerate(prs.slides, 1):
        words, forms, pics, charts, tables = 0, set(), 0, 0, 0
        for sh in s.shapes:
            if sh.has_text_frame:
                words += len(re.findall(r"\w+", sh.text_frame.text))
            if sh.shape_type == 13:
                pics += 1
            if getattr(sh, "has_chart", False) and sh.has_chart:
                charts += 1
            if getattr(sh, "has_table", False) and sh.has_table:
                tables += 1
                for r in sh.table.rows:
                    for c in r.cells:
                        words += len(re.findall(r"\w+", c.text))
            tag = sh.name.split("::")[0]
            for p in FORM_PREFIXES:
                if tag.startswith(p):
                    forms.add(p)
        rows.append({"slide": i, "words": words, "forms": sorted(forms), "pictures": pics, "charts": charts, "tables": tables})
    return rows


def checker_counts(deck):
    try:
        out = subprocess.run([sys.executable, str(ROOT / "qa" / "geometry_check.py"), str(deck), "--json"],
                             capture_output=True, text=True, timeout=300, encoding="utf-8")
        data = json.loads(out.stdout or "[]")
        return {"warn": sum(1 for d in data if d.get("level") == "WARN"),
                "fail": sum(1 for d in data if d.get("level") == "FAIL")}
    except Exception as exc:  # the log must never block a build
        return {"warn": None, "fail": None, "error": str(exc)[:120]}


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("deck")
    ap.add_argument("--note", default="")
    ap.add_argument("--feedback", default="")
    a = ap.parse_args()
    deck = Path(a.deck).resolve()
    if not deck.is_file():
        sys.exit(f"deck not found: {deck}")
    prs = Presentation(str(deck))
    rows = slide_stats(prs)
    total_words = sum(r["words"] for r in rows)
    heavy = [r["slide"] for r in rows if r["words"] > 90]
    no_form = [r["slide"] for r in rows if not r["forms"] and not r["charts"] and not r["pictures"] and r["slide"] > 1]
    entry = {
        "date": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "deck": deck.name,
        "slides": len(rows),
        "total_words": total_words,
        "avg_words_per_slide": round(total_words / max(len(rows), 1), 1),
        "text_heavy_slides": heavy,
        "slides_without_visual_form": no_form,
        "forms_used": sorted({f for r in rows for f in r["forms"]}),
        "checker": checker_counts(deck),
        "note": a.note,
        "feedback": a.feedback,
    }
    NOTES.mkdir(parents=True, exist_ok=True)
    with (NOTES / "build_log.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    md = NOTES / "BUILD_LOG.md"
    if not md.exists():
        md.write_text("# Build log\n\nOne entry per finished deck, newest last. Written by scripts/log_build.py.\n", encoding="utf-8")
    c = entry["checker"]
    lines = [f"\n## {entry['date']}  {entry['deck']}",
             f"- {entry['slides']} slides, {entry['total_words']} words ({entry['avg_words_per_slide']} per slide)",
             f"- Visual forms used: {', '.join(entry['forms_used']) or 'none detected'}",
             f"- Checker: {c.get('warn')} WARN, {c.get('fail')} FAIL"]
    if heavy:
        lines.append(f"- Text-heavy slides (over 90 words, a rough prompt to re-check): {', '.join(map(str, heavy))}")
    if no_form:
        lines.append(f"- Slides with no chart, picture or detected visual form: {', '.join(map(str, no_form))}")
    if a.note:
        lines.append(f"- What was built: {a.note}")
    if a.feedback:
        lines.append(f"- Your corrections: {a.feedback}")
    with md.open("a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(l.lstrip("\n") for l in lines))
    print(f"\nLogged to {md}")


if __name__ == "__main__":
    main()
