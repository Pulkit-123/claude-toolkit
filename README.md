# claude-toolkit: plugins, skills and tools for Claude Code

A free, open-source (MIT) collection of Claude Code plugins, skills and Python tools: Word document and PowerPoint slide generation, writing and research skills, a second-opinion reviewer, a Python code quality gate for AI-written code, token saving, and more. Built on a Mac; take only the ones you want.

**Easy start:** download or clone this repo, open the folder in Claude Code, and say:

> Read CLAUDE.md and the README. Tell me what is here, then help me set up the tools I choose.

**Even easier start:** give the link to this repo "https://github.com/Pulkit-123/claude-toolkit" directly to a New Claude Code Session, and say:

> Go to https://github.com/Pulkit-123/claude-toolkit and read CLAUDE.md and the README. Tell me what is there, then help me set up the tools I choose.

## The tools

| Tool | What it does | macOS | Windows | You need | Update |
|---|---|---|---|---|---|
| [doccraft](plugins/doccraft) | Writes structured Word documents | Works | Fixed, not tested | Python 3.10+; LibreOffice optional | Current |
| [Gemini second opinion](plugins/gemini-second-opinion) | Another model reviews plans and stuck problems | Works | Fixed, not tested | uv; your own free Gemini key (others optional) | Current |
| [slidecraft](plugins/slidecraft) | Builds designed PowerPoint decks | Works | Experimental | Python 3.10+, LibreOffice | Pending |
| [writecraft](plugins/writecraft) | Writing skill | Works | Should work, not tested | Claude Code only | Pending |
| [researchcraft](plugins/researchcraft) | Research skill | Works | Should work, not tested | Claude Code with web search | Pending |
| [Token saver](standalone/token-saver) | Cuts Claude Code token use | Works | Fixed, not tested | Python | Current |
| [Add-on switcher](standalone/addon-switcher) | Switches plugins on and off per project | Works | Fixed, not tested | Python, `claude` command | Current |
| [Chat to PDF](standalone/chat-export) | Exports Claude Code and Claude Chat conversations as PDFs | Works | Claude Code export tested; newest features not | Python 3.11+, Chrome or Edge | Current |
| [NotebookLM course sync](standalone/course-notebook) | One notebook per course folder | Works | Fixed, not tested | notebooklm-py, Google account | Current |
| [cleancheck](standalone/cleancheck) | Python and JS code quality checker with no AI and no installs | Works | Not tested | Python 3.11+ | Current |
| [Code quality gate](standalone/buildkit) | One command: tests, ruff, vulture, complexity, architecture checks; Claude Code Stop hook | Works | Not tested | Python 3.11+, free pip tools (see SETUP.md) | Current |
| [reuse-map](standalone/reuse-map) | Prints a compact map of the functions already in a project, so Claude reuses code instead of duplicating it | Works | Not tested | Python 3.11+ | Current |
| [modular-python starter](standalone/modular-python-starter) | Copier template for a Python project with domain, services and adapters layers, boundary checks and the gate already wired in | Works | Not tested | Python 3.11+, `pip install copier` | Current |
| [Instinct link](standalone/instinct-link) | Claude talks to one iMessage contact | Works | Not possible | iMessage, Full Disk Access | Current |
| [LMS Sync](standalone/lms-sync) | ISB Moodle files and deadlines (separate repo) | Works | Works (automated checks) | Your ISB login | Current |

"Works" on macOS means the author uses it there. The copies here may differ slightly, because personal details were removed.

Each tool's folder has its own page: requirements, how to get any key, a prompt to paste into your Claude, and how to check it works.

## Install

**Plugins** (the first five in the table), inside Claude Code:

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
