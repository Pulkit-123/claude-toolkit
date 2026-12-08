# slidecraft

> **macOS: works** (the author uses it). **Windows: experimental** — ask your Claude to check it on your computer before relying on it. An update of this tool is still pending.

## What it does
A Python layout kit and a Claude skill for building designed PowerPoint decks: infographic forms, editable charts, themes or your own template, an overlap/overflow checker and slide-image previews. It makes the slides; the analysis and argument are yours.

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

Success: decks are saved under `demo/out/`, the checker reports no FAIL, and the last command prints the path of an image showing every slide. Messages saying an icon "is not installed" are expected until you add icons.

## If something breaks
See [CLAUDE.md](../../CLAUDE.md): fix small things and send a pull request, otherwise open an issue.

## Credits and terms
- The ten `tf-` themes use palettes from Anthropic's theme-factory skill (Apache 2.0, `themes/EXTRA_THEMES_LICENSE.txt`).
- `skills/slidecraft/references/seasonedslides-skill.md` is a friend's work, included with permission and **not** covered by this repository's licence.
