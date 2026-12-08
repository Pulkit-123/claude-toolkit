# Claude token saver

Settings and habits that cut how many tokens Claude Code uses, without switching to a
weaker model or lower effort. For Claude Code, including the Code tab of the desktop app.
Plain claude.ai chat only benefits from the connector tip.

## Quickest setup

1. Unzip this folder somewhere permanent (not Downloads).
2. Open the folder in Claude Code.
3. Send this:

> Read SETUP.md and set this up for me. Show me each change and ask before making it.

## Why it works

Every request re-reads the whole conversation. After about an hour idle, the next request
also has to store all of it again. So the savings come from **smaller conversations,
fewer requests and less loaded at the start**.

## What you get

| Change | What it does | Worth it? |
|---|---|---|
| Auto-compact at 400k | Long sessions are summarised before they get huge | Biggest single gain |
| Unused connectors and plugins off | Less loaded into every session | Small, easy |
| `lean-worker` helper | Long jobs run in a side agent that starts near 10k tokens, against about 51k for the standard one | Large if you do long jobs |
| Rules in `CLAUDE.md` | Claude batches calls, reads less and delegates long work | Makes the helper get used |
| Usage report | Shows where your own tokens go, offline, using none | Run it first |
| compact-on-return (optional) | Compacts a big session when you come back after a break | Marginal, see below |

## How much to expect

These are **estimates from replaying one heavy user's last month**, not measured results.

| Last month's usage | 100 |
|---|---|
| With a 400k window | about 74 |
| Plus unused connectors off | about 71 |
| Plus lean helpers | about 56 to 62 |

Many Claude Code versions now compact near 400k by default, so you may already have the
first gain. If your sessions are already short, expect much less. compact-on-return added only about
1.5% in the replay without lean helpers, and with them it came out 2% to 5% **worse**.
Skip it unless you often return to very large sessions.

## Habits that matter as much

- **New task, new session.** A new session does not re-read old chats. It loads your setup
  and only the files the task needs.
- **Back after an hour to a big session?** A new session is usually cheaper.
- **Moving a task across?** Ask for a short handoff note first, and read it. In one test,
  a note lost 4 of 51 details and got 1 wrong.
- **Do not set the compact window very low.** In the replay, 200k cost more than 400k.
- **Do not switch model, effort or fast mode mid-session.**

## Check your own numbers

```bash
python3 tools/usage_report.py
```

After a week or two, compare before and after (use the day you set it up):

```bash
python3 tools/usage_report.py --split 2026-12-08
```

The "weighted" figures follow Sonnet 5.5 API price ratios. Anthropic does not publish how
plan limits are counted, so treat them as a guide.

## Limits

- Built and used on macOS. The report and compact-on-return should also run on Windows and
  Linux, but have not been tried there.
- compact-on-return needs Claude Code 2.1.334 or later.
- Claude Code changes often. If a command here is missing, ask Claude for the current one.

## Undo

Delete the added block from `~/.claude/CLAUDE.md`, delete `~/.claude/agents/lean-worker.md`,
run `/autocompact auto`, turn your connectors back on, and disable the plugin.
SETUP.md makes backups of the two files it edits.
