# modular-python (Copier template)

A small Python starter whose layout and checks keep code modular by default, with the quality gate (`gate.py`) already wired in. Python only.

## Use
```
pipx install copier        # or: pip install copier
copier copy --trust <path-or-git-url-to-this-folder> my-new-project
```
`--trust` is needed because the template runs `git init` after copying.

## Questions
| Name | Meaning | Default |
|---|---|---|
| project_name | Human-readable name | My Project |
| package_name | snake_case import name, validated | derived from project_name |
| one_line_description | Used in pyproject, README, CLAUDE.md | A modular Python project. |
| python_version | Minimum Python, `3.x` | 3.11 |
| gate_path | Folder holding `gate.py`, written into CLAUDE.md | `<PATH-TO-BUILDKIT>` (placeholder; replace it) |

## What you get
`src/<package>/{domain,services,adapters}` plus `cli.py`; tests; ruff, vulture and import-linter config in `pyproject.toml`; `gate.toml`; `CODING-BRIEF.md`; `CLAUDE.md`. import-linter enforces `cli > adapters > services > domain` and forbids `domain` importing the other layers, so a boundary break fails `lint-imports`.

## Update
In a generated project (needs a clean git state and `.copier-answers.yml`):
```
copier update --trust
```
Copier re-applies template changes and merges them with your edits; resolve any conflicts it reports. Keep `.copier-answers.yml` committed. To change an answer, run `copier update --trust --defaults` after editing nothing by hand, or answer the questions again with `copier update --trust`.

## Layout of this repo
`copier.yml` (questions, tasks) and `template/` (the files, selected by `_subdirectory`). Files ending `.jinja` are rendered; the suffix is removed.
