# writecraft

**A writing skill for Claude Code that swaps generic, AI-sounding prose for plain, specific writing.**

![A generic AI-sounding project update with tell-tale phrases highlighted in red beside a plain, specific rewrite following writecraft's rules (fictional text).](../../docs/assets/writecraft/writecraft-before-after.png)

| At a glance | |
|---|---|
| For | Anyone who has Claude write emails, reports, messages or other documents |
| Type | Plugin (install with /plugin) |
| Works on | macOS: works (the author uses it) · Windows: should work (text files only), not tested |
| Needs | Claude Code only. No keys, accounts or packages |
| Version | 0.4.0 |

This is the author's current version with personal examples removed.

## What it does

- Loads rules for voice and banned phrases when you ask for a document or message.
- Picks the interaction mode: discuss first, edit in place, critique and so on.
- Sets tone and depth to suit the reader.
- Sets a target: read as human-written, show the reasoning, or write for one named person.
- Matches a profile for the format (email, report, résumé, deck copy and more).
- Is not meant for code, commit messages or PR descriptions.

**The rules encode one person's preferences.** Some are strong: no em dashes at all, a specific formatting spec for academic writeups, discuss before building a file. Ask your own Claude to adapt them to you.

## See it work

The before and after above is fictional text. Look for: the red phrases on the left are the tell-tale ones; the right side says the same thing with specifics.

Quick test in a new session: ask "Draft a two-line message to my team saying the review moves to Friday." You should get a short draft with no em dash in it.

## How it works

![Steps from a request to a draft: read three core files, pick mode, register and depth, match a format profile, draft under the rules, optional Word file.](../../docs/assets/writecraft/writecraft-how-it-works.png)

1. You ask for a document or message and the skill opens.
2. Claude reads the three core files under `skills/writecraft/reference/`.
3. It picks the mode, register and depth.
4. It matches a format profile from `reference/profiles/`.
5. It drafts under the rules.
6. Optional: it hands the result to doccraft for a Word file.

## Works on

| System | Status |
|---|---|
| macOS | Works (the author uses it) |
| Windows | Should work (text files only), not tested |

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

## Quick reference

| File | What it holds |
|---|---|
| `skills/writecraft/SKILL.md` | When the skill applies and how it runs |
| `skills/writecraft/reference/constitution.md` | Voice and banned phrases |
| `skills/writecraft/reference/modes.md` | Interaction modes |
| `skills/writecraft/reference/register-and-depth.md` | Tone and depth |
| `skills/writecraft/reference/targets/` | What the piece is optimised for: human, reasoning, person |
| `skills/writecraft/reference/detector-check.md` | Recording a detector score without treating it as a target |
| `skills/writecraft/reference/profiles/` | One profile per format (18 files) |
| `skills/writecraft/reference/docx-handoff.md` | Passing the result to doccraft |

## If something breaks

See [../../CLAUDE.md](../../CLAUDE.md): fix small things and send a pull request, or open an issue.
