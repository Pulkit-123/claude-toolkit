> **macOS: works** (the author uses it). **Windows: should work (text files only), not tested.** This is the author's current version with personal examples removed; an update is pending.

# writecraft

## What it does

A writing skill for Claude Code. When you ask for a document or message, it loads rules for voice and banned phrases, the interaction mode (discuss first, edit in place, critique and so on), tone and depth, and a profile for the format (email, report, résumé, deck copy and more). It is not meant for code, commit messages or PR descriptions.

**The rules encode one person's preferences** (some are strong (no em dashes at all, a specific formatting spec for academic writeups, discuss before building a file)). Ask your own Claude to adapt them to you.

## You need

- Claude Code. No keys, accounts or packages.
- Optional: the `doccraft` plugin, only if you want the result rendered as a Word file.

## Set up

```
/plugin marketplace add Pulkit-123/claude-toolkit
/plugin install writecraft@claude-toolkit
```

Then paste this into Claude Code:

> Read the writecraft plugin's README.md and skills/writecraft/SKILL.md. Its rules are another person's
> preferences. Summarize the strongest ones for me, ask which I want to keep, and adapt a copy
> to me. Tell me where the copy will live (plugin updates can overwrite edits to the installed
> files), and ask before changing any file or setting.

## Check it works

Start a new session and ask: "Draft a two-line message to my team saying the review moves to Friday."

Success: Claude opens the writecraft skill, reads the files under `reference/`, and replies with a short draft that has no em dash in it. Skill triggering is a model judgment, so if it does not open, name it: "use writecraft".

## If something breaks

See [../../CLAUDE.md](../../CLAUDE.md): fix small things and send a pull request, or open an issue.
