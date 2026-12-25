"""DocumentBuilder: the DSL surface. Combines theme.py + fields.py + tables.py +
sections.py + panels.py into the shared primitives DESIGN.md and
research/document-archetypes-research.md's synthesis proposed -- cover_page, toc_block,
front_summary_block, appendix_block, exhibit_block, running_header_footer,
references_block, memo_header_block -- so nothing above this module ever touches raw
python-docx/oxml directly. That constraint is the point, same as slidecraft's dsl/core.py
docstring: it's what keeps the theme and field-construction discipline enforced
everywhere instead of hand-rolled per document.
"""

from __future__ import annotations

import re
import tempfile
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT, WD_SECTION_START
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.opc.constants import RELATIONSHIP_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Mm, Pt
from docx.text.run import Run

from . import equations as _equations
from . import fields as _fields
from . import footnotes as _footnotes
from . import panels as _panels
from . import sections as _sections
from . import tables as _tables
from .theme import Theme, load_theme

HEADING_STYLE = "Heading {level}"

PAGE_SIZES = {"letter": (Inches(8.5), Inches(11)), "a4": (Mm(210), Mm(297))}

# Word bookmark rules: starts with a letter, letters/digits/underscore, 40 characters
_BOOKMARK_RE = re.compile(r"^[A-Za-z]\w{0,39}$")

# exhibits up to this many rows are kept on one page with their caption
_KEEP_TOGETHER_MAX_ROWS = 20


DEFAULT_BODY_FONT = "Times New Roman"  # the default theme's font
BODY_STYLES = ("Normal", "Quote", "Intense Quote", "List Bullet", "List Number")
FONT_STYLES = BODY_STYLES + ("Title", "Subtitle", "TOC Heading", "Caption") + tuple(f"Heading {n}" for n in range(1, 10))
THEME_FONT_ATTRS = ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme")


def _set_literal_font(style, font_name: str) -> None:
    """Literal name on the style, with any theme font reference removed (a theme ref wins
    in Word, so the name alone would be ignored). Same reason as scripts/build_default_theme.py."""
    style.font.name = font_name
    rfonts = style.element.get_or_add_rPr().get_or_add_rFonts()
    for attr in THEME_FONT_ATTRS:
        rfonts.attrib.pop(qn(attr), None)


def _in_range(key, value, low, high, unit="") -> float:
    number = float(value)
    if not low <= number <= high:
        raise ValueError(f"{key} must be between {low} and {high}{unit}, got {value}")
    return number


class DocumentBuilder:
    def __init__(self, theme_name: str = "default", *, page_size: str | None = None,
                 caption_size_pt: float | None = None, body_font: str | None = None,
                 body_size_pt: float | None = None, line_spacing: float | None = None):
        self.theme: Theme = load_theme(theme_name)
        # python-docx loads the whole package into memory, so the temp copy can go at once
        with tempfile.TemporaryDirectory(prefix="doccraft_") as tmp:
            pkg_path = self.theme.build_package(Path(tmp) / "base.docx")
            self.document = Document(str(pkg_path))
        self._front_matter_section = self.document.sections[0]
        self._body_section = None
        self._seq_counts: dict[str, int] = {}
        self._labels: dict[str, str] = {}  # bookmark -> "Table 2"
        self._refs: list[tuple] = []  # (cached w:t element, bookmark)
        if caption_size_pt is not None:
            size = float(caption_size_pt)
            if not 6 <= size <= 24:
                raise ValueError(f"caption_size must be between 6 and 24 pt, got {caption_size_pt}")
            if "Caption" in [s.name for s in self.document.styles]:
                self.document.styles["Caption"].font.size = Pt(size)
        self.body_font = DEFAULT_BODY_FONT
        self._apply_body_settings(body_font, body_size_pt, line_spacing)
        if page_size:
            key = str(page_size).lower()
            if key not in PAGE_SIZES:
                raise ValueError(f"unknown page_size '{page_size}'. Available: {', '.join(PAGE_SIZES)}")
            section = self.document.sections[0]
            section.page_width, section.page_height = PAGE_SIZES[key]

    def _apply_body_settings(self, body_font, body_size_pt, line_spacing) -> None:
        """Only settings that were given change anything, so the house style stays the default."""
        if body_font is not None:
            self._set_body_font(body_font)
        if body_size_pt is not None:
            size = _in_range("body_size", body_size_pt, 6, 24, " pt")
            for style in self._styles(BODY_STYLES):
                style.font.size = Pt(size)
        if line_spacing is not None:
            spacing = _in_range("line_spacing", line_spacing, 1.0, 3.0)
            for style in self._styles(BODY_STYLES):
                style.paragraph_format.line_spacing = spacing

    def _set_body_font(self, body_font) -> None:
        if not isinstance(body_font, str) or not body_font.strip():
            raise ValueError(f"body_font must be a font name, got {body_font!r}")
        self.body_font = body_font.strip()
        for style in self._styles(FONT_STYLES):
            _set_literal_font(style, self.body_font)

    def _styles(self, names):
        """The named styles that this theme actually has."""
        present = {s.name for s in self.document.styles}
        return [self.document.styles[name] for name in names if name in present]

    # -- cover / front matter -------------------------------------------------

    def add_cover_page(
        self,
        title: str,
        *,
        subtitle: str | None = None,
        category_label: str | None = None,
        author: str | None = None,
        date: str | None = None,
    ) -> None:
        section = self._front_matter_section
        _sections.set_different_first_page(section, True)

        if category_label:
            p = self.document.add_paragraph(category_label.upper())
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.runs[0].bold = True

        title_p = self.document.add_paragraph(title, style="Title")
        title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER

        if subtitle:
            sub_p = self.document.add_paragraph(subtitle)
            sub_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            sub_p.runs[0].italic = True

        if author or date:
            meta = " | ".join(x for x in (author, date) if x)
            meta_p = self.document.add_paragraph(meta)
            meta_p.alignment = WD_ALIGN_PARAGRAPH.CENTER

        self.document.add_page_break()

    def add_toc(self, *, levels: str = "1-3", heading: str = "Table of Contents") -> None:
        self.add_heading(heading, level=1)
        toc_p = self.document.add_paragraph()
        _fields.add_toc_field(toc_p, levels=levels)
        self.document.add_page_break()

    def add_list_of(self, seq_name: str, *, heading: str | None = None) -> None:
        """List of Figures / List of Tables -- front-matter field scoped to one
        exhibit track (see fields.add_list_of_seq_field). heading defaults to
        'List of {seq_name}s' (e.g. 'List of Figures')."""
        heading = heading or f"List of {seq_name}s"
        self.add_heading(heading, level=1)
        p = self.document.add_paragraph()
        _fields.add_list_of_seq_field(p, seq_name)
        self.document.add_page_break()

    def start_summary(self, *, mode: str = "executive_summary") -> None:
        if mode not in ("abstract", "executive_summary"):
            raise ValueError("mode must be 'abstract' or 'executive_summary'")
        self.add_heading("Abstract" if mode == "abstract" else "Executive Summary", level=1)

    def add_summary_block(self, text: str, *, mode: str = "executive_summary") -> None:
        self.start_summary(mode=mode)
        for chunk in re.split(r"\n\s*\n", text.strip()):
            self.add_paragraph(chunk)

    def add_memo_header(self, *, to: str, from_: str, date: str, subject: str) -> None:
        for label, value in (("To", to), ("From", from_), ("Date", date), ("Subject", subject)):
            p = self.document.add_paragraph()
            run = p.add_run(f"{label}: ")
            run.bold = True
            p.add_run(value)
        self.document.add_paragraph()

    # -- pagination -------------------------------------------------------------

    def start_body_section(self, *, restart_page_number: bool = True) -> None:
        """Close front matter (roman numerals) and open the body section (arabic,
        restarting at 1) -- research/document-archetypes-research.md's most
        consistently corroborated cross-archetype convention. Call once, right before
        the first real body heading.

        Implementation note: python-docx's add_section() clones the CURRENT trailing
        section into a new FROZEN element (which becomes the earlier/front-matter
        section) and leaves the original element -- the one self._front_matter_section
        was wrapping -- as the trailing element going forward. So after this call,
        self._front_matter_section's OLD identity is now actually the body section;
        both references must be re-fetched fresh by index rather than trusted from
        before the call (see sections.py's insert_landscape_section for the same
        quirk, confirmed via a failing test during build).
        """
        self._drop_trailing_page_break()
        self.document.add_section(WD_SECTION_START.NEW_PAGE)
        # the newly frozen section is always second-to-last (inserted right before
        # whatever was already the trailing section), NOT necessarily index 0 -- using
        # -2/-1 stays correct even if this is called after other sections already
        # exist, not just in the single-section-so-far case this class currently uses.
        self._front_matter_section = self.document.sections[-2]
        self._body_section = self.document.sections[-1]
        # add_section() clones the whole previous sectPr, including several one-off
        # page decorations (titlePg, pgNumType/@start, ...) that shouldn't silently
        # carry into the body section -- see sections.reset_non_inheritable_section_
        # properties for the full list and why (found one property at a time via a
        # stress test before being generalized into one shared reset).
        _sections.reset_non_inheritable_section_properties(self._body_section)
        _sections.set_page_number_format(self._front_matter_section, fmt="lowerRoman")
        if restart_page_number:
            _sections.set_page_number_format(self._body_section, fmt="decimal", start=1)

    def _drop_trailing_page_break(self) -> None:
        """A page break immediately before a new-page section break leaves a blank page."""
        content = self._body_content()
        if not content or content[-1].tag != qn("w:p"):
            return
        last = content[-1]
        breaks = [b for b in last.iter(qn("w:br")) if b.get(qn("w:type")) == "page"]
        if breaks and not any((t.text or "") for t in last.iter(qn("w:t"))):
            last.getparent().remove(last)

    def _body_content(self) -> list:
        return [c for c in self.document.element.body if c.tag != qn("w:sectPr")]

    def start_appendix(self, letter: str, title: str) -> None:
        self.add_heading(f"Appendix {letter}: {title}", level=1)

    # -- running content ----------------------------------------------------------

    def set_running_header_footer(self, *, title: str, category_label: str | None = None, page_numbers: bool = True) -> None:
        if title or category_label:
            header_p = self._front_matter_section.header.paragraphs[0]
            header_p.text = "  |  ".join(part for part in (title, category_label) if part)

        if page_numbers:
            footer_p = self._front_matter_section.footer.paragraphs[0]
            footer_p.text = ""
            footer_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            _fields.add_page_field(footer_p)

    def add_references(self, entries: list[str], *, heading: str = "References") -> None:
        self.add_heading(heading, level=1)
        for entry in entries:
            self.document.add_paragraph(entry)

    def add_document_control_block(
        self,
        entries: list[dict],
        *,
        heading: str = "Document Revisions",
        columns: tuple[str, ...] = ("Version", "Date", "Author", "Summary"),
    ):
        """Revision-history table -- a real, near-universal element in corporate specs,
        SOPs, and technical reports flagged by an external review (2026-09-16) as
        missing; also satisfies the whitepaper archetype's document_revisions_block
        from research/document-archetypes-research.md #4b (AWS's own template has
        exactly this as a named back-matter section)."""
        self.add_heading(heading, level=1)
        rows = [list(columns)] + [[str(entry.get(c, "")) for c in columns] for entry in entries]
        return self.add_table_block(rows, header=True)

    def add_approval_block(
        self,
        signers: list[dict],
        *,
        heading: str = "Approval",
        columns: tuple[str, ...] = ("Name", "Role", "Signature", "Date"),
    ):
        """Sign-off table (Name/Role/Signature/Date) -- flagged by an external review
        (2026-09-16) as a common, cheap-to-add element for memos/specs/SOWs. Signature
        and Date cells are intentionally left blank for physical/manual completion even
        when a signer dict supplies them, unless explicitly included in `columns`."""
        self.add_heading(heading, level=1)
        rows = [list(columns)]
        for signer in signers:
            rows.append([str(signer.get(c, "")) for c in columns])
        return self.add_table_block(rows, header=True)

    # -- body content -----------------------------------------------------------

    def add_heading(self, text: str, level: int = 1):
        return self.document.add_heading(text, level=level)

    def add_paragraph(self, text: str, *, style: str | None = None):
        return self.document.add_paragraph(text, style=style)

    def add_rich_paragraph(self, parts: list[dict], *, style: str | None = None):
        """parts: run specs -- {"text", "bold", "italic", "code", "link"}, {"br": True},
        {"ref": bookmark_name}, {"equation": latex}, {"footnote": text}, or {"comment": text}."""
        p = self.document.add_paragraph(style=style)
        self.write_parts(p, parts)
        return p

    def add_equation(self, latex: str, *, display: bool = True):
        """Add an equation paragraph (display OMML by default, or inline if display=False)."""
        p = self.document.add_paragraph()
        if display:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        _equations.add_equation(p, latex, display=display)
        return p

    def add_footnote(self, paragraph, text: str) -> int:
        """Attach a real Word footnote to `paragraph`."""
        return _footnotes.add_footnote(self.document, paragraph, text)

    def add_comment(self, runs, text: str, *, author: str = "", initials: str | None = None):
        """Attach a Word comment to `runs` using python-docx's native comment support."""
        if not text or not text.strip():
            raise ValueError("comment text cannot be empty")
        if isinstance(runs, Run) and runs._r.tag != qn("w:r"):
            target_el = runs._r
            anchor = OxmlElement("w:r")
            target_el.addnext(anchor)
            comment = self.document.add_comment(
                Run(anchor, runs._parent), text=text.strip(), author=author, initials=initials
            )
            target_el.addprevious(anchor.getprevious())
            target_el.getparent().remove(anchor)
            return comment
        return self.document.add_comment(runs, text=text.strip(), author=author, initials=initials)

    def write_parts(self, paragraph, parts: list[dict], *, bold: bool = False) -> None:
        for part in parts:
            self._write_part(paragraph, part, bold=bold)

    def _write_part(self, paragraph, part: dict, *, bold: bool = False) -> None:
        if "ref" in part:
            self.add_cross_reference(paragraph, part["ref"])
        elif "equation" in part:
            _equations.add_equation(paragraph, part["equation"], display=False)
        elif "footnote" in part:
            self.add_footnote(paragraph, part["footnote"])
        elif "comment" in part:
            target = self._comment_target(paragraph, part, bold=bold)
            self.add_comment(target, part["comment"], author=part.get("author", ""))
        elif part.get("br"):
            paragraph.add_run().add_break()
        elif part.get("text"):
            self._styled_run(paragraph, part, bold=bold)

    def _comment_target(self, paragraph, part: dict, *, bold: bool = False) -> Run:
        if part.get("text"):
            return self._styled_run(paragraph, part, bold=bold)
        omath_tag = f"{{{_equations.MATH_NS}}}oMath"
        r_tag, link_tag = qn("w:r"), qn("w:hyperlink")
        fn_tag, cm_tag = qn("w:footnoteReference"), qn("w:commentReference")
        for child in reversed(list(paragraph._p)):
            if child.tag == r_tag:
                if child.find(fn_tag) is None and child.find(cm_tag) is None:
                    return Run(child, paragraph)
            elif child.tag in (omath_tag, link_tag):
                return Run(child, paragraph)
        return paragraph.add_run("")

    def _styled_run(self, paragraph, part: dict, *, bold: bool = False) -> Run:
        if part.get("link"):
            run = self._add_hyperlink_run(paragraph, part["link"], part["text"])
        else:
            run = paragraph.add_run(part["text"])
        if bold or part.get("bold"):
            run.bold = True
        if part.get("italic"):
            run.italic = True
        if part.get("code"):
            run.font.name = "Courier New"
        return run

    def _add_hyperlink_run(self, paragraph, url: str, text: str) -> Run:
        """A real clickable link (underlined, no colour) so the address is not lost."""
        r_id = paragraph.part.relate_to(url, RELATIONSHIP_TYPE.HYPERLINK, is_external=True)
        link = OxmlElement("w:hyperlink")
        link.set(qn("r:id"), r_id)
        r = OxmlElement("w:r")
        link.append(r)
        paragraph._p.append(link)
        run = Run(r, paragraph)
        run.text = text
        run.underline = True
        return run

    def list_style_and_num_id(self, item: dict, numbering: dict) -> tuple[str, int | None]:
        """Return (style_name, num_id) for a list item, allocating a fresh numbering
        sequence per (list_id, level) for ordered lists so each list restarts."""
        base = "List Number" if item.get("ordered") else "List Bullet"
        level = min(int(item.get("level", 0)), 2)
        style = base if level == 0 else f"{base} {level + 1}"
        self.theme.require_style(style)
        num_id = None
        if item.get("ordered"):
            key = (item.get("list_id"), level)
            if key not in numbering:
                numbering[key] = self._new_numbering(style, item.get("start", 1))
            num_id = numbering[key]
        return style, num_id

    def add_list(self, items: list[dict]) -> None:
        """items: {"parts" or "text", "level": 0-2, "ordered": bool, "list_id", "start"}.
        Items sharing a list_id share one numbering sequence; a new list_id restarts it."""
        numbering: dict = {}
        for item in items:
            style, num_id = self.list_style_and_num_id(item, numbering)
            p = self.document.add_paragraph(style=style)
            if num_id is not None:
                num_pr = p._p.get_or_add_pPr().get_or_add_numPr()
                num_pr.get_or_add_ilvl().val = 0
                num_pr.get_or_add_numId().val = num_id
            self.write_parts(p, item.get("parts") or [{"text": item.get("text", "")}])

    def _new_numbering(self, style_name: str, start: int) -> int:
        style_num_id = self.document.styles[style_name].element.pPr.numPr.numId.val
        numbering = self.document.part.numbering_part.element
        abstract_id = numbering.num_having_numId(style_num_id).abstractNumId.val
        num = numbering.add_num(abstract_id)
        num.add_lvlOverride(ilvl=0).add_startOverride(start)
        return num.numId

    def add_panel(self, label: str, body_text: str | list):
        return _panels.add_panel(self.document, label, body_text, writer=self.write_parts)

    def add_variant_panel(self, variant: str, body_text: str | list, *, custom_label: str | None = None):
        return _panels.add_variant_panel(
            self.document, variant, body_text, custom_label=custom_label, writer=self.write_parts
        )

    def add_table_block(
        self,
        rows: list[list],  # each cell: a string, or a list of run specs (see write_parts)
        *,
        header: bool = True,
        col_widths_in: list[float] | None = None,
    ):
        if not rows:
            raise ValueError("add_table_block requires at least one row")
        n_cols = len(rows[0])
        for i, row_data in enumerate(rows):
            if len(row_data) != n_cols:
                raise ValueError(
                    f"ragged table: row 0 has {n_cols} columns but row {i} has "
                    f"{len(row_data)} -- every row must have the same length "
                    "(silently accepting this would misalign cell data, not just pad it)"
                )
        table = self.document.add_table(rows=len(rows), cols=n_cols)
        table.style = "Table Grid"
        for r, row_data in enumerate(rows):
            for c, cell_text in enumerate(row_data):
                cell = table.cell(r, c)
                # a fresh cell's paragraph already has zero runs -- cell.text = ""
                # first would add a spurious empty run before this one (confirmed via
                # direct test during build), not just a harmless no-op. An empty
                # cell_text (e.g. a signature line left blank on purpose) stays with
                # zero runs too, rather than one pointless empty-text run.
                if not cell_text:
                    continue
                parts = [{"text": cell_text}] if isinstance(cell_text, str) else cell_text
                self.write_parts(cell.paragraphs[0], parts, bold=header and r == 0)
        if header:
            _tables.enable_repeat_header(table, header_rows=1)
        if col_widths_in:
            widths_emu = [Inches(w) for w in col_widths_in]
            _tables.set_column_widths(table, widths_emu)
        return table

    def add_exhibit(
        self,
        content_builder,
        caption_text: str | list[dict],
        *,
        track: str = "exhibit",
        caption_position: str = "below",
        bookmark_name: str | None = None,
    ):
        """content_builder: a callable that adds the actual figure/table content
        (e.g. `lambda: doc.add_picture(path, width=...)` or a table-building call) --
        keeps this primitive content-agnostic (image, table, or anything else).
        track: the SEQ counter name ('Figure', 'Table', 'Exhibit', ...) -- 'unified'
        vs 'split' numbering (research/document-archetypes-research.md primitive #6)
        is just a matter of which track name every caller passes.

        The caption and its content are kept on the same page where the content is
        small enough to fit on one.
        """
        if bookmark_name:
            if not _BOOKMARK_RE.match(bookmark_name):
                raise ValueError(
                    f"invalid cross-reference id '{bookmark_name}': start with a letter, use only "
                    "letters, digits and underscore, 40 characters at most"
                )
            if bookmark_name in self._labels:
                raise ValueError(f"cross-reference id '{bookmark_name}' is used twice")
        name = track.title()

        def _caption_paragraph():
            self._seq_counts[name] = number = self._seq_counts.get(name, 0) + 1
            p = self.document.add_paragraph(style="Caption" if "Caption" in [s.name for s in self.document.styles] else None)
            label_start = len(p._p)
            p.add_run(f"{name} ")
            _fields.add_seq_field(p, name, cached_text=str(number))
            if bookmark_name:
                bm_id = _fields.next_bookmark_id(self.document)
                _fields.add_bookmark_around_new_content(p, bookmark_name, bm_id, label_start)
                self._labels[bookmark_name] = f"{name} {number}"
            if isinstance(caption_text, str):
                p.add_run(f": {caption_text}")
            else:
                p.add_run(": ")
                self.write_parts(p, caption_text)
            return p

        if caption_position == "above":
            _caption_paragraph().paragraph_format.keep_with_next = True
            before = len(self._body_content())
            content_builder()
            self._keep_together(self._body_content()[before:], with_following=False)
        else:
            before = len(self._body_content())
            content_builder()
            self._keep_together(self._body_content()[before:], with_following=True)
            _caption_paragraph()

    def _keep_together(self, elements: list, *, with_following: bool) -> None:
        """Mark just-added paragraphs/table rows so Word does not split them apart;
        with_following also ties the last one to whatever comes next (the caption)."""
        for index, element in enumerate(elements):
            last_element = index == len(elements) - 1
            if element.tag == qn("w:p"):
                if with_following or not last_element:
                    element.get_or_add_pPr().keepNext_val = True
            elif element.tag == qn("w:tbl"):
                rows = element.tr_lst
                small = len(rows) <= _KEEP_TOGETHER_MAX_ROWS
                for r, row in enumerate(rows):
                    last_row = r == len(rows) - 1
                    if small:
                        _tables.prevent_tr_split(row)
                    keep = (with_following or not (last_element and last_row)) if (small or last_row) else False
                    if keep:
                        for p in row.iter(qn("w:p")):
                            p.get_or_add_pPr().keepNext_val = True

    def add_cross_reference(self, paragraph, bookmark_name: str, *, hyperlink: bool = True) -> None:
        cached = _fields.add_ref_field(paragraph, bookmark_name, hyperlink=hyperlink)
        self._refs.append((cached, bookmark_name))

    def add_figure(self, image_path: str, caption_text: str | list[dict], *, width_in: float | None = None,
                   alt_text: str | None = None, **kwargs):
        def _add():
            # Real bug found via the document-types battery (2026-09-16): an
            # unconstrained image (native pixel size, no width_in given) ran off the
            # right margin entirely. Never let a figure exceed the current section's
            # printable width -- shrink proportionally (preserving aspect ratio) if it
            # would, but never enlarge a small image just to fill the page.
            current_section = self.document.sections[-1]
            printable_width = current_section.page_width - current_section.left_margin - current_section.right_margin

            if width_in is not None:
                picture = self.document.add_picture(image_path, width=min(Inches(width_in), printable_width))
            else:
                picture = self.document.add_picture(image_path)
                if picture.width > printable_width:
                    scale = printable_width / picture.width
                    picture.height = int(picture.height * scale)
                    picture.width = printable_width
            description = alt_text or (caption_text if isinstance(caption_text, str) else "")
            if description:
                picture._inline.docPr.set("descr", description)

        self.add_exhibit(_add, caption_text, track=kwargs.pop("track", "Figure"), caption_position=kwargs.pop("caption_position", "below"), **kwargs)

    def add_landscape_table(self, rows: list[list], *, caption: str | list[dict] | None = None,
                            track: str = "Table", bookmark_name: str | None = None, **kwargs):
        """Opens a landscape section, adds the table INSIDE it, then reopens portrait --
        content must be added between the two section breaks, not after both (see
        sections.insert_landscape_section's docstring for the bug this fixes: that
        function's return_to_portrait=True creates both breaks before any content
        exists, which silently strands content in the reverted portrait section).
        """
        current_section = self.document.sections[-1]
        page_h, page_w = current_section.page_height, current_section.page_width

        _sections.open_section(self.document, orientation=WD_ORIENT.LANDSCAPE, page_width=page_h, page_height=page_w)
        made: list = []
        if caption is None:
            made.append(self.add_table_block(rows, **kwargs))
        else:
            self.add_exhibit(lambda: made.append(self.add_table_block(rows, **kwargs)), caption,
                             track=track, bookmark_name=bookmark_name)
        _sections.open_section(self.document, orientation=WD_ORIENT.PORTRAIT, page_width=page_w, page_height=page_h)
        return made[0]

    # -- finalize -----------------------------------------------------------------

    def set_update_fields_fallback(self, enabled: bool = True) -> None:
        _fields.set_update_fields_on_open(self.document, enabled)

    def _fill_cross_references(self) -> None:
        """Write the real label ("Table 2") as each REF field's cached text, so it reads
        correctly even if the reader never updates fields. Unknown targets are an error."""
        bookmarks = {
            el.get(qn("w:name")): el.getparent()
            for el in self.document.element.body.iter(qn("w:bookmarkStart"))
        }
        for cached, name in self._refs:
            if name not in bookmarks:
                raise ValueError(f"cross-reference to '{name}', but nothing has that id")
            if name in self._labels:
                cached.text = self._labels[name]
            else:
                cached.text = "".join(t.text or "" for t in bookmarks[name].iter(qn("w:t")))

    def _has_toc_field(self) -> bool:
        return any((el.text or "").strip().startswith("TOC")
                   for el in self.document.element.body.iter(qn("w:instrText")))

    def _drop_empty_trailing_section(self) -> None:
        """If the document ends with a bare section-break paragraph (e.g. after
        add_landscape_table with no trailing content), collapse the empty trailing
        section so no blank portrait page is emitted."""
        content = self._body_content()
        if not content or content[-1].tag != qn("w:p"):
            return
        last_p = content[-1]
        if [c.tag for c in last_p] != [qn("w:pPr")]:
            return
        sect_pr = last_p.find(f"{qn('w:pPr')}/{qn('w:sectPr')}")
        if sect_pr is None:
            return
        body = self.document.element.body
        trailing_sect_pr = body.find(qn("w:sectPr"))
        if trailing_sect_pr is not None:
            body.replace(trailing_sect_pr, sect_pr)
        body.remove(last_p)

    def save(self, path: str) -> Path:
        out_path = Path(path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        self._drop_empty_trailing_section()
        self._fill_cross_references()
        # Only a table of contents needs Word's layout engine. Everything else already
        # carries a correct cached value, so don't make Word prompt the reader for it.
        self.set_update_fields_fallback(self._has_toc_field())
        try:
            self.document.save(str(out_path))
        except PermissionError as exc:
            raise PermissionError(
                f"could not write {out_path} -- close it in Word (or any viewer) and try again"
            ) from exc
        return out_path
