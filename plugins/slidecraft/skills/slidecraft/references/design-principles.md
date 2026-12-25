# Design principles

Distilled from building and repeatedly critiquing this tool against real slides — the
standing rules, not the history of how each was found. Read this before building a deck of
any real complexity; skipping it reproduces the exact defects this tool exists to avoid.

## Default behaviour: infographic-first, text-light

Applies to every deck unless the user asks for something denser.

1. **Use an infographic form without being asked.** Before cards, bullets or a table, pick the form that
   matches the content: sequence (process chain), build-up of a number (floating bars), ranking
   (pyramid), recurring review (cycle), options cut to a few (highlighted grid), split (diverging bars),
   timeline (dated badges). See [deck-recipes](deck-recipes.md).
2. **Less text than feels natural.** One or two points per slide, a headline that states the conclusion,
   labels of a few words, no paragraph boxes along the bottom (a one-line closing banner is fine).
3. **When text is still too long, shorten it; do not stack more.** Shorthand, cut qualifiers, move
   detail to notes or backup. Smaller type is the second resort (labels about 10 pt minimum).
4. **Pretty means designed, not decorated.** Icons and visuals carry meaning, never fill space.
5. **Self-check before showing:** count words per slide; redo any slide that is a block of text or has no
   visual form besides boxes.

## Across the whole deck

- Vary density on purpose (anchor slide, detailed analysis, single-idea breaker) instead of the same grid
  everywhere, and give the recommended option more visual weight than the others.
- A recurring entity (workstream, competitor, phase) keeps one colour and icon throughout.
- Headlines are argued sentences, never topic labels. Keep "how we did it" in the appendix.
- Take brand colours, fonts and logo from the client's real material, never from guesses. Never leave a
  grey placeholder box.
- Spend review effort evenly; the back half of a deck usually gets too little.
- Content is a layout lever: a thin or crowded box is often fixed by rewriting the words, not by resizing.
- Limit automatic correction to about two attempts per slide, then ask the user to look.

## Structure is decided before geometry, not patched after

Before placing anything on a slide, decide: what is this slide's ONE argument? What's primary
claim, what's supporting evidence, what's execution detail? Visual size and prominence should
match argumentative weight — not "whatever's left after the other elements are placed."
Concretely: don't stretch a piece of supporting evidence to fill unused width just to satisfy
a whitespace check (this happened — a single stat was stretched to fill a full row, giving it
the same visual weight as the actual recommendation). If a slide feels unbalanced, ask
whether the element COUNT and SCOPING is right before touching any size/position number — a
stat that's specifically evidence for one of two comparison cards belongs directly under that
card, not centered as if it applies to the whole slide.

## Elements are sized to their content, never stamped at a fixed size

Every primitive in `dsl/primitives.py` computes its own height from
`estimate_text_block_height_in()` (the SAME estimator `qa/geometry_check.py` uses for its
overflow check — two independently-drifting height estimators was a real, repeatedly-hit bug
class). If you're extending the DSL with a new primitive, follow this pattern: compute height
from content, return it, let the caller position the next element relative to it. A primitive
that takes a hardcoded height parameter as its normal path (rather than an override) will
eventually produce a box that's either overflowing or half-empty.

## The spacing scale (in inches) — use these constants, don't invent new gaps

| Constant | Value | Use |
|---|---|---|
| `SPACE_1_IN` | 0.0625 | Tightest gap worth using on purpose (e.g. label-to-body) |
| `SPACE_2_IN` | 0.125 | Internal card/box padding |
| `SPACE_3_IN` | 0.1875 | Grid gutter between same-row siblings |
| `SPACE_4_IN` | 0.25 | Gap between adjacent content blocks (card row → table, etc.) |
| `SPACE_6_IN` | 0.375 | Gap between distinct visual groups (~2x a same-group gutter) |
| `SPACE_8_IN` | 0.5 | Slide margin / minimum safe zone |

A one-off gap that doesn't map to this scale is very likely a sign the layout decision hasn't
actually been made yet — pick the nearest rung rather than eyeballing a new number.

## The gap before a closing banner is real and needs its own budget

A closing "so what" banner (`add_footer_banner`) should sit at a consistent position across
every slide in a deck (design-system convention — footer/closer position doesn't wander), not
simply flow immediately after content. But bottom-anchoring it means the gap above it now
varies with how much content the slide actually has — and that gap needs a ceiling of its
own, distinct from both the normal internal-gap tolerance (~1.0in) and a generic "trailing
space is fine" allowance. As a starting value, not a pass mark: 0.65-0.7in before the banner reads as intentional
breathing room; approaching double that reads as "this slide is thin," not restrained. If a
slide's content genuinely runs shorter than its neighbors, that's a real content decision
(add a genuinely scoped third piece of evidence, or accept the slide is lighter) — not
something to fix by padding the gap or by un-anchoring the banner.

## Rag quality: render, look, adjust — don't try to predict wrapping

Never try to predict exact word-wrap points from character counts — font metrics and
LibreOffice/PowerPoint rendering differences make this unreliable. Instead:

- **Widow words** (one word alone on a wrapped line's last line): insert a non-breaking space
  (U+00A0) between the last two words of a text block, via `protect_widows()` in `dsl/core.py`
  — don't try to compute where the wrap will land.
- **Forced line breaks**: split text on real `\n` and call `p.add_line_break()` per line (a
  real `<a:br/>`), never rely on an embedded `\n` inside a run's text — that's unreliable
  across renderers.
- **General rule**: after any non-trivial content or layout change, render the actual slide
  and look at it. Two or three render-adjust rounds is normal and expected, not a sign
  something's wrong with the first attempt.

## A clean geometry check is necessary, not sufficient

`qa/geometry_check.py` catches the mechanical bug classes (overlap, off-slide placement,
misaligned same-row siblings, estimated text overflow, large contiguous dead bands, em
dashes) — cheaply, before spending a render on it. It does NOT catch: whether an element's
visual weight matches its argumentative importance, whether a bottom-anchored element is
floating at the wrong absolute position, or genuinely subjective balance/emphasis judgments.
Concretely, this checker has passed a slide with a floating closing banner and a slide with a
1.8in dead gap immediately before that banner — both because the specific gap in question sat
in the blind spot between two deliberately-scoped checks, not because the checks were merely
too lenient. **Every check in this file is deliberately scoped to a specific bug class it was
built to catch — the moment you narrow a check to stop it from flagging one legitimate case,
ask explicitly what case should still be caught in the space you just carved out.** After any
structural change (not just a content change), re-render and actually look — don't treat a
clean check run as the final word.

## Known LibreOffice rendering gotchas (if extending the DSL)

- Setting `shadow.inherit = False` on a shape does NOT remove a drop shadow if the shape
  still carries a `<p:style><a:effectRef>` block — strip the whole `<p:style>` element
  (`_strip_style()` in `dsl/core.py`), applied to every `add_shape` call including any that
  bypass `add_rect`.
- `roundRect` corner radius (`shp.adjustments[0]`) is a fraction of the shape's SHORTEST side,
  not a fixed inch value — compute it as `corner_radius_in / min(width, height)`, clamped to
  `0.5`, or corners look inconsistent across differently-proportioned boxes.
- Line spacing set as a float (`p.line_spacing = 1.2`) is interpreted as a relative multiple;
  set as `Pt(...)` it's an exact value — these are NOT interchangeable and picking the wrong
  one silently changes text block height estimates.
- Always confirm `fc-match <font>` actually resolves before trusting a themed font choice —
  it silently falls back rather than failing loud.
