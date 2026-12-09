# modular-python-starter

**A Copier template that starts a Python project with a layered layout and automatic checks, so code stays modular from day one.**

![Diagram of layers cli, adapters, services, domain with allowed downward imports and forbidden upward imports.](../../docs/assets/modular-python-starter/starter-layers.png)

| At a glance | |
|---|---|
| For | Anyone starting a new Python project, especially with AI writing the code |
| Type | Standalone (plain files, a Copier template) |
| Works on | macOS: works (the author uses it), see limits below · Windows: not tested |
| Needs | [Copier](https://copier.readthedocs.io) (`pipx install copier` or `pip install copier`), git |
| Version | current |

Python only.

## What it does
- Generates `src/<package>/{domain,services,adapters}` plus `cli.py`, with tests.
- Configures ruff, vulture and import-linter in `pyproject.toml`.
- Wires in the quality gate (`gate.py`) through `gate.toml`.
- Adds `CODING-BRIEF.md` and `CLAUDE.md` so an AI assistant follows the same rules.
- Enforces `cli > adapters > services > domain`, and forbids `domain` importing the other layers, so a boundary break fails `lint-imports`.

## See it work
Creating a project, then the generated files and layered folders.

![Terminal showing copier creating a project, then a listing of the generated files and layered folders.](../../docs/assets/modular-python-starter/starter-generated-tree.png)

A boundary check: `lint-imports` passes, then fails with a broken contract after `domain` imports `adapters`. Look for the broken contract line.

![Terminal showing lint-imports passing, then failing with a broken contract after domain imports adapters.](../../docs/assets/modular-python-starter/starter-boundary-break.png)

## How it works
1. `copier copy` asks the questions below.
2. It renders the files in `template/` (files ending `.jinja` are rendered and the suffix removed).
3. It runs `git init` in the new project (this is why `--trust` is needed).
4. You work inside the layers; the gate and import-linter fail if a layer imports upward.

The template is `copier.yml` (questions, tasks) and `template/` (the files, selected by `_subdirectory`).

## Works on
No platform test results are recorded for this template. `import-linter` only works after `pip install -e ".[dev]"` in the generated project. `copier update` was not tested. Windows: not tested.

## You need
- Copier: `pipx install copier` (or `pip install copier`).
- git (the template runs `git init`).
- Python 3.11 or newer by default (the `python_version` question sets the minimum).

## Set up
```
pipx install copier        # or: pip install copier
copier copy --trust <path-or-git-url-to-this-folder> my-new-project
```
`--trust` is needed because the template runs `git init` after copying.

| Question | Meaning | Default |
|---|---|---|
| project_name | Human-readable name | My Project |
| package_name | snake_case import name, validated | derived from project_name |
| one_line_description | Used in pyproject, README, CLAUDE.md | A modular Python project. |
| python_version | Minimum Python, `3.x` | 3.11 |
| gate_path | Folder holding `gate.py`, written into CLAUDE.md | `<PATH-TO-BUILDKIT>` (placeholder; replace it) |

## Check it works
In the generated project:

```bash
pip install -e ".[dev]"
lint-imports
```

Success: `lint-imports` reports the contracts as kept. Without the editable install it will not work. To see a failure, make `domain` import from `adapters` and run it again.

## Quick reference

| Item | What it is |
|---|---|
| `src/<package>/domain`, `services`, `adapters`, `cli.py` | the layers |
| `pyproject.toml` | ruff, vulture, import-linter config |
| `gate.toml` | gate settings |
| `CODING-BRIEF.md`, `CLAUDE.md` | rules for AI assistants |
| `.copier-answers.yml` | your answers; keep it committed |

Updating a generated project (needs a clean git state and `.copier-answers.yml`; not tested here):

```
copier update --trust
```

Copier re-applies template changes and merges them with your edits; resolve any conflicts it reports. To change an answer, run `copier update --trust --defaults` after editing nothing by hand, or answer the questions again with `copier update --trust`.

## If something breaks
See [CLAUDE.md](../../CLAUDE.md): fix small things and send a pull request, otherwise open an issue.
