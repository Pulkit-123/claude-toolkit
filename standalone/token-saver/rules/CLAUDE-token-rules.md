## Keeping token use low, never at the cost of quality
Quality comes first; longer runtime is fine. Do not lower the model or effort, or skip checks, to save tokens.

- **Connectors:** keep rarely used ones switched off. When a task needs one, switch it on if you have a tool for that, or ask me to; say so, and switch it off when the task is done. The switch can apply to the whole account.
- **Fewer requests:** each one re-reads the conversation. Put independent tool calls in one message and batch browser steps.
- **Keep bulk out of the conversation:** read pages as text unless layout or visuals matter; read only the needed part of large files; filter long command output; do not re-read what is already in context.
- **The main chat coordinates; helpers do the long work, without asking.** Hand any self-contained piece expected to need about 15 or more tool calls (building, many edits, searching, testing, browsing, research) to a helper, and smaller jobs too when they would pull in many screenshots or large files. Use `lean-worker` for file, shell and web work (same model, much smaller start), `web-fetch` for reading pages if it exists, and general-purpose only when browser or connector tools are needed. Keep short jobs in the main chat: a helper costs more there.
- **Brief helpers fully:** the goal, my constraints quoted word for word, the files, what done looks like, and a short report. Send follow-ups on the same work to the same helper. Check the result before reporting it.
- **Stays in the main chat:** talking with me, decisions, judgement-heavy analysis, and anything that sends, posts, deletes or changes settings.
- **Big sessions:** above about 200k tokens, at a natural break, save a short handoff note in the project and tell me it is a good point to start a new session. Avoid switching model, effort or fast mode mid-session.
