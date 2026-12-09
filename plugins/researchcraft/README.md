# researchcraft

**A research skill for Claude Code that searches live, ranks sources, and tells you what it could not confirm.**

![An unsourced one-line answer with its problems marked beside the answer structure researchcraft asks for, with bracketed slots.](../../docs/assets/researchcraft/researchcraft-before-after.png)

| At a glance | |
|---|---|
| For | Anyone who asks Claude questions that need facts from the world |
| Type | Plugin (install with /plugin) |
| Works on | macOS: works (the author uses it) · Windows: should work (text files only), not tested |
| Needs | Claude Code with web search and web fetch. No keys or extra packages |
| Version | 0.2.0 |

This is the author's current version with personal examples removed; an update is pending.

## What it does

- Scopes the question before searching.
- Searches live instead of answering from memory.
- Ranks sources by authority.
- Matches the depth of work to what is at stake.
- Checks citations and says what could not be confirmed.
- Nine profiles cover cases such as vendor, market, career, technical, legal and literature research.

**The rules encode one person's preferences:** they favor live searching, ranges over single estimates and blunt findings. Ask your own Claude to adapt them to you.

## See it work

The picture above contrasts a bare, unsourced answer with the answer structure the skill asks for. Look for the marked problems on the left and the slots on the right.

Quick test in a new session: ask "Quick one: what is the current policy interest rate in the US?" You should see a web search first, then the figure with a date and a source.

## How it works

![Steps from a question to findings: read core files, read the stakes, pick a process mode, search live and rank sources in five tiers, report with confidence.](../../docs/assets/researchcraft/researchcraft-how-it-works.png)

1. You ask a question that needs facts and the skill opens.
2. Claude reads the core files under `skills/researchcraft/reference/`.
3. It reads the stakes and picks a process mode.
4. It searches live and ranks sources in five tiers.
5. It reports findings with a confidence level.

## Works on

| System | Status |
|---|---|
| macOS | Works (the author uses it) |
| Windows | Should work (text files only), not tested |

## You need

- Claude Code with web search and web fetch available. No keys or extra packages.
- Optional: a second-model reviewer (such as the `gemini-second-opinion` plugin, which has its own requirements) and the `writecraft` plugin for the final prose. The skill mentions other tools by name; it works without them.

## Set up

```
/plugin marketplace add Pulkit-123/claude-toolkit
/plugin install researchcraft@claude-toolkit
```

Then paste this into Claude Code:

> Read the researchcraft plugin's README.md and skills/researchcraft/SKILL.md. Its rules are another person's
> preferences. Summarize the strongest ones for me, ask which I want to keep, and adapt a copy
> to me. Tell me where the copy will live (plugin updates can overwrite edits to the installed
> files), and ask before changing any file or setting.

## Check it works

Start a new session and ask: "Quick one: what is the current policy interest rate in the US?"

Success: Claude opens the researchcraft skill, runs a web search before answering, and gives the figure with a date and a source. Skill triggering is a model judgment, so if it does not open, name it: "use researchcraft".

## Quick reference

| File | What it holds |
|---|---|
| `skills/researchcraft/SKILL.md` | When the skill applies and how it runs |
| `skills/researchcraft/reference/constitution.md` | Core rules |
| `skills/researchcraft/reference/process.md` | Process modes |
| `skills/researchcraft/reference/rigor-calibration.md` | Matching depth to stakes |
| `skills/researchcraft/reference/profiles/` | The nine profiles |

## If something breaks

See [../../CLAUDE.md](../../CLAUDE.md): fix small things and send a pull request, or open an issue.
