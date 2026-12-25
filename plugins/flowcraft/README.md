# flowcraft

**Three Claude Code skills for building things people use: apps, sites, dashboards, command-line tools.**

| At a glance | |
|---|---|
| For | Anyone who gets working code that still feels unfinished or confusing |
| Type | Plugin (install with /plugin) |
| Works on | macOS: written there · Windows: not tested |
| Needs | Claude Code. Python 3 for `shape`'s scripts. Web search for references |
| Version | 0.1.2 |

**New and lightly tested:** the scripts have tests; the skills have had one trial on a copy of a small web portal, not yet a full build from scratch.

## The three skills

| Skill | When | What it does |
|---|---|---|
| `shape` | The idea is vague | Drafts the flow as a diagram with failure states, rules and a first slice |
| `user-flow` | Before and after code | Breaks the journey into steps, seams and states; keeps one name and one behaviour per thing; walks the built product |
| `design-contract` | Anything with a screen | Spacing, type, colour, components, states and a checklist that needs screenshots |

It checks that a design agrees with itself. It cannot tell you it is what people need.

## Set up

```
/plugin marketplace add Pulkit-123/claude-toolkit
/plugin install flowcraft@claude-toolkit
```

Skills do not always start on their own. To make these run every time, add this to your `~/.claude/CLAUDE.md`:

```
Before building or changing anything a person uses (not decks or documents): use `shape` if the idea is
vague, then `user-flow`, then `design-contract`. Do not wait to be asked.
```

## Check it works

```
cd skills/shape/scripts && python3 -m unittest test_scripts
```

Then, in a new session, ask "I want to build a reading-list app". You should get a drafted flow to correct, not a list of questions.
