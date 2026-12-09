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
            declared = _declared_content_type_paths(zf.read("[Content_Types].xml"), names)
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


def _declared_content_type_paths(content_types_xml: bytes, all_names: set[str]) -> dict:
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


def validate_docx(path: str) -> ValidationResult:
    combined = ValidationResult()
    for check in (check_package_integrity, check_xml_wellformed, check_roundtrip_open):
        r = check(path)
        combined.errors.extend(r.errors)
        combined.warnings.extend(r.warnings)
        if check is check_package_integrity and not r.ok:
            # a broken package makes the remaining checks meaningless/unsafe to run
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
