"""Bordered 'panel'/callout container blocks (RULE / WORKED EXAMPLE / WATCH OUT / INFO).

Built as a bordered single-column table using the built-in 'Table Grid' style rather
than a custom table style (only built-in styles are applied, never synthesized ones).
No shading or color: hierarchy comes from the bold header label only.
"""

from __future__ import annotations

from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.table import Table

from . import tables as _tables


def add_panel(document, label: str, body_text: str | list, *, writer=None) -> Table:
    """label: a short header string, e.g. 'WATCH OUT', 'WORKED EXAMPLE', 'RULE'.
    body_text: a single string, or a list whose entries each become a paragraph: a
    string, or {"parts": run specs, "style": optional style name} written by `writer`.
    """
    table = document.add_table(rows=2, cols=1)
    table.style = "Table Grid"
    table.autofit = True

    header_cell = table.cell(0, 0)
    # a fresh cell's paragraph already has zero runs -- setting .text = "" first
    # would add a spurious empty run before this one (see dsl/document.py's
    # add_table_block comment for the confirmed reproduction).
    header_run = header_cell.paragraphs[0].add_run(label.upper())
    header_run.bold = True

    body_cell = table.cell(1, 0)
    lines = [body_text] if isinstance(body_text, str) else body_text
    first = True
    for line in lines:
        p = body_cell.paragraphs[0] if first else body_cell.add_paragraph()
        if isinstance(line, str):
            p.text = line
        else:
            if line.get("style"):
                p.style = line["style"]
            if line.get("num_id") is not None:
                num_pr = p._p.get_or_add_pPr().get_or_add_numPr()
                num_pr.get_or_add_ilvl().val = 0
                num_pr.get_or_add_numId().val = line["num_id"]
            writer(p, line["parts"])
        first = False

    # a panel is meant to read as one visually-cohesive callout -- never let Word
    # split either row awkwardly across a page boundary (see tables.prevent_row_split
    # for why). A panel large enough to exceed a full page is a
    # misuse of the primitive, not a case worth specially handling.
    for row in table.rows:
        _tables.prevent_row_split(row)
    # cantSplit alone still lets the label row and the body row land on different
    # pages (seen in a rendered memo), so tie every paragraph to the next one.
    for p in [*header_cell.paragraphs, *body_cell.paragraphs[:-1]]:
        p.paragraph_format.keep_with_next = True

    return table


PANEL_VARIANTS = ("rule", "worked_example", "watch_out", "info")


def add_variant_panel(document, variant: str, body_text: str | list, *, custom_label: str | None = None,
                      writer=None) -> Table:
    if variant not in PANEL_VARIANTS:
        raise ValueError(f"Unknown panel variant '{variant}'. Available: {', '.join(PANEL_VARIANTS)}")
    label = custom_label or variant.replace("_", " ").upper()
    return add_panel(document, label, body_text, writer=writer)
