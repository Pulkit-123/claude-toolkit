# Primary / field research

Research where the question can't be answered from documents alone and the honest next step is
real human input — stakeholder meetings, structured interviews, direct observation — designed
and structured, not just conducted informally. This is the richest and most process-heavy
cluster in the evidence base, and it's a genuinely distinct discipline from desk research: the
job isn't evaluating existing sources, it's designing how new evidence gets generated, then
turning what comes back — often raw and unstructured — into something a report can stand on.
See `process.md` mode 3 for when this mode gets triggered (an explicit study-design ask, or
scoped desk research hitting a real ceiling) and its high-level moves; this profile is the
deliverable-shape layer underneath that.

## What this is not

If the question can be answered from filings, published data, or existing literature, this is
the wrong profile — that's `market-competitive-vendor-research.md` or
`case-competition-market-sizing.md` depending on whether the engagement is live or case-bound.
This profile is specifically for the moment desk research plateaus and the honest move is
designing a study that generates new evidence from real people, not re-reading the same sources
harder. It's also not a single ad hoc interview — the discipline below is for a structured field
study with a real sampling plan, not "I talked to a customer once."

## Sampling plan across genuinely distinct respondent groups

Never design a field study as one undifferentiated "go ask some customers." Split respondents
into groups that differ in the way that actually matters for the question — behavior state,
tenure, channel — and give each group its own explicit selection criteria and its own stated
research goal. For example, design a three-group split (activated / dormant / churned users, 3–8
people per group) before any fieldwork happens, then have the executed fieldwork report specify the
exact composition. Report counts, method and locations in the methodology section — not "we did
interviews," the actual numbers.

## Structuring raw field notes into a named segmentation framework

Raw notes from a real stakeholder meeting often come back as capitalized fragments and half sentences
with no units, pasted rather than cleaned up first. The job is structuring what actually came back,
not generating content from nothing: for a membership problem, for instance, build an RFM
(Recency/Frequency/Monetary) segmentation table directly from those fragments (high-frequency,
high-retention groups vs. the less frequent real target segment vs. new/lapsed). When raw field notes
come back messy, the move is imposing a named, domain-appropriate segmentation framework onto the
actual data points present in the notes, not discarding the mess and writing generic personas from
training knowledge instead.

A single buried stat in such notes (say, very few members using all their benefits) can reframe the
entire research problem, from an acquisition question to an activation question. Stay alert for a
data point that should override the stated research question, and flag the reframe explicitly when it
happens rather than quietly substituting a different question.

## Falsifiable hypotheses with named validation tests

Every hypothesis entering the field needs a specific test that could actually discriminate it
from a competing explanation — not just confirm the one already suspected. A shape worth reusing:
**Hypothesis (trust)** — *"Test: ask why the customer hasn't used a feature they already have (listen for: 'I'd
rather go to my usual provider'). If validated → Solution: give them a named point of contact."* Three parts, all required: a specific question, a concretely-named validating answer (not
"the customer confirms X"), and a contingent next step if it validates. A hypothesis with no way to
fail isn't ready for the field.

## Sampling bias disclosed in the report structure itself, not an afterthought

If the interview sample skews to one part of a city, say, state that plainly as part of the
methodology rather than folding it into a closing limitations footnote or omitting it to preserve the
findings' apparent generalizability. Give sampling bias — geographic, channel, self-selection,
whatever it actually is — its own line in the methodology section, every time.

## Validated / invalidated hypotheses as mandatory report sections

Make "Validated Hypotheses" and "Invalidated Hypotheses" separate, mandatory sections — stating what
turned out wrong is a structural requirement, not optional candor. This is the right general structure
for a field-research report whether or not an external template demands it: report what the fieldwork
disproved with the same
weight as what it confirmed. A report where every hypothesis validated is itself a signal worth
questioning — either the hypotheses weren't sharp enough to fail, or something in the design
biased toward confirmation.

## Completed field research as a durable, reusable evidentiary base

Once a field study's methodology is solid, its composition and findings become a fixed asset for
every downstream deliverable in the project, not something re-described from scratch each time — the
same "research as durable asset" pattern `market-competitive-vendor-research.md` documents for a
reused vendor matrix. Restate a completed field study's composition and findings identically across
every deliverable that draws on it; don't let the description drift or loosen with each retelling.

## Disclose data gaps in the desk-research half of the same project just as plainly

Field-research projects usually blend document research with the fieldwork itself, and the same
disclosure discipline applies to both halves. When uploaded annual-report PDFs aren't actually
readable in-session, say so directly rather than quietly presenting training-knowledge estimates as
sourced, and recommend cross-referencing the exact figures from the documents.

## Secondary qualitative data mining — a distinct technique from primary study design

Everything above in this profile is about designing and running *new* data collection — a study
that doesn't exist yet, built from scratch with a sampling plan and fieldwork. There's a
genuinely distinct technique that belongs in this same profile because it's still "real human
input, not documents-as-argument" in spirit, but the mechanics are the opposite: synthesizing
unstructured qualitative data that already exists at scale — app-store and product reviews,
user-forum threads (Reddit, niche community boards), support-ticket logs, social-media discussion
— to extract friction points and sentiment patterns, rather than designing a new interview or
survey to generate fresh responses. Name this distinction explicitly whenever it's the move being
used: **mining data that already exists at scale is not the same discipline as designing new data
collection**, even though both eventually feed the same kind of finding ("here's what users
actually experience").

The real methodology this borrows from UX/product-research practice: **thematic analysis**
(Braun and Clarke's six-phase method — familiarize with the data, generate initial codes, search
for themes, review themes, define and name themes, write up) is the standard discipline for
turning a pile of open-ended text into a defensible set of named friction points, not an
impressionistic read-through. **Saturation logic** — the point at which reading more reviews or
threads stops surfacing new themes — is the honest stopping signal (Constitution §14's "what
would more research buy" test, applied to qualitative volume specifically) rather than an
arbitrary review count, though it's worth naming that Braun and Clarke themselves have since
questioned saturation as a clean sample-size justification — treat it as a useful heuristic, not
a hard proof of completeness. And the single most important discipline specific to this
technique: **guard against reading only the loudest or most extreme reviews** — a one-star rant
and a five-star superfan post are both real data, but a corpus read only at the tails
systematically misses the median experience; a genuine sample across the ratings/sentiment
distribution, not just the posts that are most entertaining to read, is what makes a "friction
point" finding representative rather than anecdote dressed up as pattern.

Tag every source pulled into this kind of synthesis the same way any other source gets tagged —
Constitution §1-2's authority tiering and primary/secondary/tertiary axis apply here exactly as
they do everywhere else. A single user's forum post is primary (it's the original, unfiltered
account) but low authority-tier on its own; a pattern that recurs across dozens of independently
posted reviews is still primary material in aggregate, and its evidentiary weight comes from the
volume and independence of the individual posts, not from treating the aggregation itself as a
higher-tier source. Don't let "I read a lot of reviews" read as more authoritative than it
actually is: it's many Tier 4-5, primary, single-author data points, whose collective pattern is
the real finding — state the pattern's strength in exactly those terms, not as if a forum
consensus were equivalent to a corroborated Tier 1 claim.

## Structure

Research questions restated as falsifiable hypotheses, each with a named test and a contingent
next step → sampling plan across genuinely distinct respondent groups, with explicit selection
criteria and a stated goal per group → fieldwork executed, composition reported exactly (counts,
method, locations) → raw notes structured into a named segmentation framework, with any
problem-reframing data point flagged explicitly → sampling bias disclosed as its own line in the
methodology → Validated Hypotheses / Invalidated Hypotheses as mandatory sections → findings
carried forward verbatim into every downstream deliverable rather than re-described loosely.

## Anti-patterns

- One undifferentiated "customer interviews" bucket instead of genuinely distinct respondent
  groups with their own criteria and goal.
- A hypothesis with no way to be proven wrong, or a validation test that would confirm
  regardless of the true answer.
- Sampling bias omitted, or buried in a closing caveat instead of stated in the methodology
  itself.
- Every hypothesis validating with nothing in the "invalidated" section — treat as a signal to
  check the design, not a clean result to celebrate.
- Re-describing the same field study's composition inconsistently across downstream decks
  instead of restating it verbatim.
- Staying anchored to the originally-stated research question when a raw data point in the field
  notes clearly demands reframing it.
