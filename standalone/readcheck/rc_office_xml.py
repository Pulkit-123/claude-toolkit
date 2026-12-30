"""Hidden-text scan of DOCX, PPTX and XLSX XML. Text that never reaches the PDF is found here."""
import posixpath
import re
import xml.etree.ElementTree as ET
import zipfile
import zlib

from rc_core import CheckError, Finding

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
S = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
PKG = "{http://schemas.openxmlformats.org/package/2006/relationships}"
WHITE = "white font (the page image decides whether it is visible)"
TINY = "font size 2 pt or less"


def load_xml(z, name):
    """Parse one XML part, or None if it is absent. Files with DTDs or entities are refused."""
    if name not in z.namelist():
        return None
    data = z.read(name)
    if re.search(rb"<!DOCTYPE|<!ENTITY", data):
        raise CheckError(f"{name} has a DTD or entity declaration; readcheck refuses to parse it")
    try:
        return ET.fromstring(data)
    except ET.ParseError:
        raise CheckError(f"{name} is damaged XML; the file may be corrupt") from None


def is_on(el, key):
    """True when a toggle element is present and not switched off (w:vanish, hidden="1")."""
    return el is not None and (el.get(key) or "1").lower() not in ("0", "false", "off")


def near_white(value):
    value = (value or "")[-6:]
    if not re.fullmatch(r"[0-9A-Fa-f]{6}", value):
        return False
    return all(int(value[i:i + 2], 16) >= 0xF0 for i in (0, 2, 4))


def to_int(value, default=None):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def join_text(el, tag):
    return "".join(node.text or "" for node in el.iter(tag))


def numbered_parts(z, pattern):
    parts = []
    for name in z.namelist():
        match = re.fullmatch(pattern, name)
        if match:
            parts.append((int(match.group(1)), name))
    return sorted(parts)


def scan_docx(z):
    root = load_xml(z, "word/document.xml")
    if root is None:
        raise CheckError("not a Word document: word/document.xml is missing")
    found = []
    for number, run_el in enumerate(root.iter(W + "r"), 1):
        text = join_text(run_el, W + "t")
        flag = docx_flag(run_el.find(W + "rPr"))
        if flag and text.strip():
            found.append(Finding(flag[1], f"text run {number}", flag[0], text))
    return found + docx_comments(z)


def docx_flag(rpr):
    """(reason, kind) for a Word run's formatting, or None."""
    if rpr is None:
        return None
    if is_on(rpr.find(W + "vanish"), W + "val"):
        return "hidden text (Word 'hidden' attribute)", "hidden"
    if is_on(rpr.find(W + "webHidden"), W + "val"):
        return "hidden web text (Word 'hidden' attribute)", "hidden"
    size = rpr.find(W + "sz")
    if size is not None and to_int(size.get(W + "val"), 99) <= 4:  # half-points
        return TINY, "hidden"
    color = rpr.find(W + "color")
    if color is not None and near_white(color.get(W + "val")):
        return WHITE, "info"
    return None


def docx_comments(z):
    root = load_xml(z, "word/comments.xml")
    if root is None:
        return []
    found = []
    for comment in root.iter(W + "comment"):
        text = join_text(comment, W + "t")
        if text.strip():
            where = f"comment {comment.get(W + 'id', '?')}"
            found.append(Finding("note", where, "comment, not visible on the page", text))
    return found


def scan_pptx(z):
    pres = load_xml(z, "ppt/presentation.xml")
    if pres is None:
        raise CheckError("not a PowerPoint file: ppt/presentation.xml is missing")
    size = pres.find(P + "sldSz")
    width = to_int(size.get("cx")) if size is not None else None
    height = to_int(size.get("cy")) if size is not None else None
    found = []
    for number, name in numbered_parts(z, r"ppt/slides/slide(\d+)\.xml"):
        root = load_xml(z, name)
        if root is None:
            raise CheckError(f"{name} is missing from the file; it may be corrupt")
        where = f"slide {number}"
        if root.get("show") == "0":
            found.append(Finding("hidden", where, "hidden slide", join_text(root, A + "t")))
        found += pptx_shape_findings(root, where, width, height)
        found += pptx_run_findings(root, where)
        found += alt_text_notes(root, where)
    for number, name in numbered_parts(z, r"ppt/notesSlides/notesSlide(\d+)\.xml"):
        notes = load_xml(z, name)
        text = join_text(notes, A + "t") if notes is not None else ""
        if text.strip():
            found.append(Finding("note", f"notes part {number}", "speaker notes, not visible on the page", text))
    return found


def pptx_shape_findings(root, where, width, height):
    """Shapes placed partly or wholly off the slide are never printed."""
    if width is None or height is None:
        return []
    found = []
    for shape in root.iter():
        if shape.tag not in (P + "sp", P + "pic"):
            continue
        box = shape_box(shape)
        if box and off_slide(box, width, height):
            text = join_text(shape, A + "t") or "[picture]"
            found.append(Finding("hidden", where, "shape placed outside the slide", text))
    return found


def shape_box(shape):
    """(x, y, cx, cy) of a shape's transform, or None when it has none."""
    xfrm = shape.find(f".//{A}xfrm")
    off = xfrm.find(A + "off") if xfrm is not None else None
    ext = xfrm.find(A + "ext") if xfrm is not None else None
    if off is None or ext is None:
        return None
    return (to_int(off.get("x"), 0), to_int(off.get("y"), 0),
            to_int(ext.get("cx"), 0), to_int(ext.get("cy"), 0))


def off_slide(box, width, height):
    x, y, cx, cy = box
    return x < 0 or y < 0 or x + cx > width or y + cy > height


def pptx_run_findings(root, where):
    found = []
    for run_el in root.iter(A + "r"):
        text = join_text(run_el, A + "t")
        flag = pptx_flag(run_el.find(A + "rPr"))
        if flag and text.strip():
            found.append(Finding(flag[1], where, flag[0], text))
    return found


def pptx_flag(rpr):
    if rpr is None:
        return None
    size = to_int(rpr.get("sz"))
    if size is not None and size <= 200:  # hundredths of a point
        return TINY, "hidden"
    fill = rpr.find(f"{A}solidFill/{A}srgbClr")
    if fill is not None and near_white(fill.get("val")):
        return WHITE, "info"
    return None


def alt_text_notes(root, where):
    return [
        Finding("note", where, "alt text, not visible on the page", node.get("descr"))
        for node in root.iter(P + "cNvPr")
        if (node.get("descr") or "").strip()
    ]


def scan_xlsx(z):
    wb = load_xml(z, "xl/workbook.xml")
    if wb is None:
        raise CheckError("not an Excel file: xl/workbook.xml is missing")
    targets = sheet_targets(z)
    strings = shared_strings(z)
    white = white_style_ids(z)
    found = []
    for sheet in wb.iter(S + "sheet"):
        path = targets.get(sheet.get(R + "id"))
        root = load_xml(z, path) if path else None
        if root is not None:
            found += sheet_findings(root, sheet.get("name", "?"), sheet.get("state", "visible"), strings, white)
    return found


def sheet_targets(z):
    rels = load_xml(z, "xl/_rels/workbook.xml.rels")
    if rels is None:
        return {}
    targets = {}
    for rel in rels.iter(PKG + "Relationship"):
        target = rel.get("Target", "")
        raw = target.lstrip("/") if target.startswith("/") else "xl/" + target
        targets[rel.get("Id")] = posixpath.normpath(raw)
    return targets


def shared_strings(z):
    root = load_xml(z, "xl/sharedStrings.xml")
    if root is None:
        return []
    return [join_text(si, S + "t") for si in root.iter(S + "si")]


def white_style_ids(z):
    """Cell style numbers whose font colour is white."""
    styles = load_xml(z, "xl/styles.xml")
    fonts = styles.find(S + "fonts") if styles is not None else None
    xfs = styles.find(S + "cellXfs") if styles is not None else None
    if fonts is None or xfs is None:
        return set()
    white_fonts = {
        index for index, font in enumerate(fonts)
        if any(near_white(color.get("rgb")) for color in font.iter(S + "color"))
    }
    return {index for index, xf in enumerate(xfs) if to_int(xf.get("fontId"), -1) in white_fonts}


def sheet_findings(root, name, state, strings, white):
    hidden_cols = hidden_column_numbers(root)
    found = []
    for row in root.iter(S + "row"):
        for cell in row.iter(S + "c"):
            text = cell_text(cell, strings)
            if not text.strip():
                continue
            ref = cell.get("r", "?")
            where = f"sheet '{name}' cell {ref}"
            reason = xlsx_reason(state, is_on(row, "hidden"), column_number(ref) in hidden_cols)
            if reason:
                found.append(Finding("hidden", where, reason, text))
            if to_int(cell.get("s")) in white:
                found.append(Finding("info", where, WHITE, text))
    return found


def xlsx_reason(state, row_hidden, col_hidden):
    if state != "visible":
        return f"hidden sheet ({state})"
    if row_hidden:
        return "hidden row"
    if col_hidden:
        return "hidden column"
    return None


def hidden_column_numbers(root):
    hidden = set()
    for col in root.iter(S + "col"):
        if is_on(col, "hidden"):
            hidden.update(range(to_int(col.get("min"), 0), to_int(col.get("max"), 0) + 1))
    return hidden


def column_number(ref):
    match = re.match(r"[A-Z]+", ref or "")
    number = 0
    for letter in (match.group(0) if match else ""):
        number = number * 26 + ord(letter) - 64
    return number


def cell_text(cell, strings):
    kind = cell.get("t")
    if kind == "inlineStr":
        return join_text(cell, S + "t")
    value = cell.find(S + "v")
    raw = value.text if value is not None and value.text else ""
    if kind == "s":
        index = to_int(raw, -1)
        return strings[index] if 0 <= index < len(strings) else ""
    return raw


SCANNERS = {".docx": scan_docx, ".pptx": scan_pptx, ".xlsx": scan_xlsx}


def scan_office(path, ext):
    """Findings from the XML of one Office file. A non-zip or damaged file raises CheckError."""
    try:
        with zipfile.ZipFile(path) as z:
            return SCANNERS[ext](z)
    except (zipfile.BadZipFile, zlib.error, OSError):
        raise CheckError("cannot read this Office file; it may be corrupt, or encrypted. Re-save it and try again.") from None
