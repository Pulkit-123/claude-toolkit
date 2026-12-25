"""Deterministic, zero-render validation that runs before any visual check.
Three cheap, always-run layers, cheapest/most-certain first: package integrity, XML well-formedness, python-docx round-trip re-open.

A .docx that "looks right" and one that's actually well-formed are different questions
-- Word silently tolerates/repairs a lot of structural damage that breaks other
consumers, so visual inspection alone can't be trusted to catch it.
"""

from __future__ import annotations

import posixpath
import zipfile
from dataclasses import dataclass, field

from lxml import etree

REQUIRED_PARTS = ("[Content_Types].xml", "_rels/.rels", "word/document.xml")
_W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"

_SECT_ORDER = (
    "headerReference", "footerReference", "footnotePr", "endnotePr", "type",
    "pgSz", "pgMar", "paperSrc", "pgBorders", "lnNumType", "pgNumType",
    "cols", "formProt", "vAlign", "noEndnote", "titlePg",
    "textDirection", "bidi", "rtlGutter", "docGrid", "printerSettings", "sectPrChange",
)
_SECT_RANK = {name: i for i, name in enumerate(_SECT_ORDER)}
_TRPR_ORDER = (
    "cnfStyle", "divId", "gridBefore", "gridAfter", "wBefore", "wAfter",
    "cantSplit", "trHeight", "tblHeader", "tblCellSpacing", "jc", "hidden",
    "ins", "del", "trPrChange",
)
_TRPR_RANK = {name: i for i, name in enumerate(_TRPR_ORDER)}


@dataclass
class ValidationResult:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors

    def raise_if_invalid(self) -> None:
        if not self.ok:
            raise ValueError("doccraft validation failed:\n" + "\n".join(self.errors))


def check_package_integrity(path: str) -> ValidationResult:
    result = ValidationResult()
    try:
        zf = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, FileNotFoundError) as exc:
        result.errors.append(f"not a valid zip archive: {exc}")
        return result

    # always close: an open handle blocks overwriting the file on Windows
    with zf:
        names = set(zf.namelist())
        for required in REQUIRED_PARTS:
            if required not in names:
                result.errors.append(f"missing required part: {required}")

        if "[Content_Types].xml" in names:
            declared = _declared_content_type_paths(zf.read("[Content_Types].xml"))
            for name in names:
                if name.endswith("/"):
                    continue
                if name not in declared["overrides"] and _ext_of(name) not in declared["defaults"]:
                    result.warnings.append(f"part not declared in [Content_Types].xml: {name}")

        for rels_name in [n for n in names if n.endswith(".rels")]:
            base_dir = posixpath.dirname(posixpath.dirname(rels_name))
            try:
                rels_xml = etree.fromstring(zf.read(rels_name))
            except etree.XMLSyntaxError:
                continue  # caught by check_xml_wellformed
            for rel in rels_xml:
                target = rel.get("Target")
                mode = rel.get("TargetMode", "Internal")
                if not target or mode == "External":
                    continue
                if target.startswith("/"):
                    resolved = posixpath.normpath(target.lstrip("/"))
                else:
                    resolved = posixpath.normpath(posixpath.join(base_dir, target))
                if resolved not in names:
                    result.errors.append(f"{rels_name}: relationship target missing: {target}")
    return result


def _ext_of(name: str) -> str:
    return name.rsplit(".", 1)[-1].lower() if "." in name else ""


def _declared_content_type_paths(content_types_xml: bytes) -> dict:
    try:
        ct = etree.fromstring(content_types_xml)
    except etree.XMLSyntaxError:
        return {"defaults": set(), "overrides": set()}  # reported by check_xml_wellformed
    ns = {"ct": "http://schemas.openxmlformats.org/package/2006/content-types"}
    defaults = {el.get("Extension").lower() for el in ct.findall("ct:Default", ns) if el.get("Extension")}
    overrides = {el.get("PartName", "").lstrip("/") for el in ct.findall("ct:Override", ns)}
    return {"defaults": defaults, "overrides": overrides}


def check_xml_wellformed(path: str) -> ValidationResult:
    result = ValidationResult()
    with zipfile.ZipFile(path) as zf:
        for name in zf.namelist():
            if not name.lower().endswith(".xml") and not name.lower().endswith(".rels"):
                continue
            try:
                etree.fromstring(zf.read(name))
            except etree.XMLSyntaxError as exc:
                result.errors.append(f"{name}: not well-formed XML: {exc}")
    return result


def check_roundtrip_open(path: str) -> ValidationResult:
    result = ValidationResult()
    try:
        from docx import Document

        doc = Document(path)
        _ = len(doc.paragraphs)
        _ = len(doc.tables)
        _ = len(doc.sections)
    except Exception as exc:  # noqa: BLE001 -- any failure here is a validation finding
        result.errors.append(f"python-docx could not round-trip the file: {exc}")
    return result


def _check_order(el: etree._Element, rank: dict[str, int], label: str, errors: list[str]) -> None:
    prev = -1
    for child in el:
        name = etree.QName(child).localname
        pos = rank.get(name)
        if pos is None:
            continue
        if pos < prev:
            errors.append(f"{label}: element '{name}' is out of OOXML schema order")
            return
        prev = pos


def _check_omml(root: etree._Element, errors: list[str]) -> None:
    for box in root.iter(f"{{{_M_NS}}}box"):
        if box.find(f"{{{_M_NS}}}e") is None:
            errors.append("m:box is missing required m:e child")
    for frac in root.iter(f"{{{_M_NS}}}f"):
        tags = [etree.QName(c).localname for c in frac if etree.QName(c).localname != "fPr"]
        if tags != ["num", "den"]:
            errors.append(f"m:f children out of schema order: {tags}")
    for rad in root.iter(f"{{{_M_NS}}}rad"):
        tags = [etree.QName(c).localname for c in rad if etree.QName(c).localname != "radPr"]
        if tags != ["deg", "e"]:
            errors.append(f"m:rad children out of schema order: {tags}")
    for nary in root.iter(f"{{{_M_NS}}}nary"):
        tags = [etree.QName(c).localname for c in nary if etree.QName(c).localname != "naryPr"]
        if tags != ["sub", "sup", "e"]:
            errors.append(f"m:nary children out of schema order: {tags}")


def _check_part_rels(zf: zipfile.ZipFile, names: set[str], part: str, errors: list[str]) -> None:
    rels_path = f"word/_rels/{posixpath.basename(part)}.rels"
    valid_ids: set[str] = set()
    if rels_path in names:
        valid_ids = {r.get("Id") for r in etree.fromstring(zf.read(rels_path)) if r.get("Id")}
    root = etree.fromstring(zf.read(part))
    for el in root.iter():
        for attr in ("id", "embed", "link"):
            rid = el.get(f"{{{_R_NS}}}{attr}")
            if rid is not None and rid not in valid_ids:
                errors.append(f"{part}: dangling relationship reference {attr}={rid!r}")


def _check_part_rels_and_ids(zf: zipfile.ZipFile, names: set[str], errors: list[str]) -> None:
    for rels_name in (n for n in names if n.endswith(".rels")):
        rels_xml = etree.fromstring(zf.read(rels_name))
        ids = [rel.get("Id") for rel in rels_xml if rel.get("Id")]
        if len(ids) != len(set(ids)):
            errors.append(f"{rels_name}: duplicate relationship Id")
    for part in (n for n in names if n.startswith("word/") and n.endswith(".xml")):
        _check_part_rels(zf, names, part, errors)


def _collect_part_ids(zf: zipfile.ZipFile, names: set[str], part: str, tag: str, errors: list[str]) -> set[str]:
    if part not in names:
        return set()
    root = etree.fromstring(zf.read(part))
    ids = [el.get(f"{{{_W_NS}}}id") for el in root.findall(f"{{{_W_NS}}}{tag}")]
    if len(ids) != len(set(ids)):
        errors.append(f"{part}: duplicate {tag} w:id")
    return {i for i in ids if i is not None}


def _check_doc_ids(zf: zipfile.ZipFile, names: set[str], doc_root: etree._Element, errors: list[str]) -> None:
    fn_ids = _collect_part_ids(zf, names, "word/footnotes.xml", "footnote", errors)
    for ref in doc_root.iter(f"{{{_W_NS}}}footnoteReference"):
        if ref.get(f"{{{_W_NS}}}id") not in fn_ids:
            errors.append(f"dangling footnoteReference id={ref.get(f'{{{_W_NS}}}id')!r}")
    cm_ids = _collect_part_ids(zf, names, "word/comments.xml", "comment", errors)
    for tag in ("commentReference", "commentRangeStart", "commentRangeEnd"):
        for el in doc_root.iter(f"{{{_W_NS}}}{tag}"):
            if el.get(f"{{{_W_NS}}}id") not in cm_ids:
                errors.append(f"dangling {tag} id={el.get(f'{{{_W_NS}}}id')!r}")
    starts = [el.get(f"{{{_W_NS}}}id") for el in doc_root.iter(f"{{{_W_NS}}}bookmarkStart")]
    ends = {el.get(f"{{{_W_NS}}}id") for el in doc_root.iter(f"{{{_W_NS}}}bookmarkEnd")}
    if len(starts) != len(set(starts)):
        errors.append("word/document.xml: duplicate bookmarkStart w:id")
    for bm_id in starts:
        if bm_id not in ends:
            errors.append(f"word/document.xml: bookmarkStart id={bm_id!r} missing bookmarkEnd")


def check_word_xml_validity(path: str) -> ValidationResult:
    result = ValidationResult()
    with zipfile.ZipFile(path) as zf:
        names = set(zf.namelist())
        if "word/document.xml" not in names:
            return result
        _check_part_rels_and_ids(zf, names, result.errors)
        doc_root = etree.fromstring(zf.read("word/document.xml"))
        for sect_pr in doc_root.iter(f"{{{_W_NS}}}sectPr"):
            _check_order(sect_pr, _SECT_RANK, "w:sectPr", result.errors)
        for tr_pr in doc_root.iter(f"{{{_W_NS}}}trPr"):
            _check_order(tr_pr, _TRPR_RANK, "w:trPr", result.errors)
        _check_omml(doc_root, result.errors)
        _check_doc_ids(zf, names, doc_root, result.errors)
    return result


def validate_docx(path: str) -> ValidationResult:
    combined = ValidationResult()
    for check in (check_package_integrity, check_xml_wellformed, check_roundtrip_open, check_word_xml_validity):
        r = check(path)
        combined.errors.extend(r.errors)
        combined.warnings.extend(r.warnings)
        if check in (check_package_integrity, check_xml_wellformed) and not r.ok:
            # a broken package or malformed XML makes the remaining checks meaningless/unsafe to run
            break
    return combined


if __name__ == "__main__":
    import sys

    if len(sys.argv) != 2:
        print("usage: python validate.py <path-to-docx>")
        raise SystemExit(2)

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")  # Windows consoles are not always UTF-8
    outcome = validate_docx(sys.argv[1])
    for w in outcome.warnings:
        print(f"WARNING: {w}")
    for e in outcome.errors:
        print(f"ERROR: {e}")
    print("OK" if outcome.ok else "FAILED")
    raise SystemExit(0 if outcome.ok else 1)
