---
name: slidecraft
description: Use this skill whenever the user asks to build, generate, or produce a PowerPoint deck (.pptx), such as "make a deck", "build slides for this", "put this into a presentation", or to add or redo a specific slide, especially when they want a polished, designed look (infographic forms, native charts, comparison layouts, process steps, matrices, tables, stat callouts) or a deck built inside their own company or school template. It is the Python layout kit, geometry checker and render-and-look loop that does the build. It does not do the analysis or decide the argument.
---

# Slidecraft

A Python kit for building polished, theme-consistent `.pptx` decks: layout primitives that size
themselves to their content, native infographic forms and editable charts, swappable themes or the
user's own template, a deterministic geometry checker and a render-and-look loop.

## Paths and setup

`ROOT` below is this plugin's folder: `${CLAUDE_PLUGIN_ROOT}`. If that variable is not filled in, it
is two levels above the folder holding this file. Write build scripts and decks in the user's
project folder, never inside `ROOT` (updates replace it).

```python
import sys
sys.path.insert(0, "${CLAUDE_PLUGIN_ROOT}")
from dsl.core import SlideCraftDeck, SlideMeta, BODY_TOP_IN, SPACE_4_IN
from dsl.primitives import add_callout_box, add_comparison_cards, add_stat_callout, add_table
from dsl.infographic_kit import finalize_deck
```

Needs Python 3.10+, `pip install -r ROOT/requirements.txt`, and LibreOffice to render. On Windows use
`python` or `py` where this file says `python3`.

The user's own files live in `$SLIDECRAFT_HOME` (default `~/.slidecraft`), so updates never touch
them: `my_notes/`, `my_themes.yaml`, `icons/`, `icon_library.json`. Call it `HOME_DIR` below.

## Before building anything

1. Read [deck-playbook](references/deck-playbook.md) (a deck is a story, not a report), then [design-principles](references/design-principles.md), above all "Default behaviour", and
   [deck-recipes](references/deck-recipes.md).
2. Read `HOME_DIR/my_notes/PREFERENCES.md` if it exists and apply every rule in it without being
   asked. If it does not, offer to copy the blank one from `ROOT/my_notes/PREFERENCES.md`.
3. **Agree the storyline first**: for each slide, the one-line message (a headline that states the
   conclusion), the visual form and the source figures. Do not build until it is agreed.
4. Pick the visual form from what the content *is*. Cards and tables are for secondary detail only;
   never default to cards plus paragraphs.

## Text and colour

- One or two points per slide, labels of a few words. Draft at the final short length.
- Shorten with shorthand first, then slightly smaller type (labels not below about 10 pt, source
  footnotes about 8 pt). Detail goes to speaker notes or a backup slide. No paragraph boxes along the bottom.
- No em dashes in slide text (the checker flags them). Bold the 2-4 key words of a bullet (`**word**`).
- Colour means a role: a small palette, one highlight colour, red only for negative.

## What to call

| Need | Use |
|---|---|
| Deck and slides | `SlideCraftDeck(theme=...)`, `add_slide(SlideMeta(action_title=, category_badge=, source=))`, `add_title_slide`, `add_section_divider`, `add_closing_slide`, `save` |
| Layout primitives (`dsl.primitives`) | `add_callout_box`, `add_comparison_cards` (variants `muted`, `highlight`, `positive`, `negative`), `add_process_steps`, `add_matrix_2x2`, `add_stat_callout`, `add_table`, `add_footer_banner`, `add_agenda`, `add_timeline`, `add_gantt`, `add_funnel`, `add_quote`, `add_phase_plan` |
| Editable charts | `add_chart` (bar, line, stacked); `dsl.charts_extra`: `add_waterfall`, `add_doughnut`, `add_diverging_bars`, `add_scatter_labeled` |
| Infographic forms (`dsl.infographic_kit`, positions in inches on a plain python-pptx slide) | `process_arc`, `pyramid`, `cycle_quadrants`, `floating_bars`, `stat_tile`, `flat_table`, `xy_line_chart`, `FadeInAnimator` |
| Dense layouts (`dsl.dense_primitives`) | `add_panel_columns`, `add_positioning_matrix` |
| "Will this fit?" before placing (`dsl.archetypes`) | `suggest_layout`, `best_layout` |

`add_table` also takes `col_widths` (relative weights) and `font_size_pt`. To stack several items without
overlap use `VStack` (`dsl.primitives`): `stack.add(add_callout_box, 1, 12, label, text)`; it raises
`ValueError` if a child would pass the bottom of the body zone.

Primitives take a 12-column grid (`col_start`, `col_span`) and return their height, so place the next
element below it. Build content only in the body zone (`BODY_TOP_IN` to `BODY_BOTTOM_IN`). Copy a
script from `ROOT/demo/` as a starting point (`build_demo.py`, `infographic_kit_demo.py`).

## Themes and the user's template

Themes are data in `ROOT/themes/` (13 built in, 10 imported `tf-` ones) plus `HOME_DIR/my_themes.yaml`;
list them with `dsl.theme.list_themes()`. Ask which look fits if it is not obvious. If the user has a
company, school or event template (.pptx/.potx), brand colours or a logo, read `ROOT/docs/templates.md`
first: `SlideCraftDeck(template=...)` or `ROOT/scripts/theme_from_pptx.py`. Template mode was tested
only on synthetic templates; check the render carefully and use `deck.body_top_in` / `deck.body_bottom_in`.

## Icons

**None are shipped.** `list_icons()` (in `dsl.icons`) shows what the user has installed; if it is empty,
use numbers, letters or shape-built forms and leave icons out. A missing icon name draws a plain dot
and prints a message: never deliver a deck with those. To help the user add their own, follow
`ROOT/BRING-YOUR-OWN.md`. If `HOME_DIR/ICON_CATALOG.md` exists, pick icons from it by meaning.

## Build loop (one slide or a few at a time, never the whole deck then one review)

1. Write the build script and run it. Before the final save call `finalize_deck(deck.prs, animator)`
   (animator optional): it makes ids and charts safe for PowerPoint, then adds animations.
2. `python3 ROOT/qa/geometry_check.py deck.pptx` (template decks:
   `ROOT/scripts/check_template_deck.py`). Fix every FAIL.
3. `python3 ROOT/scripts/contact_sheet.py deck.pptx` (or `ROOT/scripts/render.py deck.pptx 3 3 label`),
   then LOOK at the images and go through [the visual checklist](references/visual-review-checklist.md).
   Fix real problems; do not nudge coordinates to chase LibreOffice pixel differences.
4. After a fix, search the whole deck for the same kind of fault.
5. After a finished build run `python3 ROOT/scripts/log_build.py deck.pptx --note "..." --feedback "..."`
   and tell the user its short summary.
6. Whenever the user corrects or dislikes something, add one line (rule, why, date) to
   `HOME_DIR/my_notes/PREFERENCES.md`. Every 5 builds, point out one pattern from `BUILD_LOG.md` and
   propose one rule; the user decides.

## Honesty

The checker is geometric and has blind spots (rotated shapes, table wrapping, unregistered shape
tags). LibreOffice accepts some files PowerPoint rejects, so say plainly that PowerPoint was not
opened unless it was. slidecraft draws slides; it does not do the analysis. Say what was and was not
verified. python-pptx traps: `ROOT/docs/python-pptx-notes.md`.

## Storyline method (separate work, optional)

[seasonedslides-skill](references/seasonedslides-skill.md) is a friend's case-competition and
consulting storyline framework. Read it when shaping the argument of such a deck. It is not part of
slidecraft and has its own terms (see its header).
