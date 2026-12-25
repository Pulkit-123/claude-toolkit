# Built on other people's tools

Nothing below is copied into this repo (apart from the items listed in [NOTICE.md](NOTICE.md)). Each tool is installed from its own source, keeps its own licence, and is used by calling it, never by modifying it. This page says what each one is, why it is wired in, how, and how to install it.

## Checkers used by the code quality tools

Used by [Code quality gate](standalone/buildkit). Install all with `pip install ruff vulture complexipy import-linter tach` (details in [SETUP.md](standalone/buildkit/SETUP.md)).

| Tool | What it checks | Why it is in the gate | How it is wired |
|---|---|---|---|
| [ruff](https://github.com/astral-sh/ruff) | Lint and style | Catches common mistakes fast, and can auto-fix | `gate.py` runs it as a subprocess on the folder (`--fix` applies fixes); the Stop hook runs it on changed files only |
| [vulture](https://github.com/jendrikseipp/vulture) | Dead code | AI-written code often leaves unused helpers behind | Run at `--min-confidence 80`; `vulture_whitelist.py` lists intended exceptions |
| [complexipy](https://github.com/rohaquinlop/complexipy) | Cognitive complexity | Flags functions too tangled to review | Run with `--failed --plain`; its results can be baselined |
| [import-linter](https://github.com/seddonym/import-linter) | Architecture rules between layers | Stops a lower layer importing a higher one | Run only if the project has an import-linter config; the starter template ships one |
| [tach](https://github.com/gauge-sh/tach) | Module boundaries (alternative) | Optional second way to express boundaries | Run only if `tach.toml` exists; not run together with import-linter |

[cleancheck](standalone/cleancheck) is the author's own and needs none of these. The gate calls it too.

## Libraries the plugins and tools use

| Library | Used by | Why | Install |
|---|---|---|---|
| [python-docx](https://github.com/python-openxml/python-docx), lxml | doccraft | Build and inspect `.docx` files | `pip install -r requirements.txt` in the plugin folder |
| [mistune](https://github.com/lepture/mistune), [PyYAML](https://pyyaml.org/) | doccraft | Read the Markdown and front matter that describe a document | same |
| [python-pptx](https://github.com/scanny/python-pptx), Pillow, PyYAML | slidecraft | Build `.pptx` decks and images | same |
| [PyMuPDF](https://github.com/pymupdf/PyMuPDF) | doccraft, slidecraft | Page previews and checks when poppler is absent. **AGPL or commercial licence**: see [NOTICE.md](NOTICE.md) | same |
| [LibreOffice](https://www.libreoffice.org/) (optional program) | doccraft, slidecraft | Turns Word and PowerPoint files into pages so layout can be checked | macOS `brew install --cask libreoffice`; Windows `winget install TheDocumentFoundation.LibreOffice` |
| [Python-Markdown](https://github.com/Python-Markdown/markdown) | chat-export | Render chat text | Bundled in `standalone/chat-export/app/vendor/` with its notice |
| [poppler](https://poppler.freedesktop.org/) (GPL program) | casecraft (needed); doccraft, slidecraft (optional) | Reads PDF text and draws page images | macOS `brew install poppler`; Windows: see the casecraft README |
| [notebooklm-py](https://github.com/teng-lin/notebooklm-py) | course-notebook | The unofficial `notebooklm` command that creates notebooks and uploads files. It uses undocumented Google interfaces and can break | `uv tool install "notebooklm-py[browser]"` |
| [Copier](https://github.com/copier-org/copier) | modular-python-starter | Generates a project from the template | `pipx install copier` or `pip install copier` |
| [uv](https://github.com/astral-sh/uv) | gemini-second-opinion | Fetches Python and the packages the plugin's server needs | `brew install uv`; Windows `winget install --id=astral-sh.uv -e` |
| Gemini, Mistral, Groq, Cohere, Cloudflare, OpenRouter (outside services) | gemini-second-opinion | Independent second opinions. Prompts leave your computer: read the privacy table in its README | Your own keys; see its README |
| [Playwright](https://github.com/microsoft/playwright) (Apache-2.0), [axe-core](https://github.com/dequelabs/axe-core) (MPL-2.0) | stresskit | Drive the browser and check accessibility | `npm install` in the tool folder, then `npx playwright install chromium` |
| [Google Antigravity](https://antigravity.google) command line `agy` | agy-link | The second coding agent. Your project files go to Google | Install and sign in yourself |
| [Cloudflare Workers](https://workers.cloudflare.com/) and GitHub (outside services) | bugbutton (upload only) | Receive reports and file them as issues | Your own accounts; see its SETUP.md |
| [FFmpeg](https://ffmpeg.org/) (optional program) | gamefeel | Only to regenerate the sounds | `brew install ffmpeg`; Windows `winget install Gyan.FFmpeg` |

## Recommended alongside, not included

| Tool | What it does | Licence | Install |
|---|---|---|---|
| [agent-librarian](https://github.com/gesposito/agent-librarian) | Memory hygiene for coding agents: where each note came from, contradictions, stale items, unused tools. Changes are logged and can be undone | MIT (its LICENSE file) | Needs Bun. In its folder: `bun install`, `bun bin/install.ts --dry-run`, then `bun bin/install.ts` |
| [OpenDataLoader PDF](https://github.com/opendataloader-project/opendataloader-pdf) | Parses PDFs into Markdown, JSON with positions, or HTML, locally | Apache-2.0 | Needs Java 11+. `pip install -U opendataloader-pdf` |

## Ideas and skills the approach draws on

[SETUP.md](standalone/buildkit/SETUP.md) lists optional Claude Code skills that pair well with the gate (mattpocock-skills, Trail of Bits skills, superpowers, code-simplifier), with the marketplace each comes from. Install them with `/plugin marketplace add <source>` then `/plugin install <name>@<marketplace>`. The advice to keep instruction files short follows [arXiv 2602.11988](https://arxiv.org/abs/2602.11988).

## Sources behind flowcraft

`design-contract`'s flow and platform rules were written after reading the sources listed in its [SOURCES.md](plugins/flowcraft/skills/design-contract/references/SOURCES.md), and [REFERENCES.md](plugins/flowcraft/skills/design-contract/references/REFERENCES.md) links example projects with their licences; nothing is copied from them. It mentions `ui-ux-pro-max`, `frontend-design` and `impeccable` as optional skills you install yourself.

## Licences

Each project above keeps its own licence. Check it before building one into a product or online service.
