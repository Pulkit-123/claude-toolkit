# slidecraft

**Builds designed, editable PowerPoint decks from code, then checks the slides for overlaps and overflow before you open them.**

![Contact sheet of the seven slides of the classic demo deck: title, agenda, table, process, comparison, charts, closing.](../../docs/assets/slidecraft/slidecraft-deck-contact-sheet.png)

| At a glance | |
|---|---|
| For | Anyone who wants Claude to produce a polished `.pptx` deck |
| Type | Plugin (install with /plugin) |
| Works on | macOS: works (tested) · Windows: experimental, should work, not tested |
| Needs | Python 3.10+, four Python packages, LibreOffice for slide images |
| Version | 0.2.2 |

An update of this tool is still pending. On Windows, ask your Claude to check it on your computer before relying on it.

## What it does

- Builds decks with infographic forms, editable charts, tables, timelines and more.
- Uses a built-in theme or your own PowerPoint template.
- Checks every slide for shapes off the edge, overlaps, text overflow, dead space and slack boxes.
- The checker also warns on leftover template text, empty placeholders and repeated shape ids.
- Renders slides to images so you can look at them, and makes a contact sheet.
- Makes the slides only: the analysis and argument are yours.

## See it work

![One infographic slide with a waterfall-style revenue chart and three stat cards, built from made-up data.](../../docs/assets/slidecraft/slidecraft-single-slide.png)

Look for: the chart and stat cards are native, editable PowerPoint objects (made-up data).

![The same chart slide rendered in three themes: classic-navy, bain-red and mckinsey-teal.](../../docs/assets/slidecraft/slidecraft-theme-comparison.png)

Look for: the same content in three colour themes.

![Terminal output of the geometry check: one content-fill warning on the classic demo deck and a clean result on the infographic deck.](../../docs/assets/slidecraft/slidecraft-qa-output.png)

Look for: the checker's two result types. A `FAIL` means a real layout fault, such as a shape off the slide or overlapping siblings, and makes the command exit with code 1. A `WARN` is advice: the deck still builds and the command exits 0, but a human should look. Here the demo deck genuinely gets one WARN: on slide 5 a comparison card is taller than its text needs (about 44% filled). It is left in on purpose to show what a warning looks like. The infographic deck prints `geometry check: clean`.

## How it works

1. Claude writes the deck with the layout kit (`SlideCraftDeck` and its primitives).
2. It saves the `.pptx`.
3. `qa/geometry_check.py` reads the shape positions back from the file and checks them.
4. `scripts/render.py` and `scripts/contact_sheet.py` turn slides into images (via LibreOffice).
5. Claude looks at the images, fixes problems, and repeats a few slides at a time.

## Works on

| macOS | Windows |
|---|---|
| tested | should work, not tested |

## You need

All free. No accounts or API keys.

1. **Claude Code.**
2. **Python 3.10 or newer.** macOS: `brew install python`. Windows: `winget install Python.Python.3.12` (or python.org), then use `py` or `python` where this page says `python3`.
3. **Python packages:** `python3 -m pip install -r requirements.txt` (python-pptx, pyyaml, pillow, pymupdf). If macOS refuses with "externally-managed-environment", use a virtual environment: `python3 -m venv ~/.slidecraft/venv`, then use `~/.slidecraft/venv/bin/python` for all commands.
4. **LibreOffice**, to render slides as images. macOS: `brew install --cask libreoffice`. Windows: `winget install TheDocumentFoundation.LibreOffice`.
5. Optional: Poppler (`brew install poppler`); without it PyMuPDF is used. PowerPoint, to open the final file once.

**Not included**
- **Icons and infographic template slides.** Add your own: [BRING-YOUR-OWN.md](BRING-YOUR-OWN.md). Without icons everything still builds; icon spots show a plain dot with a message.
- **Anthropic's `pptx` skill** (extra file validation and XML editing). Optional; get it from Anthropic if you want it. slidecraft does not need it.

Your own notes, themes and icons are kept in `~/.slidecraft` (change with `SLIDECRAFT_HOME`), so plugin updates do not overwrite them.

## Set up

Paste this into your Claude Code:

> Install the slidecraft plugin from the claude-toolkit folder. Read its README and skill. Check my computer for Python 3.10+, the packages in requirements.txt and LibreOffice, tell me what is missing and ask before installing anything or changing settings. Then run the demos from a copy of the folder, show me the contact sheet, and tell me honestly what did not work.

## Check it works

From a copy of this folder:

```
python3 demo/build_demo.py
python3 qa/geometry_check.py demo/out/demo_classic.pptx
python3 demo/infographic_kit_demo.py
python3 scripts/contact_sheet.py demo/out/infographic_kit_demo.pptx
```

Success: decks are saved under `demo/out/`, the checker reports no FAIL, and the last command prints the path of an image showing every slide. A WARN on the classic demo deck (see above) is expected. Messages saying an icon "is not installed" are expected until you add icons.

## Quick reference

| Item | What it is |
|---|---|
| `demo/build_demo.py` | Builds the seven-slide classic demo deck |
| `demo/infographic_kit_demo.py` | Builds the infographic demo deck |
| `qa/geometry_check.py deck.pptx` | Layout check; exit 1 on any FAIL |
| `scripts/contact_sheet.py deck.pptx` | One image of all slides |
| `scripts/render.py` | Render slides to images |
| `themes/themes.yaml`, `themes/extra_themes.yaml` | Built-in themes |
| [BRING-YOUR-OWN.md](BRING-YOUR-OWN.md) | Add icons and your own template |
| `SLIDECRAFT_HOME` | Where your notes, themes and icons live (default `~/.slidecraft`) |

## If something breaks

See [../../CLAUDE.md](../../CLAUDE.md): fix small things and send a pull request, otherwise open an issue.

## Credits and terms

- The ten `tf-` themes use palettes from Anthropic's theme-factory skill (Apache 2.0, `themes/EXTRA_THEMES_LICENSE.txt`).
- `skills/slidecraft/references/seasonedslides-skill.md` is a friend's work, included with permission and **not** covered by this repository's licence.
