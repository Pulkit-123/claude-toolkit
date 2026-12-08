> **macOS: works** (the author uses it). **Windows: should work (text files only), not tested.** This is the author's current version with personal examples removed; an update is pending.

# researchcraft

## What it does

A research skill for Claude Code. When a question needs facts from the world, it has Claude scope the question, search live, rank sources by authority, match the depth to what is at stake, check citations and say what could not be confirmed. Nine profiles cover cases such as vendor, market, career, technical, legal and literature research.

**The rules encode one person's preferences** (they favor live searching, ranges over single estimates and blunt findings). Ask your own Claude to adapt them to you.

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

## If something breaks

See [../../CLAUDE.md](../../CLAUDE.md): fix small things and send a pull request, or open an issue.
