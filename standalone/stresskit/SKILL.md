---
name: stresskit
description: Stress test a web app we built before calling it done - seeded run of network faults, data extremes, narrow screens, accessibility, rule checks and a random walk, with a short report. Web only.
---

# stresskit

Tools: `KIT` is the folder holding this file (it has `stress`, `lib/` and `node_modules/`). Read the report, not the browser.

## Run

```
"$KIT/stress" run --project <project>/stress --app <app-dir> --port 8791 --seed 1
"$KIT/stress" run --project <project>/stress --url http://127.0.0.1:8791 --seed 1    # already running
```

- `--app` copies the folder to a temp dir and restarts it fresh, so clicking can change data safely.
  With `--url` the flows and the walk are skipped unless `--mutate-ok` (they change data).
- Never point it at a hosted or production app.
- `--only routes|flows|network|data|narrow|walk` repeats one phase. `--steps N` sets the walk length.
- Exit: 0 clean, 1 failures, 2 expected values changed since approval, 3 could not run.
- A full run takes several minutes: start it in the background.

## The project folder (app-specific things live only here)

`invariants.json`:

| Key | Holds |
|---|---|
| `app.start` | command that serves a copy: `{app}`, `{port}`, `{project}` are filled in. It must block outbound network itself if the server can call out |
| `expected` | values agreed with the user. Take them from the spec (FLOW.md), never from what the app happens to do |
| `routes`, `api` | pages to visit; request globs that get faulted (offline, slow, 500, 401) |
| `data` | the list endpoint: `url`, `lists`, `textFields`, `row` selector |
| `checks` | hold on every screen: `{id, rule, on?, js: "E => '' or what is wrong"}` |
| `flows` | do then expect: steps `goto press click fill reload net advance open read readText expect` |
| `walk` | `keys` to press, `skip` selector |
| `notTested` | what this project's rules leave out |

## Rules for the agent

1. You may **add** checks and flows. You may **not** change or remove an approved expected value, check,
   flow or config entry, and you never run `stress approve` or edit `approved.lock.json`. If a rule looks
   wrong, say so and ask the user; they run `"$KIT/stress" approve --project <dir>` in a terminal.
2. Triage every failure before fixing anything: app fault, or a wrong rule. Say which and why. Fix the app,
   not the rule.
3. Say what the report may claim: "these rules held under these conditions". Not "bug free". Repeat the
   NOT TESTED list to the user.
4. Same seed, same app, same day: same walk. Dates shown by the app can differ on another day.
