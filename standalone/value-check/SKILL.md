---
name: value-check
description: Auto-trigger devil's-advocate value check in ONLY two situations: (1) planning any new app, tool, project, or new feature (to prevent bloat and building without demand), and (2) critical analysis or fault-finding of a plan, idea, strategy, or feature. Never invoke explicitly outside these two triggers; skip for routine coding, bug fixes, or already-approved implementation.
---

# value-check

A blunt, 4-question reality check run once before committing effort to a new build, feature, or plan — or when asked to find faults in one. Keep the output short (a tight 4-line pass or a brief verdict + sharpest flaws). Never turn it into an interrogation or a blocker once the user says "build it anyway."

## The 4 checks

1. **Real pain or shiny object?** Do *we* (or a named user) hit this problem weekly right now, or is it just fun/easy to build with AI? For a new feature: what breaks or stays painful *without* it?
2. **Why wouldn't they one-shot or skip it?** What beats an existing tool or a single prompt — workflow fit, curation, trust, distribution, or taste?
3. **First user & 1-week test:** Name the first real person or workflow that will use it, and the concrete signal that proves it worked (or kills/archives it).
4. **Focus cost:** What active project gets slower if we build this today? Is there a smaller version (a habit, 10-line script, or manual test) that captures 80% of the value first?

## Mode adjustment

- **New app / tool / project:** Run all 4 checks sharply before drafting architecture or writing code. Recommend **build**, **shrink to first slice**, **test manually first**, or **skip/archive**.
- **New feature on an existing project:** Emphasize checks #1, #2, and #4 (anti-bloat). Default to **defer/cut** unless the feature fixes a real observed friction point.
- **Critical analysis / fault-finding:** Skip politeness. Name the single biggest risk first (hidden assumption, commoditization, zero-distribution, or wrong user problem), separate *real flaws* from *minor polish*, and state what evidence would change the verdict.

## Output rules

- Maximum ~6–10 lines unless the user asks to go deeper.
- Give a direct verdict, not a neutral pros/cons list.
- If the user confirms "do it anyway," stop pushing back and execute cleanly.
