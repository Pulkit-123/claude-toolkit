# Which model gets which job

Use the cheapest model that can do the job, and move up one step when it visibly fails.

## Routing table

| Kind of job | First try | If it fails | Then |
|---|---|---|---|
| Find files, read logs or documents, pull facts, label items, run a test and report | Haiku, low (`quick-worker`) | Haiku, medium | Sonnet |
| Small, clearly specified code change with a test | Haiku, low (`quick-worker`) | Sonnet | Main chat |
| Normal building, multi-file work, research | `lean-worker` | Main chat | |
| Decisions, and anything that sends, posts, deletes or changes settings | Main chat | | |

"Fails" means something you can see: a test fails, the helper says it could not do it, it times out, a file or number does not check out, or the answer is incomplete.

## What a small trial showed (December 2026)

Nine tasks with known answers on made-up data: find a file, count errors in a log, read an amended policy, label messages, fix a function, write a function, track action items, write a calculator, repair a cache.

| Model, effort | Runs passed | Cost at API prices |
|---|---|---|
| Haiku low | 11 of 12 | $0.04 |
| Haiku medium | 12 of 12 | $0.04 |
| Sonnet low | 12 of 12 | $0.44 |
| Sonnet medium | 11 of 12 (one timed out) | $0.40 |

Higher effort added tokens without better results on these tasks.

**Limits:** the tasks were small and ran once or twice each. Large codebases, research and writing were not tested. Costs are API list prices, which may not match how a subscription limit counts them. Run the usage report first: if helpers are a small share of your use, the saving will be small too.

## Set up

Copy `agents/quick-worker.md` to `~/.claude/agents/`, then add to `~/.claude/CLAUDE.md`:

> Use helpers readily. Give `quick-worker` any reading or mechanical job with a checkable answer, or a small code change with a test, that would take about 5 or more tool calls or pull more than about 20,000 tokens into the chat. If it fails a visible check, retry once with a stronger model and say so.
