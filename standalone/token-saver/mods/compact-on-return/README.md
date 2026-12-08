# compact-on-return (optional)

When you type after a break of 60 minutes or more, in a session of 250k tokens or more,
your message is held, the session is compacted, and the message is sent again by itself.
It never acts during a running session. Messages with attachments or @file mentions,
slash commands and automated messages go through untouched. Any failure sends your message.

- Settings: `minTokens` (250000), `idleMinutes` (60).
- Needs Claude Code 2.1.334 or later. Tested on macOS; should work on Windows and Linux, not tried there.
- Tests: `claude plugin test <this folder>`.
- Switch off: disable the plugin `compact-on-return@token-saver-mods`.
- Checked by its author on macOS: 12 tests pass on 2.1.334 and 2.1.335, and one real compact-and-resend in
  an app-style session with the limits set to zero (about 29k tokens down to 4k, the answer kept the facts).
  Not yet seen: a real 250k compaction, or how the held message
  looks in the desktop window.
