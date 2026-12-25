"""Section-level mechanics: page numbering format/restart, landscape inserts,
different-first-page headers.

Most of this IS covered by python-docx's documented API (WD_SECTION_START, section
orientation/dimensions, different_first_page_header_footer). The one real gap is
page-number FORMAT/restart (w:pgNumType), which needs raw oxml.
"""

from __future__ import annotations

from docx.enum.section import WD_ORIENT, WD_SECTION_START
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.section import Section
from docx.shared import Length

_AFTER_PG_NUM_TYPE = frozenset({
    qn("w:cols"), qn("w:formProt"), qn("w:vAlign"), qn("w:noEndnote"),
    qn("w:titlePg"), qn("w:textDirection"), qn("w:bidi"), qn("w:rtlGutter"),
    qn("w:docGrid"), qn("w:printerSettings"), qn("w:sectPrChange"),
})


def set_page_number_format(section: Section, fmt: str = "decimal", start: int | None = None) -> None:
    """fmt: 'decimal' | 'lowerRoman' | 'upperRoman' | 'lowerLetter' | 'upperLetter'.

    start=1 is how a body section restarts Arabic numbering at "1" after roman-numeral
    front matter.
    """
    sect_pr = section._sectPr
    pg_num_type = sect_pr.find(qn("w:pgNumType"))
    if pg_num_type is None:
        pg_num_type = OxmlElement("w:pgNumType")
        idx = next((i for i, c in enumerate(sect_pr) if c.tag in _AFTER_PG_NUM_TYPE), len(sect_pr))
        sect_pr.insert(idx, pg_num_type)
    pg_num_type.set(qn("w:fmt"), fmt)
    if start is not None:
        pg_num_type.set(qn("w:start"), str(start))
    else:
        if qn("w:start") in pg_num_type.attrib:
            del pg_num_type.attrib[qn("w:start")]


def set_different_first_page(section: Section, enabled: bool = True) -> None:
    section.different_first_page_header_footer = enabled


# w:sectPr children that are "one-off page decorations" belonging to the specific
# section that set them -- never something a freshly opened section should silently
# inherit just because add_section() clones the whole previous sectPr wholesale.
# titlePg and pgNumType/@start broke this way (a running header vanishing after the cover
# page; page numbers resetting after a landscape insert). vAlign/pgBorders/lnNumType are
# the same kind of thing and are cleared too.
_NON_INHERITABLE_SECTION_TAGS = ("w:vAlign", "w:pgBorders", "w:lnNumType")


def reset_non_inheritable_section_properties(section: Section) -> None:
    sect_pr = section._sectPr
    section.different_first_page_header_footer = False
    pg_num_type = sect_pr.find(qn("w:pgNumType"))
    if pg_num_type is not None and qn("w:start") in pg_num_type.attrib:
        del pg_num_type.attrib[qn("w:start")]  # @fmt is left alone -- deliberately inheritable
    for tag in _NON_INHERITABLE_SECTION_TAGS:
        el = sect_pr.find(qn(tag))
        if el is not None:
            sect_pr.remove(el)


def open_section(
    document,
    *,
    orientation,
    page_width: Length,
    page_height: Length,
    margins: dict[str, Length] | None = None,
) -> Section:
    """Open a new section with the given orientation/dimensions and return it, freshly
    re-fetched by index (see insert_landscape_section's docstring for why a captured
    reference isn't safe across a later add_section() call). The lower-level primitive
    both insert_landscape_section and a caller needing to reopen portrait AFTER adding
    landscape content (document.py's add_landscape_table) build on.

    add_section() clones the ENTIRE previous trailing sectPr, including several
    properties that are one-off page decorations rather than structural continuity
    (see reset_non_inheritable_section_properties) -- e.g. the cover page's
    different-first-page-header setting silently propagating to every section opened
    afterward, so each one displayed a blank first-page header instead of the real
    running header. Every
    section this function opens gets that reset applied, not just the ones where a
    leak happened to be noticed.
    """
    document.add_section(WD_SECTION_START.NEW_PAGE)
    section = document.sections[-1]
    section.orientation = orientation
    section.page_width = page_width
    section.page_height = page_height
    reset_non_inheritable_section_properties(section)
    if margins:
        for name, value in margins.items():
            setattr(section, name, value)
    return section


def insert_landscape_section(
    document,
    *,
    page_width: Length,
    page_height: Length,
    margins: dict[str, Length] | None = None,
    return_to_portrait: bool = True,
) -> Section:
    """Open a new landscape section (e.g. for a wide table/exhibit), and optionally
    close it back to portrait immediately afterward. Never expose raw
    section-break-type plumbing to callers above this module.

    return_to_portrait=True is only correct when there's NO content to add inside the
    landscape section (e.g. a bare landscape divider) -- it opens both breaks back to
    back before any caller gets a chance to add content in between, so content added
    after this call lands in the REVERTED portrait section, not the landscape one.
    A caller that
    needs to put content INSIDE the landscape section (document.py's
    add_landscape_table) must instead call open_section() directly for the landscape
    half, add its content, then call open_section() again for the portrait half --
    never this function with return_to_portrait=True.

    Implementation note (found via test failure during build, confirmed by direct
    reproduction): python-docx's `document.add_section()` does NOT return a handle to
    a genuinely new section going forward -- it clones the CURRENT trailing sectPr into
    a new element that becomes the FROZEN "section that just ended", while the
    ORIGINAL sectPr element (and the object add_section() returns) stays the trailing
    element representing whatever comes NEXT. A Section reference captured before a
    LATER add_section() call therefore silently reflects that later section's
    mutations too, since both wrap the same underlying XML element. The fix: never
    trust a captured reference across a later add_section() call -- always re-fetch by
    fresh index from document.sections once every add_section() call this function
    needs is done.
    """
    open_section(document, orientation=WD_ORIENT.LANDSCAPE, page_width=page_width, page_height=page_height, margins=margins)

    if not return_to_portrait:
        return document.sections[-1]

    open_section(document, orientation=WD_ORIENT.PORTRAIT, page_width=page_height, page_height=page_width, margins=margins)
    return document.sections[-2]  # the now-frozen landscape section, fetched fresh
