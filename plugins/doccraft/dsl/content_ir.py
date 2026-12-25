"""Parses the doccraft content IR (see reference/content-ir.md) into DocumentBuilder
calls. YAML frontmatter for document/archetype metadata; the body is plain Markdown
(headings, paragraphs, lists, GFM tables, images) parsed via mistune's AST mode, with a small,
explicit set of HTML-comment directives for what plain Markdown can't express (panels,
captions, live cross-references, section-boundary markers). No custom AST extensions --
directives are handled by walking mistune's own token stream, since mistune already
emits HTML comments (block-level and inline) as distinct, cleanly-separated tokens.

One rule governs this module: content is never dropped silently. Anything it cannot
render raises ContentIRError.
"""

from __future__ import annotations

import difflib
import html
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote

import mistune
import yaml

from . import _markdown
from .document import DocumentBuilder
from .equations import EquationError
from .panels import PANEL_VARIANTS

ARCHETYPE_DEFAULTS = {
    "consulting_report": {"toc": True, "summary_mode": "executive_summary", "heading_numbering": "named_only"},
    "academic_report": {"toc": True, "summary_mode": "abstract", "heading_numbering": "named_only"},
    "whitepaper": {"toc": True, "summary_mode": "abstract", "heading_numbering": "named_only"},
    "technical_report": {"toc": True, "summary_mode": "executive_summary", "heading_numbering": "named_only"},
    "memo": {"toc": False, "summary_mode": "none", "heading_numbering": "named_only"},
    "decision_memo": {"toc": False, "summary_mode": "none", "heading_numbering": "named_only"},
    "executive_brief": {"toc": False, "summary_mode": "none", "heading_numbering": "named_only"},
}

REQUIRED_FIELDS = ("archetype", "title")

# one-page-style genres: no cover page numbering furniture unless asked for
_SHORT_ARCHETYPES = ("memo", "decision_memo", "executive_brief")
_TEXT_FIELDS = ("title", "subtitle", "category_label", "author", "date", "memo_to", "memo_from",
                "memo_subject", "running_header")

_FRONTMATTER_RE = re.compile(r"\A---\s*\n(.*?\n)---\s*\n(.*)\Z", re.DOTALL)
_DIRECTIVE_RE = re.compile(r"^<!--\s*(/)?([a-zA-Z_]+)(\s*:)?\s*((?:(?!-->).)*?)\s*-->\s*$", re.DOTALL)
_DIRECTIVE_NAMES = frozenset({"body", "appendix", "panel", "landscape", "caption", "ref", "footnote", "comment"})
_APPENDIX_ARGS_RE = re.compile(r'^([A-Za-z])\s+"([^"]*)"$')
_KV_RE = re.compile(r"(\w+)=(\S+)")


class ContentIRError(ValueError):
    pass


def parse_frontmatter(text: str) -> tuple[dict, str]:
    # Windows editors often save a byte-order mark and CRLF line endings
    text = text.lstrip("\ufeff").replace("\r\n", "\n")
    m = _FRONTMATTER_RE.match(text)
    if not m:
        raise ContentIRError("document must start with a YAML frontmatter block (--- ... ---)")
    raw_yaml, body = m.group(1), m.group(2)
    metadata = yaml.safe_load(raw_yaml) or {}
    if not isinstance(metadata, dict):
        raise ContentIRError("frontmatter must be a YAML mapping")
    for field_name in REQUIRED_FIELDS:
        if field_name not in metadata:
            raise ContentIRError(f"frontmatter is missing required field '{field_name}'")
    # YAML turns an unquoted 2026-01-31 into a date object; everything printed is text
    for key in _TEXT_FIELDS:
        value = metadata.get(key)
        if value is not None and not isinstance(value, (str, bool)):
            metadata[key] = str(value)
    return metadata, body


def apply_archetype_defaults(metadata: dict) -> dict:
    archetype = metadata["archetype"]
    if archetype not in ARCHETYPE_DEFAULTS:
        raise ContentIRError(
            f"unknown archetype '{archetype}'. Available: {', '.join(sorted(ARCHETYPE_DEFAULTS))}"
        )
    merged = {
        "theme": "default",
        "page_numbers": archetype not in _SHORT_ARCHETYPES,
        **ARCHETYPE_DEFAULTS[archetype],
        **metadata,
    }
    return merged


@dataclass
class _Directive:
    closing: bool
    name: str
    args: str


def _parse_directive(raw_html: str) -> _Directive | None:
    m = _DIRECTIVE_RE.match(raw_html.strip())
    if not m:
        return None
    closing, name, colon, args = m.groups()
    lowered = name.lower()
    is_known = lowered in _DIRECTIVE_NAMES or bool(
        difflib.get_close_matches(lowered, _DIRECTIVE_NAMES, n=1, cutoff=0.75)
    )
    if not (closing or colon or is_known):
        return None
    return _Directive(closing=bool(closing), name=name, args=args)


def _inline_parts(children: list[dict], *, bold=False, italic=False, link=None) -> list[dict]:
    """Walk inline tokens into DocumentBuilder.write_parts()'s run-spec shape. Every
    text-bearing token is kept; inline directives become {"ref"}, {"footnote"}, {"comment"}."""
    parts: list[dict] = []

    def text(value: str, **extra) -> None:
        part = {"text": value, "bold": bold, "italic": italic, **extra}
        if link:
            part["link"] = link
        parts.append(part)

    for child in children:
        t = child["type"]
        if t == "text":
            parts.extend(_markdown.split_inline_math(html.unescape(child["raw"]), bold=bold, italic=italic, link=link))
        elif t == "softbreak":
            text(" ")  # a hard-wrapped source line is still one paragraph
        elif t == "linebreak":
            parts.append({"br": True})
        elif t == "codespan":
            text(child["raw"], code=True)
        elif t == "strong":
            parts.extend(_inline_parts(child["children"], bold=True, italic=italic, link=link))
        elif t == "emphasis":
            parts.extend(_inline_parts(child["children"], bold=bold, italic=True, link=link))
        elif t == "link":
            parts.extend(_inline_parts(child["children"], bold=bold, italic=italic, link=child["attrs"]["url"]))
        elif t == "inline_html":
            raw = child["raw"].strip()
            directive = _parse_directive(child["raw"])
            if directive and directive.name in ("ref", "footnote") and not directive.closing:
                parts.append({directive.name: directive.args})
            elif directive and directive.name == "comment" and not directive.closing:
                parts.append(_markdown.parse_comment_args(directive.args))
            elif directive:
                raise ContentIRError(f"unrecognized or out-of-place inline directive: {raw[:60]!r}")
            elif re.match(r"^<br\s*/?>$", raw, re.IGNORECASE):
                parts.append({"br": True})
            elif not raw.startswith("<!--"):
                raise ContentIRError(f"raw HTML is not supported: {raw[:60]!r}")
        elif t == "image":
            raise ContentIRError("an image must stand alone in its own paragraph, followed by its caption block")
        elif "children" in child:
            parts.extend(_inline_parts(child["children"], bold=bold, italic=italic, link=link))
        elif "raw" in child:
            text(child["raw"])
    return parts


def _plain_text(children: list[dict]) -> str:
    """Text only, for places that cannot hold formatting (headings, alt text)."""
    out = []
    for part in _inline_parts(children):
        for key in ("ref", "equation", "footnote", "comment"):
            if key in part:
                raise ContentIRError(f"{key} cannot go in a heading or alt text")
        out.append(" " if part.get("br") else part["text"])
    return "".join(out)


def _table_rows(table_token: dict) -> list[list[list[dict]]]:
    return _markdown.table_rows(table_token, _inline_parts)


def _list_items(list_token: dict) -> list[dict]:
    return _markdown.list_items(list_token, _inline_parts, ContentIRError)


def _list_items(list_token: dict, level: int = 0) -> list[dict]:
    """Flatten a (nested) list token into [{"level", "ordered", "parts", "list_id"}]."""
    attrs = list_token.get("attrs", {})
    ordered = bool(attrs.get("ordered"))
    list_id = id(list_token)  # each Markdown list gets its own numbering sequence
    items: list[dict] = []
    for item in list_token["children"]:
        seen_text = False
        for block in item["children"]:
            if block["type"] in ("block_text", "paragraph"):
                if seen_text:
                    raise ContentIRError("a list item can hold one paragraph; split it into separate items")
                seen_text = True
                items.append({"level": level, "ordered": ordered, "list_id": list_id,
                              "start": attrs.get("start", 1), "parts": _inline_parts(block["children"])})
            elif block["type"] == "list":
                items.extend(_list_items(block, level + 1))
            elif block["type"] != "blank_line":
                raise ContentIRError(f"unsupported content inside a list item: {block['type']!r}")
    return items


def _kv_args(args: str) -> dict[str, str]:
    return dict(_KV_RE.findall(args))


class _Walker:
    def __init__(self, builder: DocumentBuilder, metadata: dict, base_dir: Path | None = None):
        self.builder = builder
        self.metadata = metadata
        self.base_dir = base_dir
        self.summary_mode = metadata.get("summary_mode", "none")
        self.has_front_matter = bool(
            self.summary_mode != "none" or metadata.get("toc")
            or metadata.get("list_of_figures") or metadata.get("list_of_tables")
        )
        self.before_body = self.has_front_matter
        self.body_started = False
        self.summary_started = False

    def run(self, tokens: list[dict]) -> None:
        i = 0
        n = len(tokens)
        while i < n:
            token = tokens[i]

            if token["type"] in ("blank_line", "thematic_break"):
                i += 1
                continue

            if token["type"] == "block_html":
                directive = _parse_directive(token["raw"])
                if directive is None:
                    if not token["raw"].strip().startswith("<!--"):
                        raise ContentIRError(f"raw HTML is not supported: {token['raw'].strip()[:60]!r}")
                    i += 1  # an ordinary comment
                    continue
                if directive.name == "body" and not directive.closing:
                    if self.body_started:
                        raise ContentIRError("duplicate <!-- body --> directive")
                    self.body_started = True
                    # a memo with nothing in front of the body must not be split in two
                    if self.has_front_matter or self.metadata["archetype"] not in _SHORT_ARCHETYPES:
                        self.builder.start_body_section()
                    self.before_body = False
                    i += 1
                    continue
                if directive.name == "appendix" and not directive.closing:
                    m = _APPENDIX_ARGS_RE.match(directive.args)
                    if not m:
                        raise ContentIRError(f'malformed appendix directive: {token["raw"]!r} (expected LETTER "TITLE")')
                    self.builder.start_appendix(m.group(1), m.group(2))
                    i += 1
                    continue
                if directive.name == "panel" and not directive.closing:
                    self._open_summary()
                    i = self._consume_panel(tokens, i)
                    continue
                if directive.name == "landscape" and not directive.closing:
                    self._open_summary()
                    i = self._consume_landscape(tokens, i)
                    continue
                if directive.name == "caption":
                    raise ContentIRError(
                        "a <!-- caption: ... --> directive must immediately follow a table or image, "
                        f"found one with no preceding content at: {token['raw']!r}"
                    )
                raise ContentIRError(f"unrecognized or out-of-place directive: {token['raw']!r}")

            if token["type"] == "table":
                self._open_summary()
                i = self._consume_table(tokens, i)
                continue

            if token["type"] == "list":
                self._open_summary()
                self.builder.add_list(_list_items(token))
                i += 1
                continue

            if token["type"] == "paragraph":
                self._open_summary()
                if len(token["children"]) == 1 and token["children"][0]["type"] == "image":
                    i = self._consume_image(tokens, i)
                    continue
                display_latex = _markdown.extract_display_equation(token["children"])
                if display_latex is not None:
                    self.builder.add_equation(display_latex, display=True)
                else:
                    self.builder.add_rich_paragraph(_inline_parts(token["children"]))
                i += 1
                continue

            if token["type"] == "heading":
                # before the body marker the summary block writes its own heading, so a
                # writer-provided one there is intentionally not repeated
                if not (self.before_body and self.summary_mode != "none"):
                    self.builder.add_heading(_plain_text(token["children"]), level=token["attrs"]["level"])
                i += 1
                continue

            raise ContentIRError(f"unsupported top-level content: {token['type']!r}")

        if self.before_body:
            raise ContentIRError(
                "this document has front matter (toc, summary or list of figures/tables) but no "
                "<!-- body --> marker to say where the body starts"
            )

    def _open_summary(self) -> None:
        if self.before_body and self.summary_mode != "none" and not self.summary_started:
            self.builder.start_summary(mode=self.summary_mode)
            self.summary_started = True

    def _find_caption(self, tokens: list[dict], start: int) -> tuple[dict, list[dict], int] | None:
        """Look for `<!-- caption: KIND ... --> text <!-- /caption -->` starting at
        `start` (skipping blank lines). Returns (args, caption_parts, next_index)
        or None if there's no caption directive there."""
        i = start
        while i < len(tokens) and tokens[i]["type"] == "blank_line":
            i += 1
        if i >= len(tokens) or tokens[i]["type"] != "block_html":
            return None
        directive = _parse_directive(tokens[i]["raw"])
        if directive is None or directive.name != "caption" or directive.closing:
            return None
        kv = _kv_args(directive.args)
        i += 1
        caption_parts: list[dict] = []
        while i < len(tokens):
            t = tokens[i]
            if t["type"] == "block_html":
                closing = _parse_directive(t["raw"])
                if closing and closing.name == "caption" and closing.closing:
                    return kv, caption_parts, i + 1
                raise ContentIRError(f"unclosed <!-- caption --> directive before {t['raw']!r}")
            if t["type"] == "paragraph":
                if caption_parts:
                    caption_parts.append({"text": " "})
                caption_parts.extend(_inline_parts(t["children"]))
            elif t["type"] != "blank_line":
                raise ContentIRError(f"unsupported content inside a caption: {t['type']!r}")
            i += 1
        raise ContentIRError("<!-- caption --> directive was never closed with <!-- /caption -->")

    def _consume_table(self, tokens: list[dict], i: int) -> int:
        rows = _table_rows(tokens[i])
        caption = self._find_caption(tokens, i + 1)
        if caption is None:
            self.builder.add_table_block(rows)
            return i + 1
        kv, caption_parts, next_i = caption
        self.builder.add_exhibit(
            lambda: self.builder.add_table_block(rows),
            caption_parts,
            track=kv.get("track", "Table"),
            bookmark_name=kv.get("id"),
        )
        return next_i

    def _consume_image(self, tokens: list[dict], i: int) -> int:
        image_token = tokens[i]["children"][0]
        alt_text = _plain_text(image_token["children"])
        url = image_token["attrs"]["url"]
        if not alt_text.strip():
            raise ContentIRError(f"image at {url!r} has no alt text (required, not optional)")
        caption = self._find_caption(tokens, i + 1)
        if caption is None:
            raise ContentIRError(f"image {url!r} has no <!-- caption: figure ... --> block -- every figure needs one")
        kv, caption_parts, next_i = caption
        if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", url):
            raise ContentIRError(f"remote image URLs are not supported (use a local file path): {url!r}")
        # mistune percent-encodes spaces, accents and Windows backslashes
        resolved_path = unquote(url)
        if self.base_dir is not None:
            resolved_path = str((self.base_dir / resolved_path).resolve())
        self.builder.add_figure(resolved_path, caption_parts, track=kv.get("track", "Figure"),
                                bookmark_name=kv.get("id"), alt_text=alt_text)
        return next_i

    def _consume_panel(self, tokens: list[dict], i: int) -> int:
        directive = _parse_directive(tokens[i]["raw"])
        variant = directive.args.strip()
        if variant not in PANEL_VARIANTS:
            raise ContentIRError(f"unknown panel variant '{variant}'. Available: {', '.join(PANEL_VARIANTS)}")
        i += 1
        body_lines: list[dict] = []
        numbering: dict = {}
        while i < len(tokens):
            t = tokens[i]
            if t["type"] == "block_html":
                closing = _parse_directive(t["raw"])
                if closing and closing.name == "panel" and closing.closing:
                    self.builder.add_variant_panel(variant, body_lines or [""])
                    return i + 1
                raise ContentIRError(f"directives cannot nest inside a panel: {t['raw']!r}")
            if t["type"] == "paragraph":
                body_lines.append({"parts": _inline_parts(t["children"])})
            elif t["type"] == "list":
                for item in _list_items(t):
                    style, num_id = self.builder.list_style_and_num_id(item, numbering)
                    entry: dict = {"parts": item["parts"], "style": style}
                    if num_id is not None:
                        entry["num_id"] = num_id
                    body_lines.append(entry)
            elif t["type"] != "blank_line":
                raise ContentIRError(f"unsupported content inside a panel: {t['type']!r}")
            i += 1
        raise ContentIRError("<!-- panel --> directive was never closed with <!-- /panel -->")

    def _consume_landscape(self, tokens: list[dict], i: int) -> int:
        i += 1
        while i < len(tokens) and tokens[i]["type"] == "blank_line":
            i += 1
        if i >= len(tokens) or tokens[i]["type"] != "table":
            raise ContentIRError("<!-- landscape --> must wrap exactly one table (and its optional caption)")
        rows = _table_rows(tokens[i])
        i += 1
        caption = self._find_caption(tokens, i)
        if caption is not None:
            i = caption[2]
        while i < len(tokens) and tokens[i]["type"] == "blank_line":
            i += 1
        closing = _parse_directive(tokens[i]["raw"]) if i < len(tokens) and tokens[i]["type"] == "block_html" else None
        if not (closing and closing.name == "landscape" and closing.closing):
            raise ContentIRError("<!-- landscape --> block was never closed with <!-- /landscape -->")
        if caption is None:
            self.builder.add_landscape_table(rows)
        else:
            kv, caption_parts, _ = caption
            self.builder.add_landscape_table(rows, caption=caption_parts, track=kv.get("track", "Table"),
                                             bookmark_name=kv.get("id"))
        return i + 1


def build_document_from_ir(text: str, *, base_dir: str | Path | None = None) -> DocumentBuilder:
    """base_dir: directory relative image paths resolve against (typically the source
    .md file's own directory). Left as None, image paths are passed through to
    python-docx unresolved (relative to the process's own cwd) -- fine for a caller
    that already deals in absolute paths, fragile otherwise. A remote URL (scheme://...)
    raises ContentIRError, since fetching a remote image is out of scope."""
    metadata, body = parse_frontmatter(text)
    metadata = apply_archetype_defaults(metadata)

    if metadata.get("heading_numbering") == "decimal":
        raise ContentIRError(
            "heading_numbering: decimal is not yet supported by the theme's numbering "
            "definitions -- use named_only"
        )

    builder = DocumentBuilder(
        theme_name=metadata.get("theme", "default"),
        page_size=metadata.get("page_size"),
        caption_size_pt=metadata.get("caption_size"),
        body_font=metadata.get("body_font"),
        body_size_pt=metadata.get("body_size"),
        line_spacing=metadata.get("line_spacing"),
    )
    is_memo = metadata["archetype"] in ("memo", "decision_memo")

    if is_memo:
        # research/document-archetypes-research.md S3: "No cover page, no TOC, no
        # title page -- the single most universal identifying feature of the memo
        # genre." A real bug found via the document-types battery (2026-09-16): every
        # archetype was unconditionally getting a full cover page, including memos,
        # which produced an extraneous title page Word memos never have.
        if metadata.get("memo_to"):
            builder.add_memo_header(
                to=metadata["memo_to"],
                from_=metadata.get("memo_from", ""),
                date=metadata.get("date", ""),
                subject=metadata.get("memo_subject", ""),
            )
        else:
            # decision_memo without a header block (the HKS policy-memo model, S6:
            # "no To/From/Date header at all, just a title and body") -- still needs
            # the title rendered somewhere, just not as a full cover page.
            builder.add_heading(metadata["title"], level=1)
    else:
        builder.add_cover_page(
            metadata["title"],
            subtitle=metadata.get("subtitle"),
            category_label=metadata.get("category_label"),
            author=metadata.get("author"),
            date=metadata.get("date"),
        )

    # before any section break, so every later section inherits it
    if metadata.get("page_numbers") or metadata.get("running_header"):
        builder.set_running_header_footer(
            title=metadata.get("running_header") or "",
            page_numbers=bool(metadata.get("page_numbers")),
        )

    if metadata.get("toc"):
        builder.add_toc()

    if metadata.get("list_of_figures"):
        builder.add_list_of("Figure")
    if metadata.get("list_of_tables"):
        builder.add_list_of("Table")

    md = mistune.create_markdown(renderer=None, plugins=["table"])
    tokens = md(body)

    walker = _Walker(builder, metadata, base_dir=Path(base_dir) if base_dir else None)
    try:
        walker.run(tokens)
    except EquationError as exc:
        raise ContentIRError(str(exc)) from exc

    return builder
