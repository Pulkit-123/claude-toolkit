# Handoff to doccraft — when the destination is a rendered .docx

Read this file, in addition to the normal constitution/modes/register/profile set, only
when the deliverable is going to be rendered as a Word document via `doccraft`
(a separate skill; skip this file if it is not installed) — not for a plain-text or
in-chat answer, and not for the generic `anthropic-skills:docx` skill's ad hoc builds.
This is a **Layer 4 hard constraint** per `constitution.md` §10 (format hard constraints
beat the Constitution's general style preferences when they collide) — it changes the
*shape* of the output, never the voice/register/content rules themselves, which still
apply in full.

## What changes

Instead of writing the deliverable as plain prose in the chat, write it as
**doccraft's content IR**: YAML frontmatter (document/archetype metadata) followed by a
body that's still ordinary Markdown — headings, paragraphs, GFM tables, bold/italic —
plus a small set of explicit HTML-comment directives for what plain Markdown can't
express. Full format spec, with the reasoning behind every choice, lives at
`references/content-ir.md` inside the installed doccraft skill or plugin — read it
before producing IR-shaped output for the first time in a session; it is short and the
authoritative source, not duplicated here.

**This does not change what you decide, only how you write it down.** Section ordering,
table-vs-prose judgment (constitution §7), the exec-summary-first structure — all of
that is still writecraft's call, made exactly the way the relevant profile already
says. The IR is just the notation for a decision already made; it is not a second set
of structural rules to reconcile against the profile.

## Practical mapping from profile guidance to IR shape

- **`consulting-report.md`'s SCQA/exec-summary-first structure** → frontmatter
  `archetype: consulting_report`, `summary_mode: executive_summary`; the exec summary's
  own prose goes BEFORE the `<!-- body -->` marker (no heading — the IR generates one).
- **`decision-memo.md`'s Context→Problem→Options→Recommendation→Trade-offs→Ask** → plain
  `##` headings in that order inside the body; `archetype: decision_memo`; if there's a
  named decision owner/deadline, that's still prose in the Ask section, not a frontmatter
  field (frontmatter's `memo_*` fields are for the classic To/From/Date/Subject header
  block a plain business memo uses, which a decision memo often deliberately omits — see
  `decision-memo.md`'s own note that the Harvard Kennedy School model has no such header).
- **Constitution §7's table-vs-prose test** — when a table earns its place, it needs a
  caption directive right after it (`<!-- caption: table id=... track=Table -->`) so it
  becomes a real, auto-numbered `Table N` in the rendered document, not a static
  uncaptioned grid. An uncaptioned table is valid IR (it just renders without a caption),
  but a table anyone might later refer back to should get an id and a caption so a
  cross-reference (`<!-- ref: id -->`) can point at it live.
- **A number or table you refer back to later in the same piece** — use
  `<!-- ref: id -->` inline, never write out "as shown in Table 1" as literal text. The
  whole point of doccraft's field construction is that the number updates itself if
  content is reordered; typing the number defeats it silently.

## What stays exactly the same

Every voice rule — banned words, em-dash ban, burstiness, precision-over-polish, the
fidelity and conviction dials — applies identically inside IR-shaped prose. Writing for
doccraft is a packaging decision, not a register change. If a task's stakes or ambiguity
would normally trigger a disambiguation question per `modes.md`, that still applies
before any IR gets written.

## What this file does not cover

Panels/callout boxes, landscape tables, figures, appendices, and memo headers are real
IR features but have no established writecraft convention yet — no profile currently
calls for them. Use them when the content genuinely needs one (a caveat that deserves a
bordered callout, a wide comparison table), guided by the same judgment `constitution.md`
already applies to any structural choice, not by a rule this file states — there isn't
one yet. If a real pattern emerges, it belongs in the relevant profile file, not here.
