"""Word (.docx) scan and clean: text runs, rsids, authors, metadata parts."""

import re
import xml.dom.minidom
import zipfile
import zlib
from collections import Counter
from functools import partial
from xml.parsers.expat import ExpatError

from textclean_chars import CleanError, clean_chars

META_ACTION = {
    "docProps/core.xml fields": "cleared",
    "docProps/app.xml fields": "cleared",
    "docProps/custom.xml properties": "removed",
    "rsid attributes in word/*.xml": "removed",
    "settings.xml rsids block": "removed",
    "comment/change authors": "anonymised",
    "comment/change dates": "removed",
}


ENTITY = re.compile(r"&(#x[0-9A-Fa-f]+|#[0-9]+|amp|lt|gt|quot|apos);")


NAMED = {"amp": "&", "lt": "<", "gt": ">", "quot": '"', "apos": "'"}


TEXT_RUN = re.compile(r"(<(w:t|w:delText)(?:\s[^<>]*)?>)([^<]*)(</\2>)")


TAG = re.compile(r"<[^<>]*>")


RSID_ATTR = re.compile(r'\s+w:rsid[A-Za-z]*="[^"]*"')


DATE_ATTR = re.compile(r'\s+w:date="[^"]*"')


AUTHOR_ATTR = re.compile(r'\s(w|w15):author="([^"]*)"')


RSIDS_BLOCK = re.compile(r"<w:rsids>.*?</w:rsids>", re.DOTALL)


WORD_PART = re.compile(r"word/[^/]+\.xml$")


def _entity_char(m):
    body = m.group(1)
    if body.startswith("#x"):
        return chr(int(body.removeprefix("#x"), 16))
    if body.startswith("#"):
        return chr(int(body[1:]))
    return NAMED[body]


def _escape(text):
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _clean_run(m, keep_spaces, tally):
    plain = ENTITY.sub(_entity_char, m.group(3))
    cleaned, found = clean_chars(plain, keep_spaces, edge_keep=True)
    tally.update(found)
    if cleaned == plain:
        return m.group(0)
    return m.group(1) + _escape(cleaned) + m.group(4)


def _fix_tag(tag, meta):
    tag, n = RSID_ATTR.subn("", tag)
    meta["rsid attributes in word/*.xml"] += n
    tag, n = DATE_ATTR.subn("", tag)
    meta["comment/change dates"] += n

    def author(m):
        if m.group(2) != "Author":
            meta["comment/change authors"] += 1
        return f' {m.group(1)}:author="Author"'
    return AUTHOR_ATTR.sub(author, tag)


def _clean_word_xml(xml, keep_spaces, tally, meta):
    xml = TAG.sub(lambda m: _fix_tag(m.group(0), meta), xml)
    meta["settings.xml rsids block"] += len(RSIDS_BLOCK.findall(xml))
    xml = RSIDS_BLOCK.sub("", xml)
    return TEXT_RUN.sub(lambda m: _clean_run(m, keep_spaces, tally), xml)


def _element(name):
    """Regex for one whole XML element, with or without a namespace prefix."""
    return re.compile(
        rf"<(?:[\w.-]+:)?{name}(?=[\s/>])"
        rf"(?:[^>]*?/>|[^>]*>.*?</(?:[\w.-]+:)?{name}\s*>)", re.DOTALL)


CORE_FIELDS = ("creator", "lastModifiedBy", "title", "subject", "keywords",
               "description", "category", "revision", "created", "modified",
               "lastPrinted")


APP_FIELDS = ("Company", "Manager", "Application", "AppVersion", "Template",
              "TotalTime")


META_RULES = {
    "docProps/core.xml": ("docProps/core.xml fields",
                          [_element(f) for f in CORE_FIELDS]),
    "docProps/app.xml": ("docProps/app.xml fields",
                         [_element(f) for f in APP_FIELDS]),
    "docProps/custom.xml": ("docProps/custom.xml properties",
                            [_element("property")]),
}


def _clean_meta_xml(xml, patterns, meta, label):
    for pat in patterns:
        xml, n = pat.subn("", xml)
        meta[label] += n
    return xml


def _rewrite(data, fn):
    """Apply fn to an XML part; keep the original bytes when nothing changed."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as e:
        raise CleanError("an XML part is not UTF-8") from e
    new = fn(text)
    return data if new == text else new.encode("utf-8")


def transform_docx(parts, keep_spaces):
    tally, meta = Counter(), Counter()
    new = {}
    for name, data in parts.items():
        if name in META_RULES:
            label, pats = META_RULES[name]
            fixer = partial(_clean_meta_xml, patterns=pats, meta=meta,
                            label=label)
            new[name] = _rewrite(data, fixer)
        elif WORD_PART.match(name):
            fixer = partial(_clean_word_xml, keep_spaces=keep_spaces,
                            tally=tally, meta=meta)
            new[name] = _rewrite(data, fixer)
        else:
            new[name] = data
    rows = [{"section": "metadata", "item": label, "action": META_ACTION[label],
             "count": meta[label]} for label in META_ACTION if meta[label]]
    return new, tally, rows


def check_parts(parts):
    if "word/document.xml" not in parts:
        raise CleanError("not a Word document (no word/document.xml)")
    for name, data in parts.items():
        if name.endswith((".xml", ".rels")):
            try:
                xml.dom.minidom.parseString(data)
            except ExpatError as e:
                raise CleanError(f"corrupt .docx ({name} is not XML)") from e


def read_docx(path):
    try:
        zf = zipfile.ZipFile(path)
    except zipfile.BadZipFile as e:
        raise CleanError("corrupt .docx (not a zip package)") from e
    with zf:
        infos = zf.infolist()
        if any(i.flag_bits & 0x1 for i in infos):
            raise CleanError("encrypted .docx: cannot read it")
        try:
            parts = {i.filename: zf.read(i) for i in infos if not i.is_dir()}
        except (zipfile.BadZipFile, zlib.error, RuntimeError, EOFError) as e:
            raise CleanError("corrupt .docx (a part cannot be read)") from e
    check_parts(parts)
    return {"infos": infos, "parts": parts}


def write_docx(payload, dest):
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as zout:
        for info in payload["infos"]:
            if info.is_dir():
                continue
            zi = zipfile.ZipInfo(info.filename, date_time=info.date_time)
            zi.compress_type = zipfile.ZIP_DEFLATED
            zout.writestr(zi, payload["parts"][info.filename])
