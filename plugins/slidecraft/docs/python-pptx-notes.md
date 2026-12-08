# python-pptx (and LibreOffice rendering of it)

## Table row height is a MINIMUM, and LibreOffice can silently render taller than requested
`table.rows[i].height = Inches(x)` and the `height` passed to `shapes.add_table(...)` are both
minimums, not caps — python-pptx has no way to force an exact row height. In practice this
usually doesn't matter (rows just render at the requested height when content fits), but hit a
real case where LibreOffice rendered rows noticeably taller than requested (~0.4in vs. a
requested 0.24in) even after removing the obvious cause (text wrapping — set
`cell.text_frame.word_wrap = False` and shrank the cell margins to ~0.02in, confirmed no visible
wrap in the render, and rows were STILL taller than requested). Root cause not fully isolated;
plausibly some interaction between the default table style's built-in cell padding and
LibreOffice's own layout pass, distinct from what python-pptx's object model reports.

**Practical fix**: don't trust a calculated/nominal row height for laying out anything that
sits BELOW the table. Render once, measure the actual result (crop and inspect, or just eyeball
the gap), and either (a) hardcode the empirically-observed real row height for that specific
font-size/table-style combination, or (b) give whatever comes after the table a generous
measured buffer rather than a percentage guess — a percentage multiplier on the wrong base
number is still wrong.

## Rotated shapes render correctly but keep their PRE-rotation bounding box in the XML
Setting `shape.rotation = 270` (or any value) visually rotates the shape around its own center
in both PowerPoint and LibreOffice, but `shape.left/.top/.width/.height` in the saved file still
describe the shape's bounds BEFORE rotation was applied — there's no python-pptx property that
reports the actual on-screen (post-rotation) bounding box. Any tooling that reads shape geometry
back out of a saved .pptx (a QA/geometry checker, an auto-layout pass) will get the wrong
bounding box for a rotated shape unless it does its own rotation math.

**Practical technique for a rotated label** (e.g. a sideways category tag): create the textbox
at SWAPPED width/height (width = the final visual height, height = the final visual width),
centered on the same point the final rotated shape should occupy, then set `.rotation`. Compute
the center once: `cx, cy = left + width/2, top + height/2`, then
`box = shapes.add_textbox(cx - final_height/2, cy - final_width/2, final_height, final_width)`.

## A LibreOffice render does not prove PowerPoint will open the deck (found 2026-12)
Three python-pptx outputs pass LibreOffice and the schema validator but make PowerPoint report the file as damaged or mis-draw it:
- **Repeated shape ids on a slide** (typical when footer/slide-number placeholder XML is deep-copied from a template slide). Renumber `p:cNvPr` ids per slide so they are unique.
- **`c:dLblPos` on a doughnut chart** (python-pptx lets you set it). Remove it.
- **Negative `c:axId` / `c:crossAx` values** (python-pptx may write them). Mask to non-negative under 2^31 (`& 0x7FFFFFFF`), or LibreOffice mixes up the two axes.
A reusable fix is `make_powerpoint_safe(prs)` in `dsl/infographic_kit.py`. Also: template fonts that are not installed (e.g. a commercial serif) trigger missing-font warnings on other machines; decide fonts for the machine that opens the file.

## MSO_SHAPE.ARC: angles through `adjustments` need a 0.6 factor
`sh.adjustments[0] = start_deg * 0.6`, `sh.adjustments[1] = end_deg * 0.6` gives an arc from start to end degrees, measured clockwise from three o'clock. A thick arc (9 pt line, no fill) works as a ring segment; end it with a rotated isosceles triangle as an arrowhead.

## Reading a human's edits to a generated deck
When the user edits the .pptx you generated (sticky notes, moved boxes), diff their file against a fresh build of the same script (write the fresh build to a different path, e.g. via an env var) instead of asking them to list changes.
