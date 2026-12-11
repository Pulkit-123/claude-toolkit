# Visual review checklist (run on the contact sheet before showing anyone)

Look at every slide image. Fix before presenting; do not nudge pixels to chase LibreOffice differences.

**Message**
- The headline states the conclusion in at most two lines, not a topic label.
- One message per slide. Cut every text element the story survives without.
- A picture, infographic or icon carries the message; words only label it.

**Form**
- The slide has a visual form that matches its content (steps, build-up, ranking, cycle, split, timeline),
  not just boxes holding sentences. Icons carry meaning, they are not decoration, and none is a stand-in dot.
- No paragraph boxes along the bottom. Detail lives in notes or a backup slide.

**Type and colour**
- Body and labels at about 10 pt or more; key numbers large; source footnote small (about 8 pt).
- Palette is small and means something: one highlight colour, red only for negative or "rejected".
- Same font family and title position on every slide.

**Layout**
- Even margins and aligned columns. White space is fine; never add text to fill it.
- Illustrations look like the thing they show; evidence is readable without zooming.
- No jargon the audience was not taught, no internal labels.
- Nothing touches the edge or another element; text is not clipped or overlapping chart labels.
- Shapes that should line up do line up (check left edges and gaps).

**Honesty and finish**
- Every number has a source line or is clearly marked as illustrative.
- Speaker notes hold the talk track; candid answers stay out of the deck.
- Ran `qa/geometry_check.py` and `finalize_deck` (PowerPoint safety). If an OOXML validator is installed, ran it too.
- Opened the final file in PowerPoint (or Keynote or Google Slides) at least once.
