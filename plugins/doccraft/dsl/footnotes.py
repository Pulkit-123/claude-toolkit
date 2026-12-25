"""Real Word footnotes via OOXML (word/footnotes.xml + w:footnoteReference).

python-docx 1.2 has comment support but no footnote API, so footnotes are built
through python-docx's XmlPart / OxmlElement / qn() escape hatch.
"""

from __future__ import annotations

from docx.opc.packuri import PackURI
from docx.opc.part import XmlPart
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph

FOOTNOTES_REL_TYPE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/footnotes"
FOOTNOTES_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml"
_XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"


def _superscript_run(inner_tag: str, *, attr_id: int | None = None) -> OxmlElement:
    run = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    vert = OxmlElement("w:vertAlign")
    vert.set(qn("w:val"), "superscript")
    rpr.append(vert)
    run.append(rpr)
    el = OxmlElement(inner_tag)
    if attr_id is not None:
        el.set(qn("w:id"), str(attr_id))
    run.append(el)
    return run


def _separator_footnote(fn_id: str, kind: str) -> OxmlElement:
    fn = OxmlElement("w:footnote")
    fn.set(qn("w:type"), kind)
    fn.set(qn("w:id"), fn_id)
    p = OxmlElement("w:p")
    r = OxmlElement("w:r")
    r.append(OxmlElement(f"w:{kind}"))
    p.append(r)
    fn.append(p)
    return fn


def _get_or_create_footnotes_part(document) -> XmlPart:
    for rel in document.part.rels.values():
        if rel.reltype == FOOTNOTES_REL_TYPE:
            return rel.target_part
    root = OxmlElement("w:footnotes")
    root.append(_separator_footnote("-1", "separator"))
    root.append(_separator_footnote("0", "continuationSeparator"))
    part = XmlPart(
        PackURI("/word/footnotes.xml"),
        FOOTNOTES_CONTENT_TYPE,
        root,
        document.part.package,
    )
    document.part.relate_to(part, FOOTNOTES_REL_TYPE)
    return part


def _next_footnote_id(footnotes_el: OxmlElement) -> int:
    max_id = 0
    for fn in footnotes_el.findall(qn("w:footnote")):
        raw = fn.get(qn("w:id"))
        if raw is not None:
            try:
                max_id = max(max_id, int(raw))
            except ValueError:
                pass
    return max_id + 1


def add_footnote(document, paragraph: Paragraph, text: str) -> int:
    """Attach a real Word footnote to `paragraph` and return its footnote id."""
    if not text or not text.strip():
        raise ValueError("footnote text cannot be empty")
    part = _get_or_create_footnotes_part(document)
    footnotes_el = part.element
    fn_id = _next_footnote_id(footnotes_el)

    fn = OxmlElement("w:footnote")
    fn.set(qn("w:id"), str(fn_id))
    p = OxmlElement("w:p")
    p.append(_superscript_run("w:footnoteRef"))
    text_run = OxmlElement("w:r")
    t = OxmlElement("w:t")
    t.set(_XML_SPACE, "preserve")
    t.text = f" {text.strip()}"
    text_run.append(t)
    p.append(text_run)
    fn.append(p)
    footnotes_el.append(fn)

    paragraph._p.append(_superscript_run("w:footnoteReference", attr_id=fn_id))
    return fn_id
