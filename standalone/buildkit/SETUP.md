# Setting up the whole code-quality setup (exact sources)

Everything here can be pulled from its original source. Nothing third-party is copied into this repo.

## 1. The checkers (pip, free)
```
pip install ruff vulture complexipy import-linter tach
```
Used by the gate: ruff (lint), vulture (dead code), complexipy (cognitive complexity), import-linter (architecture contracts, only where a project has a `.importlinter` file). tach is optional and not run together with import-linter. Run the gate with `python3 gate.py <folder>`.

## 2. Stop hook (every folder, optional, ask first)
Merge this into `~/.claude/settings.json` under `hooks`, after backing the file up. Use the real path to `gate.py`:
```json
{"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "python3 /path/to/standalone/buildkit/gate.py --hook"}]}]}}
```
It checks only the Python files you changed (git's list in a git repo, otherwise files edited in the last 45 minutes), so old code does not block you, does nothing in folders without Python files or with a `.gate-off` file, skips when the hook has already fired once, and never blocks on its own errors. Optional `timeout: 30` on the hook entry is sensible.

## 3. Claude Code skills this approach uses (install from their own marketplaces)
| Skill | What for | Source |
|---|---|---|
| improve-codebase-architecture, tdd, to-spec, implement-spec | find shallow modules, test-first, spec to code | mattpocock-skills in claude-plugins-official |
| modern-python | uv, ruff, ty project setup | modern-python in Trail of Bits skills |
| semgrep-rule-creator | custom code rules | Trail of Bits skills |
| superpowers | plan, test, review discipline (has hooks: ask first) | superpowers in claude-plugins-official |
| code-simplifier | tidy finished code | claude-plugins-official |

Install: `/plugin marketplace add <source>` then `/plugin install <name>@<marketplace>`.

## 4. Keep the rules short
Research found long instruction files do not improve results and cost more ([arXiv 2602.11988](https://arxiv.org/abs/2602.11988)). Put what a tool can check into the gate, and keep CLAUDE.md or AGENTS.md under about 60 lines.

## 5. Baseline for existing code
`python3 gate.py --init <folder>` once (writes `.cleancheck-baseline.json` and `.gate-baseline.json`); after that only new problems fail.

## 6. Standards file
`CODING-BRIEF.md` is the short list of rules to paste into your CLAUDE.md or AGENTS.md (keep it that short).
