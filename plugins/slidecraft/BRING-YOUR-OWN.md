# Icons and infographic references: bring your own

slidecraft ships no icons and no template slides. Get your own, so you hold whatever rights they need. Check each licence yourself before use. "Free download" does not always mean free to reuse or share.

Everything goes in your slidecraft folder, `~/.slidecraft` (Windows: `C:\Users\<you>\.slidecraft`), or wherever `SLIDECRAFT_HOME` points. Do not put these files in a repository.

## Route 1 (easiest): PNG icons

1. Download icons from a set with an open licence:

   | Set | Licence (check the site) |
   |---|---|
   | [Lucide](https://lucide.dev) | ISC |
   | [Tabler Icons](https://tabler.io/icons) | MIT |
   | [Phosphor](https://phosphoricons.com) | MIT |
   | [Material Symbols](https://fonts.google.com/icons) | Apache 2.0 |

2. Save each as a square PNG with a **transparent background**, about 256 px or larger, in `~/.slidecraft/icons/<name>.png`. Only the shape of the transparency is used; slidecraft recolours it. Download PNG where the site offers it, or ask your Claude to convert the SVGs.
3. The bundled demos look for these names: `head`, `gears`, `checkbox`, `chain`, `chat`, `dollar`, `search`, `target`, `cycle`, `warning`.

These are placed as pictures, so they are not editable shapes in PowerPoint.

## Route 2: editable vector icons from a template deck you own

`scripts/build_icon_library.py` turns icons inside a `.pptx` into native shapes you can recolour in PowerPoint.

**What it needs**
- A deck whose licence allows this, saved as `~/.slidecraft/icon_pack.pptx` (or set `SLIDECRAFT_ICON_PACK`).
- It picks up icons drawn as PowerPoint freeforms (or groups of them) with solid fill, about 0.12 to 1.6 inches, and simple SVGs embedded in the deck. Pictures, line-only art and loose SVG files are not picked up.
- A curation file, `~/.slidecraft/icon_curation.json`. **None is shipped.** The author's one is keyed to slide and shape numbers of a pack that is not published, so it would not work with any other deck. Your Claude has to write a new one for your deck.
- Python packages `lxml` (installed with python-pptx) and `pillow`; `shapely` is optional (cleaner holes).

**Steps**
1. `python3 scripts/build_icon_library.py candidates` writes numbered sheets of every icon found to `~/.slidecraft/icon_candidates/`. Each is labelled with a key such as `s4:208` (slide 4, shape 208); a short form `v12` means `svg:image12`.
2. Look at the sheets and write the curation file, one entry per icon to keep:
   ```json
   {"s4:208": {"name": "rocket", "group": "growth", "tags": ["launch", "speed"], "desc": "Solid rocket"}}
   ```
3. `python3 scripts/build_icon_library.py build`, then `python3 scripts/build_icon_library.py catalog`.
4. `python3 demo/icon_library_demo.py` to see them.

Very simple shapes (a plain triangle, for example) are left off the candidate sheets. The script was written and tuned against one pack, so expect to adjust its size limits or filters for yours.

## Infographic layouts to imitate

Keep template decks you may use in `~/.slidecraft/reference/`. Have your Claude look at them for layout patterns and rebuild those natively; do not copy shapes across.

## Prompt for your Claude

> Read slidecraft's BRING-YOUR-OWN.md. I have put my icons or template deck in ~/.slidecraft. Check with me that their licence allows this use, then set up the icons: for a template deck, run the candidates step, look at the sheets, write icon_curation.json, build and show me the catalog. Keep these files on my computer and never add them to a repository.
