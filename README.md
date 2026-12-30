![claude-toolkit](docs/assets/repo/repo-banner.png)

# claude-toolkit

**A client-agnostic workbench of open-source skills, CLIs and plugins that shift repeatable work into code and lean instructions — improving LLM output quality and cutting token waste across any coding agent, with thin adapters for Claude Code, Antigravity, Codex and others.** MIT licensed. Built on a Mac; take only the tools you want.

## Start in one minute

Give this repo's link to a new Claude Code session and say:

> Go to https://github.com/Pulkit-123/claude-toolkit and read CLAUDE.md and the README. Tell me what is there, then help me set up the tools I choose.

Or download or clone the repo, open the folder in Claude Code and say: "Read CLAUDE.md and the README. Tell me what is here, then help me set up the tools I choose."

## What is in it

![Map of the 22 tools in six groups; the tables below list the same tools](docs/assets/repo/repo-tool-map.png)

![How the toolkit fits together](docs/assets/repo/repo-how-it-fits-together.png)

## See it work

| | |
|---|---|
| ![A Markdown file becomes a finished Word page](docs/assets/doccraft/doccraft-input-vs-output.png) **doccraft:** Markdown in, a validated Word document out. | ![The same slide in three themes](docs/assets/slidecraft/slidecraft-theme-comparison.png) **slidecraft:** one slide, three themes, checked for layout problems. |
| ![The quality gate failing with fix hints](docs/assets/buildkit/gate-fail.png) **Code quality gate:** one command, clear fixes; Claude is sent back to repair its own code. | ![Findings reported by cleancheck](docs/assets/cleancheck/cleancheck-findings.png) **cleancheck:** finds long, tangled and duplicated code with no AI and no installs. |
| ![Import-linter catching a forbidden import](docs/assets/modular-python-starter/starter-boundary-break.png) **modular-python starter:** a forbidden import between layers fails the check. | ![Coding brief versus none, five tasks](docs/assets/ab-trial/ab-trial-summary.png) **Does the coding brief help?** Five small tasks, one model: a signal, not proof. |

## The tools

Every tool has its own page with requirements, setup, a prompt to paste into your Claude, and a check that it works. "Works" on macOS means the author uses it there. The copies here may differ slightly, because personal details were removed.

### Documents and slides

| Tool | What it does | macOS | Windows | You need |
|---|---|---|---|---|
| [doccraft](plugins/doccraft) | Structured Word documents with contents, captions and cross-references | Works | Fixed, not tested | Python 3.10+; LibreOffice optional |
| [slidecraft](plugins/slidecraft) | Designed PowerPoint decks, with a layout check | Works | Experimental | Python 3.10+, LibreOffice |
| [casecraft](plugins/casecraft) | Notes on a business school case, with page references and checked figures; check your course's AI rules first | New; used on two cases | Not tested | Python 3, poppler |
| [readcheck](standalone/readcheck) | Renders PDF/Office files to page images and visible text, flagging hidden text (client-agnostic CLI) | Works | Not tested | Python 3, poppler, LibreOffice; pikepdf/tesseract optional |
| [textclean](standalone/textclean) | Scans and cleans hidden Unicode chars and Word/PDF metadata (client-agnostic CLI) | Works | Not tested | Python 3; pikepdf for PDF |

### Building apps and sites

| Tool | What it does | macOS | Windows | You need |
|---|---|---|---|---|
| [flowcraft](plugins/flowcraft) | Skills for user flow, consistency and screen design (shape, user-flow, design-contract) | New, lightly tested | Not tested | Claude Code; Python for one skill's scripts |
| [value-check](standalone/value-check) | Lean devil's-advocate skill for planning/new features and critical analysis (client-agnostic) | New | Should work, not tested | Any skills-capable agent |
| [planviz](standalone/planviz) | One view-only page that shows a big project's plan, progress and open decisions | Works | Fixed, not tested | Python 3.10+ |
| [stresskit](standalone/stresskit) | Tries to break your web app and prints a short report | Works on its example | Not tested | Node.js 20+, Playwright |
| [Bug Button](standalone/bugbutton) | A report-a-bug button for web, Android and Python apps | Unit tests pass | Not tested | Python or Node; Cloudflare and GitHub only for upload |
| [gamefeel](standalone/gamefeel) | Sound, haptics and music module for Android games | Not heard on a phone | Not tested | Android SDK, Gradle |

### Writing and research

| Tool | What it does | macOS | Windows | You need |
|---|---|---|---|---|
| [writecraft](plugins/writecraft) | Writing skill: voice, structure, banned AI phrases | Works | Should work, not tested | Claude Code only |
| [researchcraft](plugins/researchcraft) | Research skill: live search, ranked sources, honest confidence | Works | Should work, not tested | Claude Code with web search |
| [NotebookLM course sync](standalone/course-notebook) | One NotebookLM notebook per course folder | Works | Fixed, not tested | notebooklm-py, Google account |
| [Chat to PDF](standalone/chat-export) | Exports Claude Code and Claude Chat conversations as PDFs | Works | Claude Code export tested; newest features not | Python 3.11+, Chrome or Edge |

### Code quality

| Tool | What it does | macOS | Windows | You need |
|---|---|---|---|---|
| [cleancheck](standalone/cleancheck) | Python and JS quality checker, no AI, no installs | Works | Not tested | Python 3.11+ |
| [Code quality gate](standalone/buildkit) | One command: tests, ruff, vulture, complexity, architecture; Claude Code Stop hook | Works | Not tested | Python 3.11+, free pip tools (see SETUP.md) |
| [reuse-map](standalone/reuse-map) | Map of existing functions so Claude reuses code instead of duplicating it | Works | Not tested | Python 3.11+ |
| [modular-python starter](standalone/modular-python-starter) | Copier template with layers, boundary checks and the gate wired in | Works | Not tested | Python 3.11+, `pip install copier` |
| [Gemini second opinion](plugins/gemini-second-opinion) | Another model reviews plans and stuck problems | Works | Fixed, not tested | uv; your own free Gemini key (others optional) |

### Claude setup

| Tool | What it does | macOS | Windows | You need |
|---|---|---|---|---|
| [Token saver](standalone/token-saver) | Cuts Claude Code token use without lowering quality; includes a usage report and an idle guard | Works | Fixed, not tested | Python |
| [Add-on switcher](standalone/addon-switcher) | Switches plugins on and off per project | Works | Fixed, not tested | Python, `claude` command |
| [agy-link](standalone/agy-link) | Hands coding tasks to Google Antigravity, tests and reviews the result | Works | Not tested | Python 3.11+, `agy`, a Google account |

### Integrations

| Tool | What it does | macOS | Windows | You need |
|---|---|---|---|---|
| [Instinct link](standalone/instinct-link) | Claude talks to one iMessage contact | Works | Not possible | iMessage, Full Disk Access |
| [LMS Sync](standalone/lms-sync) | Moodle files and deadlines (separate repo) | Works | Works (automated checks) | Your school Moodle login |

**Built on other people's tools:** ruff, vulture, complexipy, import-linter, Copier, python-docx, python-pptx and more. [THIRD-PARTY.md](THIRD-PARTY.md) lists each one with why it is wired in, how, and how to install it.

## Worth installing alongside (other people's tools)

Not copied here: install them from their authors.

| Tool | What it does | Licence | You need |
|---|---|---|---|
| [agent-librarian](https://github.com/gesposito/agent-librarian) | Keeps an agent's memory notes and tool list tidy, with undo | MIT | Bun |
| [OpenDataLoader PDF](https://github.com/opendataloader-project/opendataloader-pdf) | Turns PDFs into Markdown, JSON or HTML on your computer | Apache-2.0 | Java 11+, Python |

## What is in this repository

```
plugins/      Claude Code plugins, installed with /plugin
              casecraft  doccraft  flowcraft  gemini-second-opinion  researchcraft
              slidecraft  writecraft
standalone/   Plain folders of files, no install step
              addon-switcher  agy-link  bugbutton  buildkit  chat-export  cleancheck
              course-notebook  gamefeel  instinct-link  lms-sync  modular-python-starter
              planviz  readcheck  reuse-map  stresskit  textclean  token-saver  value-check
docs/         The project web page and the images used in the READMEs (docs/assets)
zips/         One zip per tool, for download without git
scripts/      Maintainer checks (check_repo.py) and zip builder (make_zips.py)
CLAUDE.md     What Claude should do when helping you use this repo
CONTRIBUTING.md  How to send fixes, feedback or a new tool
THIRD-PARTY.md   Outside tools used, with sources and install steps
```

## Install

**Plugins** (the seven in the plugins folder; swap `doccraft` for the one you want), inside Claude Code:

```
/plugin marketplace add Pulkit-123/claude-toolkit
/plugin install doccraft@claude-toolkit
```

**Everything else** is a folder of files. Clone the repo, or download one zip from [`zips/`](zips):

```
git clone https://github.com/Pulkit-123/claude-toolkit.git
```

On GitHub, open a file in `zips/` and press **Download raw file**.

## Windows, and when something breaks

Most of this has **not been run on Windows**. Ask your Claude to check a tool before relying on it. [CLAUDE.md](CLAUDE.md) tells it what to do: adapt the tool to your computer, send small fixes back as a pull request, and otherwise open an issue.

Never include keys, passwords or personal details in a report.

## Help improve it

This is open source, and fixes and ideas are very welcome:

- **Fixed a bug?** Send a pull request to `main`.
- **Built something on top?** Push it as a branch and open a pull request.
- **Had to correct a tool, or wanted something it lacks?** Tell us with the "Feedback from use" form.
- **Have a tool of your own?** Add it here. New tools are warmly welcome, big or small: see [Add a new tool](CONTRIBUTING.md#add-a-new-tool).

Your Claude can prepare any of these. It will show you exactly what would be shared, with your details removed, and send nothing without your yes. Details: [CONTRIBUTING.md](CONTRIBUTING.md).

**Waiting on a fix?** [Open pull requests](https://github.com/Pulkit-123/claude-toolkit/pulls) are visible to everyone. Nobody has reviewed them yet, so ask your Claude to check one before you use it.

## Licence

[MIT](LICENSE), copyright Pulkit Agrawal (Pulkit-123). Some parts have their own terms: see [NOTICE.md](NOTICE.md). Provided as is, without warranty.

## For the maintainer

After changing a tool, run `python3 scripts/make_zips.py`.
