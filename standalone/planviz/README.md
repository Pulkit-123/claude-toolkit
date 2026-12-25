# planviz

## What it does
Keeps one `plan.json` per big project and renders it as one view-only `plan.html` (flow and board views, open decisions, checked steps). Claude writes the plan; you read the page. For multi-phase work only (about 6 steps or more).

## Works on
| System | Status |
|---|---|
| macOS | tested |
| Windows | fixed for Windows (file locking), not tested on Windows |

## You need
Python 3.10 or newer, standard library only (https://www.python.org/downloads/, free, macOS and Windows). No network, accounts or keys.

## Set up
Paste into your Claude Code:

> Read standalone/planviz/README.md and SKILL.md. With my yes, copy the folder to ~/.claude/skills/planviz so you use it on multi-phase projects. Do not add the hook unless I ask.

## Check it works
From this folder:
```bash
python3 -m unittest discover -s tests
python3 pv.py --file /tmp/demo/plan.json init "Demo" "Try planviz"
```
On Windows use `python` and another folder instead of `/tmp/demo`. Success: the tests end with `OK`, and `plan.html` appears beside `plan.json`. A sample page is `examples/sample_plan.html`.

## Commands
`init`, `phase add`, `step add`, `start`, `done`, `block`, `skip`, `decide`, `answer`, `supersede`, `brief`, `check`, `build`, `pulse`, `share` (writes a local zip, uploads nothing). `python3 pv.py -h` lists them.

Limits: `--check` runs your command from the plan folder with no sandbox. Writes holding emails, keys or phone numbers are refused unless you give `--allow-sensitive "reason"`.

## If something breaks
See [CLAUDE.md](../../CLAUDE.md): fix small things and send a pull request, otherwise open an issue.
