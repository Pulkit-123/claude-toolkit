# System prompts / tool specs / project docs

Functional-technical register. This profile mostly bypasses the voice constitution and runs on its own rigor instead: precision, structure, and a different reader entirely — an LLM or a future engineer consulting the doc, not a human reading it start to finish for pleasure or persuasion.

## Which constitution rules apply here, and which don't

Stated explicitly, rule by rule, rather than as one blanket exemption.

**Do NOT apply:**
- *Vary sentence length hard, no three consecutive sentences of matching length.* Meaningless for a numbered constraint list or a parameter table. These are structurally repetitive by design — parallel items should read as parallel. Applying prose-rhythm rules here fights the genre.
- *Banned words/phrases and anti-AI-scaffolding bans.* These exist to defeat a reader's pattern-recognition for "an AI wrote this to sound impressive." A system prompt or SPEC.md has no such performance to defeat — its reader is a model or an engineer, and precision beats novelty. The underlying instinct (cut filler) still transfers; the specific banned-word mechanism does not.
- *No bold-lead bullets, no listicle phrasing unless explicitly asked for a list.* Inverted here: numbered and bulleted structure is the default correct choice for this genre, not an exception to earn.
- *Flowing prose for chains of reasoning.* Mostly doesn't apply — reference-mode docs stay structured even when explaining causality. An ADR's Context section is still short paragraphs or bullets, not a discursive essay.

**DO apply, and matter more here than almost anywhere else in the taxonomy:**
- *Precision over polish: never invent or smooth over a fact.* The single load-bearing rule for this whole profile. A vague placeholder in a spec isn't a style flaw, it's a functional bug — it's exactly the failure mode Anthropic's own guidance describes for bloated CLAUDE.md files, where ambiguity gets silently resolved by guesswork instead of being asked about.
- *No AI-scaffolding phrases*, reframed: not "don't sound like an AI" but "don't include content that isn't doing structural work." A spec preamble like "I hope this helps clarify the requirements" is dead weight by the same removal test below, not because it's a banned phrase.
- *Commit to a position instead of auto-balancing every claim.* Maps directly onto writing an ADR's Decision section as an active, committed statement ("We will X") rather than a hedge — with the actual trade-off discussion confined to its own section (Alternatives Considered, Consequences), not diluting the decision itself.
- *Direct, concrete, Anglo-Saxon verbs; name real things.* Independently reinforced by Google's own technical-writing guidance: "the verb is the most crucial part of a technical sentence."
- *Tables for genuinely parallel items* — the half of this rule that survives, and generalizes further here. Parameter lists, model comparisons, before/after examples are exactly what this profile is full of.

## Anthropic's own guidance (highest-weight source — this tool runs on Claude)

From Anthropic's published prompting best-practices and Claude Code documentation:

- **Be clear and direct.** Their own test: show the prompt to a colleague with minimal context and ask them to follow it. If they'd be confused, Claude will be too.
- **Pair every non-obvious rule with its reason.** Their before/after: "NEVER use ellipses" (bare rule) versus "your response will be read aloud by a text-to-speech engine, so never use ellipses, since it won't know how to pronounce them" (rule plus reason). Their own line: "Claude is smart enough to generalize from the explanation." A rule with a stated *why* survives edge cases a bare prohibition doesn't — this is the single highest-leverage addition to make to any existing Rules section.
- **XML tags to structure prompts**, used consistently — the same tag name reused for the same kind of content throughout, nested when the content has a natural hierarchy. Claude was trained to recognize this structure specifically, so it isn't a generic markup preference for this model family.
- **Frame format instructions as what TO do, not what NOT to do.** "Your response should be composed of smoothly flowing prose paragraphs" outperforms "Do not use markdown," per Anthropic's own testing. Rewrite negative constraints as positive instructions wherever a positive framing is expressible. Negative framing still earns its place for hard bans with no positive equivalent (a security constraint, a genuine prohibition) — this is a preference for the expressible cases, not an absolute.
- **Emphasis is scarce.** "If Claude keeps skipping one instruction, add emphasis such as IMPORTANT to that line alone. If you emphasize many lines, none of them stands out." Overly aggressive language ("CRITICAL: you MUST...") measurably overtriggers on current models — this was calibrated for older, weaker models and now works against itself. Reserve CRITICAL/MUST/ALWAYS for a genuine minority of lines, not a default register for anything that matters.
- **The per-line removal test.** For any CLAUDE.md-style file: "would removing this line cause Claude to make a mistake? If not, cut it." Length matters causally here, not just stylistically — a bloated file causes the important rules to get lost in the noise, and files over roughly 300 lines measurably degrade adherence (under 200 is better). Run this test on every line of a system prompt or project doc before calling it done, not just on the file as a whole.
- **Include/exclude for a project doc**: include bash commands Claude can't guess, code-style rules that differ from language defaults, testing instructions, repo etiquette, project-specific architectural decisions, environment quirks, non-obvious gotchas. Exclude anything derivable by reading the code, standard language conventions, detailed API docs (link instead), fast-changing information, long tutorials, self-evident practices ("write clean code").
- **Newer models need less scaffolding, not more.** Anthropic's own 2026 guidance walks back some earlier-era advice: heavy XML tagging and rigid role-playing are named as outdated defaults on frontier models. "The best prompt isn't the longest or most complex — it's the one that achieves the goal reliably with the minimum necessary structure." Over-specification is now a documented anti-pattern, not just a hunch; a detailed Role/Task/Rules/Protocol prompt is the right shape, but more structure past a certain point has negative, not just diminishing, returns.

## SPEC.md — the three-part structure

Anthropic's own Claude Code guidance gives a concrete shape for a good spec: **name the concrete files and interfaces involved, state explicitly what is out of scope, and end with an end-to-end verification step that proves the feature works.** "Time spent making the spec precise pays off more than time spent watching the implementation."

This isn't an Anthropic-only convention. Google's internal "Design Docs at Google" practice converges on the same shape independently: Context and Scope, then **Goals and Non-Goals** — where a non-goal is a deliberate scope decision ("something that could reasonably be a goal, but isn't"), not a safety disclaimer — then the actual design with trade-offs made explicit, then Alternatives Considered. Two separate engineering lineages landing on the same structural element (an explicit non-goals statement, treated as load-bearing, not optional) is a strong signal to adopt it near-verbatim rather than inventing a looser version.

## ADR conventions, mapped onto CONTEXT.md / JOURNAL.md

Michael Nygard's original Architecture Decision Record format (2011) still holds essentially unchanged after 15 years of adoption: **Title** (present-tense imperative — "Choose database," not "Database chosen"), **Status** (proposed / accepted / deprecated / superseded), **Context** (the situation, stated as neutral fact, not argued), **Decision** (what was decided and why, stated actively — "We will..."), **Consequences** (what gets easier or harder, including the uncomfortable ones, not just the upside).

This is structurally what a CONTEXT.md/JOURNAL.md decision log already is — a dated "why did we do X and not Y" record. Two concrete practices worth importing directly:

1. **Immutability.** A changed decision gets a *new*, dated entry that references and supersedes the old one — it isn't edited in place. The supersession chain is the project's actual history; editing past entries erases the record of what was believed at the time and why it changed.
2. **One decision per entry.** If an entry is documenting two unrelated decisions, split it — the same "fits on one page" discipline an ADR follows, for the same reason: a doc covering more than one decision stops being consultable as a single unit.

## README vs. spec — different genres, don't conflate them

The Diátaxis framework (docs.divio.com) distinguishes four documentation modes on two axes: learning vs. doing, practical vs. theoretical — tutorial, how-to, reference, explanation. A README is usually trying to be a tutorial (getting started), a reference (what exists), and an explanation (why it exists) all at once, and the friction in an unfocused README often traces back to that unmarked genre-mixing. A SPEC.md or CONTEXT.md is much closer to pure reference territory — consulted, not read start to finish — and should be written in that mode: uniform, scannable structure, not narrative build-up.

One practical fork this creates: a human skimming a README tolerates length that an LLM consuming a CLAUDE.md does not. "Audience is a human skimmer" and "audience is a model's context window" want different length disciplines — a README can lean toward "too long is better than too short" (screenshots, copy-pasteable examples, generous explanation), while a CLAUDE.md-style file should stay ruthlessly pruned by the removal test above. Route these two artifact types differently rather than applying one length instinct to both.
