# stresskit

## What it does
Tries to break a web app you built before you call it done: offline, slow and error responses, empty, huge and odd data, narrow screens, accessibility rules, your own checks and a seeded random walk. Prints a short report. Web apps only.

## Works on
| System | Status |
|---|---|
| macOS | tested (unit tests and a run on the bundled example) |
| Windows | not tested; `--app` mode uses a POSIX process group, so start the app yourself and use `--url` |

## You need
1. Node.js 20 or newer: https://nodejs.org (free; macOS and Windows installers).
2. In this folder: `npm install` (Playwright and axe-core; a download).
3. `npx playwright install chromium` (a browser download).
4. The bundled example also needs Python 3 (`python` on Windows, edit `example/stress/invariants.json`).

No accounts or keys. The test browser is blocked from the internet.

## Set up
Paste into your Claude Code:

> Read standalone/stresskit/README.md and SKILL.md. Ask me, then run npm install and install Chromium in that folder. Run the example. Then draft a stress/invariants.json for my app, and let me approve the expected values myself.

## Check it works
From this folder:
```bash
node --test tests/*.test.mjs
node stress run --project example/stress --app example/app
```
Success: tests pass and the report says `FAILURES: none found` (and `NOT APPROVED yet`, which is expected until you run `node stress approve --project example/stress` yourself).

Only point it at a local copy of an app, never a live one.

## If something breaks
See [CLAUDE.md](../../CLAUDE.md): fix small things and send a pull request, otherwise open an issue.
