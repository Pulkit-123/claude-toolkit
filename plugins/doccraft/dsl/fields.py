"""Word FIELD construction (TOC, PAGE, NUMPAGES, SEQ, REF) via raw OOXML.

python-docx has zero API support for any of this -- every function here builds the
fldChar/instrText run triplet by hand through python-docx's own OxmlElement/qn() escape
hatch. All field construction lives in this one module on purpose: it is the riskiest
custom OOXML in the engine.

TOC entries and page numbers cannot be computed here (that needs a real layout engine):
they keep a placeholder until Word updates fields. Caption numbers and cross-reference
text are purely sequential, so DocumentBuilder fills in their real values.
"""

from __future__ import annotations

from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.table import _Cell
from docx.text.paragraph import Paragraph


def _run_element() -> OxmlElement:
    return OxmlElement("w:r")


def _fldchar(kind: str, *, dirty: bool = False) -> OxmlElement:
    """kind: 'begin' | 'separate' | 'end'."""
    fld = OxmlElement("w:fldChar")
    fld.set(qn("w:fldCharType"), kind)
    if dirty and kind == "begin":
        fld.set(qn("w:dirty"), "true")
    return fld


def _instr_text(instruction: str) -> OxmlElement:
    el = OxmlElement("w:instrText")
    el.set(qn("xml:space"), "preserve")
    el.text = instruction
    return el


def _plain_text_run(text: str) -> OxmlElement:
    run = _run_element()
    t = OxmlElement("w:t")
    t.set(qn("xml:space"), "preserve")
    t.text = text
    run.append(t)
    return run


def add_field(
    paragraph: Paragraph,
    instruction: str,
    cached_text: str = "",
    *,
    bold: bool = False,
    dirty: bool = False,
):
    """Append a generic Word field (begin/instrText/separate/cached/end) to `paragraph`.

    `cached_text` is only ever a placeholder shown before the first real field update
    (e.g. in Word before Fields.Update runs, or in a viewer that never resolves fields)
    -- it is not a computed value and must not be trusted as one. See qa/render.py.

    `dirty` asks Word to recompute the field on open (it prompts the reader); only set
    it for fields whose value cannot be known at build time (TOC and lists).
    Returns the cached-value w:t element so a caller can fill it in later.
    """
    p = paragraph._p

    begin_run = _run_element()
    begin_run.append(_fldchar("begin", dirty=dirty))
    p.append(begin_run)

    instr_run = _run_element()
    instr_run.append(_instr_text(f" {instruction.strip()} "))
    p.append(instr_run)

    sep_run = _run_element()
    sep_run.append(_fldchar("separate"))
    p.append(sep_run)

    cached_run = _plain_text_run(cached_text)
    if bold:
        rpr = OxmlElement("w:rPr")
        b = OxmlElement("w:b")
        rpr.append(b)
        cached_run.insert(0, rpr)
    p.append(cached_run)

    end_run = _run_element()
    end_run.append(_fldchar("end"))
    p.append(end_run)
    return cached_run.find(qn("w:t"))


def add_toc_field(paragraph: Paragraph, *, levels: str = "1-3") -> None:
    """Real, Word-updatable TOC field -- never a static list of headings.

    Switches: \\o restricts to the given
    outline-level range, \\h makes entries hyperlinks, \\z omits tab leaders in web
    view, \\u builds from paragraph outline level (so it also picks up styles the
    theme marks with an outline level even if they're not literally "Heading N").
    """
    add_field(
        paragraph,
        f'TOC \\o "{levels}" \\h \\z \\u',
        cached_text='Right-click and choose "Update Field" to build the table of contents.',
        dirty=True,
    )


def add_list_of_seq_field(paragraph: Paragraph, seq_name: str) -> None:
    """List of Figures / List of Tables: a TOC field restricted (via \\c) to SEQ fields
    sharing seq_name, e.g. { TOC \\c "Figure" } -- the same field mechanism as
    add_toc_field, just scoped to one caption track instead of headings.
    """
    add_field(
        paragraph,
        f'TOC \\c "{seq_name}"',
        cached_text='Right-click and choose "Update Field" to build this list.',
        dirty=True,
    )


def add_page_field(paragraph: Paragraph) -> None:
    add_field(paragraph, "PAGE", cached_text="1")


def add_numpages_field(paragraph: Paragraph) -> None:
    add_field(paragraph, "NUMPAGES", cached_text="1")


def add_page_of_pages(paragraph: Paragraph, *, prefix: str = "Page ", sep: str = " of ") -> None:
    """Convenience: 'Page {PAGE} of {NUMPAGES}' as three fields plus literal text."""
    if prefix:
        paragraph.add_run(prefix)
    add_page_field(paragraph)
    if sep:
        paragraph.add_run(sep)
    add_numpages_field(paragraph)


_SEQ_ARABIC = "ARABIC"


def add_seq_field(paragraph: Paragraph, seq_name: str, *, number_format: str = _SEQ_ARABIC,
                  cached_text: str = "1"):
    """SEQ field for auto-numbered captions ('Figure 1', 'Table 1', ...).

    `seq_name` is the named counter Word tracks (e.g. "Figure", "Table", "Exhibit") --
    every caption sharing a seq_name auto-increments within that sequence, and
    renumbers correctly if an earlier one is deleted, after a field update.
    """
    return add_field(paragraph, f"SEQ {seq_name} \\* {number_format}", cached_text=cached_text)


def add_ref_field(paragraph: Paragraph, bookmark_name: str, *, hyperlink: bool = True):
    """Cross-reference field pointing at a bookmark created by add_bookmark()."""
    switches = " \\h" if hyperlink else ""
    return add_field(paragraph, f"REF {bookmark_name}{switches}", cached_text=bookmark_name)


def next_bookmark_id(document) -> int:
    """Scan the document body for the highest existing w:bookmarkStart id and return +1.

    Self-contained on purpose (bookmark ids just need to be unique within the
    document) -- avoids needing a separate stateful
    counter object threaded through every caller.
    """
    body = document.element.body
    existing = body.findall(f".//{qn('w:bookmarkStart')}")
    max_id = -1
    for el in existing:
        val = el.get(qn("w:id"))
        if val is not None:
            try:
                max_id = max(max_id, int(val))
            except ValueError:
                pass
    return max_id + 1


def add_bookmark(paragraph: Paragraph, name: str, bookmark_id: int) -> None:
    """Wrap the paragraph's current content in bookmarkStart/bookmarkEnd.

    Call this AFTER the paragraph's visible text/fields are already added -- it wraps
    the paragraph element itself (start before the first child, end after the last),
    which is simplest and sufficient for heading/caption/figure-level cross-references
    (paragraph-granularity bookmarks, not sub-run spans).

    NOTE: a REF field pointing at a whole-paragraph bookmark resolves to that
    paragraph's ENTIRE text -- fine for a heading, wrong for "Table 1: <long
    description>" where only "Table 1" should be quoted elsewhere. Use
    add_bookmark_around_new_content() for that case instead.
    """
    p = paragraph._p

    start = OxmlElement("w:bookmarkStart")
    start.set(qn("w:id"), str(bookmark_id))
    start.set(qn("w:name"), name)
    p.insert(0, start)

    end = OxmlElement("w:bookmarkEnd")
    end.set(qn("w:id"), str(bookmark_id))
    p.append(end)


def add_bookmark_around_new_content(paragraph: Paragraph, name: str, bookmark_id: int, since_child_count: int) -> None:
    """Wrap only the paragraph children added SINCE `since_child_count` (the paragraph's
    child count before that content was added) in bookmarkStart/bookmarkEnd -- for
    bookmarking a caption's "Table 1" label+SEQ-field portion without swallowing the
    descriptive text that follows it into the same bookmark. See add_bookmark()'s note.
    """
    p = paragraph._p

    start = OxmlElement("w:bookmarkStart")
    start.set(qn("w:id"), str(bookmark_id))
    start.set(qn("w:name"), name)
    p.insert(since_child_count, start)

    end = OxmlElement("w:bookmarkEnd")
    end.set(qn("w:id"), str(bookmark_id))
    p.insert(len(p), end)  # after everything added so far, including `start` itself


def set_update_fields_on_open(document, value: bool = True) -> None:
    """Set settings.xml's w:updateFields flag.

    It makes Word prompt the reader, so DocumentBuilder.save() turns it on only for
    documents with a table of contents or a list of figures/tables.
    """
    settings = document.settings.element
    existing = settings.find(qn("w:updateFields"))
    if existing is None:
        existing = OxmlElement("w:updateFields")
        settings.append(existing)
    existing.set(qn("w:val"), "true" if value else "false")
