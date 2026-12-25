"""Small Markdown/mistune token helpers for dsl/content_ir.py."""

from __future__ import annotations

import html
import re

_COMMENT_AUTHOR_RE = re.compile(r'^author=(?:"([^"]*)"|(\S+))(?:\s+(.*))?$', re.DOTALL)


def _find_closing_dollar(value: str, start: int) -> int:
    end = value.find("$", start)
    if end == -1 or end == start or value[end - 1].isspace():
        return -1
    after = value[end + 1] if end + 1 < len(value) else ""
    return -1 if after.isdigit() else end


def _append_text_part(parts: list[dict], chunk: str, *, bold: bool, italic: bool, link: str | None) -> None:
    if not chunk:
        return
    if (
        parts
        and "text" in parts[-1]
        and parts[-1].get("bold") == bold
        and parts[-1].get("italic") == italic
        and parts[-1].get("link") == link
    ):
        parts[-1]["text"] += chunk
        return
    part = {"text": chunk, "bold": bold, "italic": italic}
    if link:
        part["link"] = link
    parts.append(part)


def split_inline_math(value: str, *, bold=False, italic=False, link=None) -> list[dict]:
    """Split inline $...$ LaTeX equations from text without misreading currency."""
    parts: list[dict] = []
    pos, n = 0, len(value)
    while pos < n:
        start = value.find("$", pos)
        if start == -1 or start + 1 >= n:
            _append_text_part(parts, value[pos:], bold=bold, italic=italic, link=link)
            break
        if value[start + 1].isspace() or value[start + 1] == "$":
            end_lit = start + 1
            while end_lit < n and value[end_lit] == "$":
                end_lit += 1
            _append_text_part(parts, value[pos:end_lit], bold=bold, italic=italic, link=link)
            pos = end_lit
            continue
        end = _find_closing_dollar(value, start + 1)
        if end == -1:
            _append_text_part(parts, value[pos : start + 1], bold=bold, italic=italic, link=link)
            pos = start + 1
            continue
        _append_text_part(parts, value[pos:start], bold=bold, italic=italic, link=link)
        parts.append({"equation": value[start + 1 : end]})
        pos = end + 1
    return parts


def parse_comment_args(args: str) -> dict:
    stripped = args.strip()
    m = _COMMENT_AUTHOR_RE.match(stripped)
    if m:
        author = m.group(1) if m.group(1) is not None else m.group(2)
        return {"comment": (m.group(3) or "").strip(), "author": author}
    return {"comment": stripped, "author": ""}


def extract_display_equation(children: list[dict]) -> str | None:
    if not children or any(c["type"] not in ("text", "softbreak") for c in children):
        return None
    raw = "".join(" " if c["type"] == "softbreak" else html.unescape(c["raw"]) for c in children).strip()
    if raw.startswith("$$") and raw.endswith("$$") and len(raw) > 4 and "$$" not in raw[2:-2]:
        return raw[2:-2].strip()
    return None


def table_rows(table_token: dict, inline_fn) -> list[list[list[dict]]]:
    rows = []
    for section in table_token["children"]:
        if section["type"] == "table_head":
            rows.append([inline_fn(cell["children"]) for cell in section["children"]])
        elif section["type"] == "table_body":
            for row in section["children"]:
                rows.append([inline_fn(cell["children"]) for cell in row["children"]])
    return rows


def list_items(list_token: dict, inline_fn, error_cls, level: int = 0) -> list[dict]:
    """Flatten a (nested) list token into [{"level", "ordered", "parts", "list_id"}]."""
    attrs = list_token.get("attrs", {})
    ordered = bool(attrs.get("ordered"))
    list_id = id(list_token)
    items: list[dict] = []
    for item in list_token["children"]:
        seen_text = False
        for block in item["children"]:
            if block["type"] in ("block_text", "paragraph"):
                if seen_text:
                    raise error_cls("a list item can hold one paragraph; split it into separate items")
                seen_text = True
                items.append({"level": level, "ordered": ordered, "list_id": list_id,
                              "start": attrs.get("start", 1), "parts": inline_fn(block["children"])})
            elif block["type"] == "list":
                items.extend(list_items(block, inline_fn, error_cls, level + 1))
            elif block["type"] != "blank_line":
                raise error_cls(f"unsupported content inside a list item: {block['type']!r}")
    return items
