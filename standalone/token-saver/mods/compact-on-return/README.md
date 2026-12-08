# compact-on-return (optional)

When you type after a break of 60 minutes or more, in a session of 250k tokens or more,
your message is held, the session is compacted, and the message is sent again by itself.
It never acts during a running session. Messages with attachments or @file mentions,
slash commands and automated messages go through untouched. Any failure sends your message.

- Settings: `minTokens` (250000), `idleMinutes` (60).
- Needs Claude Code 2.1.334 or later. macOS or Linux only (it uses `tail`).
- Tests: `claude plugin test <this folder>`.
- Switch off: disable the plugin `compact-on-return@token-saver-mods`.
- Checked by its author: 10 tests pass, and one real compact-and-resend in an app-style session
  with the limits set to zero. Not yet seen: a real 250k compaction, or how the held message
  looks in the desktop window.
