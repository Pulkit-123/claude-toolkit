# Looks beyond the built-in 13 themes

Four ways to get a look that is not one of the 13 in `themes/themes.yaml`. Pick the first row that fits.
On Windows type `py` or `python` where this page says `python3`. Commands are shown from the slidecraft folder; from elsewhere give the script's full path.

| You have | Use | Result |
|---|---|---|
| Nothing special, any clean look will do | a built-in theme | `SlideCraftDeck(theme="bain-red")` |
| A company deck, a logo or 1 to 5 brand colours | a generated theme (A) | your colours on slidecraft's layouts, drawn by slidecraft |
| A wish for more variety | an imported theme (B) | 10 extra themes, ids start with `tf-` |
| A real .pptx/.potx you must build inside | template mode (C) | your masters, layouts, logo, footer and title placeholder |

A theme changes colours and fonts only. Template mode changes the slide itself (size, background, logo, title position).

## A. Generate a theme from a deck, colours or a logo

```
python3 scripts/theme_from_pptx.py company.pptx --name acme            # prints the YAML entry
python3 scripts/theme_from_pptx.py company.potx --name acme --write    # also saves it
python3 scripts/theme_from_pptx.py --from-colors "#1F3A5F,#E4572E,#17BEBB" --name acme --write
python3 scripts/theme_from_pptx.py --from-image logo.png --name acme --write
```
Add `--preview` to build `demo/out/preview_<name>.pptx` and run the geometry check on it, `--replace` to overwrite an entry of the same name.

- `--write` appends to `my_themes.yaml` in your slidecraft folder (`$SLIDECRAFT_HOME`, else `~/.slidecraft`), created if missing. That file is yours: updates never touch it, and an entry there beats a built-in or `tf-` theme of the same name. Then `SlideCraftDeck(theme="acme")`.
- From a deck: reads the theme colours (dk1, dk2, lt1, accent1 to 6) and heading and body fonts. If slide 1 is dominated by a colour that is not in that palette, that colour becomes the accent.
- From colours: first colour = titles and cover, second = accent, third = secondary, the rest widen the multi-colour palette. One colour is enough; the rest is derived.
- From an image: the 3 to 5 most distinct colours that are not white, grey or near black, most common first.
- The script prints every colour it had to change. Accent is darkened to 4.5:1 against the background (it is used as text and as a fill under white text), titles to 9:1. A bright brand yellow therefore comes out as a dark gold. That is on purpose; edit `my_themes.yaml` by hand if you disagree.
- Fonts: the template's fonts if installed, else Arial (Georgia for serif faces). Fallback logic is in `dsl/theme.py`.

## B. Imported themes (`themes/extra_themes.yaml`)

Ten presets converted from Anthropic's theme-factory skill (Apache 2.0, licence in `themes/EXTRA_THEMES_LICENSE.txt`): `tf-arctic-frost`, `tf-botanical-garden`, `tf-desert-rose`, `tf-forest-canopy`, `tf-golden-hour`, `tf-midnight-galaxy`, `tf-modern-minimalist`, `tf-ocean-depths`, `tf-sunset-boulevard`, `tf-tech-innovation`. Use like any theme. Fonts are Arial or Georgia so a deck looks the same on both systems. See them side by side:

```
python3 scripts/theme_gallery.py                  # all 23 (and yours), sheets in demo/out/theme_gallery
python3 scripts/theme_gallery.py --prefix tf-     # or --themes acme,bain-red
```
Load order, lowest to highest priority: `extra_themes.yaml`, `themes.yaml`, `my_themes.yaml`.

## C. Template mode

```python
deck = SlideCraftDeck(template="company.pptx")                       # theme derived from the template
deck = SlideCraftDeck(theme="bain-red", template="company.potx", layout="Title Only")
top, bottom = deck.body_top_in, deck.body_bottom_in                  # use these, not BODY_TOP_IN
s = deck.add_slide(SlideMeta(action_title="...", source="..."))
add_callout_box(s, 1, 12, top, "The problem", "...")                 # primitives work as before
# Or use VStack(s) from dsl.primitives: stack.add(add_callout_box, 1, 12, "The problem", "...")
# respects set_geometry() and raises ValueError if a child passes body_bottom_in.
deck.save("out.pptx")
python3 scripts/check_template_deck.py out.pptx                      # the geometry check with the template's own zone
```
- Uses the template's slide size, masters and layouts; its sample slides are dropped. `.potx` works.
- Content slides use `layout=` if given, else "Title Only", "Title and Content", else the first layout with a title. `add_slide(meta, layout="Two Content")` overrides per slide.
- The action title goes into the layout's real title placeholder, in the template's font, shrunk when a long title would not fit. The footer text and slide number carry over (footer text from `footer_text=` or from the template's own sample slides). Cover, section divider and closing slides use the template's "Title Slide" and "Section Header" layouts.
- `category_badge` is drawn as a small line above the title, if there is room; `source` and `confidentiality_note` go on one line just above the footer.
- Body zone: left and right margins are the title placeholder's edges; the top is its bottom plus 0.15 in; the bottom is the highest footer or slide-number placeholder minus 0.4 in. Logos, bars and rules on the master or layout move these edges: a shape in the bottom 30% over the content width raises the bottom, a rule under the title lowers the top, a tall narrow side bar pulls that margin in. Details in `dsl/template_mode.py`.
- Slide sizes: any size from 8 x 4.5 in up works (4:3 too); smaller gives a clear error. Primitives keep their font sizes, so very small slides crowd.
- Without `theme=`, colours and fonts come from the template's own theme, so cards match its title colour.
- Geometry is process-wide: build one deck at a time. `from dsl.core import BODY_TOP_IN` stays at the built-in value.

## Known limits

- Odd layouts: a title that is tall, narrow or at the bottom, or a footer in the middle, gives a small or lopsided body zone. The code stops with an error under 2.5 in of body height; otherwise look at the render, and pass `layout=` naming a simpler layout.
- Master shapes in the middle of the slide (watermark, big picture) are not detected. The geometry check only sees shapes slidecraft placed, never master or layout shapes, so it cannot tell you a card sits on a logo. Always render with `scripts/contact_sheet.py` and look.
- `qa/geometry_check.py` itself assumes 13.333 x 7.5 in; use `scripts/check_template_deck.py` for template decks.
- Fonts the user lacks: a theme falls back to Arial or Georgia; a template keeps its own font names, so PowerPoint substitutes on a machine without them. Wide fonts (Verdana) run past the checker's width estimate.
- Not tested in desktop PowerPoint here, only python-pptx and LibreOffice. Shape ids are made unique on save, which is what PowerPoint is strict about.
- Template placeholders other than title, footer and slide number are removed from content slides; pictures or logos that live only in a layout's placeholder are not carried.
