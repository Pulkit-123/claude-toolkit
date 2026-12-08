> **Not covered by this repository's MIT licence.** This storyline skill was written by a friend of the toolkit's author and is included with the friend's permission. All rights stay with its author; do not republish it elsewhere without asking.
> One client name has been removed from this copy.

# seasonedslides — full skill bundle

A single-file copy of the `seasonedslides` skill: the main `SKILL.md` followed by all three reference files, reproduced verbatim.

**Original folder structure**

```
seasonedslides/
├── SKILL.md
└── references/
    ├── pyramid-principle.md
    ├── case-comp-patterns.md
    └── slide-design-system.md
```

**Contents**

1. [SKILL.md](#1-skillmd)
2. [references/pyramid-principle.md](#2-referencespyramid-principlemd)
3. [references/case-comp-patterns.md](#3-referencescase-comp-patternsmd)
4. [references/slide-design-system.md](#4-referencesslide-design-systemmd)


---


# 1. SKILL.md


**YAML frontmatter**


```yaml
name: seasonedslides
description: Use this skill whenever the user is building a case-competition presentation, a strategy/consulting deck, a business-case pitch, or any .pptx built around a recommendation, analysis, or argument — even if they just say "make a deck," "build slides for this case," "put this into a presentation," or paste a case prompt and ask for a solution. Also trigger for polishing an existing storyline into slides, restructuring a rough deck into MBB-style argument flow, or reviewing a draft deck's structure/design before a competition or client meeting. This skill turns raw case material into a competition-ready, consulting-quality storyline and slide-by-slide design — it is the storyline architect and design system that sits on top of the `pptx` skill (which handles the mechanical python-pptx build). Always consult this skill before building the deck, not just when the user explicitly mentions "Minto," "pyramid principle," or "case competition."
```


**Body**


# Seasoned Slides — Case-Competition & Consulting Deck Architect

Turn a case, business problem, or analysis into a persuasive, competition-ready deck. This skill governs the **thinking and design**; the `pptx` skill governs the **build mechanics** (python-pptx, layouts, chart embedding). Read both — this one first.

The standard, in one line:

> **Think like a strategist. Structure like Minto. Analyze like Bain. Design like a case-competition winner.**

This is a guiding light, not a rulebook to follow to the letter — use judgment on any given case, but never skip Step 1 (storyline before slides).

---

## The core discipline: story before slides

Never open PowerPoint (or python-pptx) first. Never turn the case prompt into a series of topic headings. Work through this sequence, in order, before designing a single slide:

1. **Central question** — the one strategic question the audience must have answered.
2. **Answer** — the recommendation, in one sentence.
3. **Arguments** — 3–5 MECE reasons the answer is right (see `references/pyramid-principle.md` for how to test this).
4. **Evidence** — the analysis, data, or case facts that prove each argument.
5. **Slides** — only now, convert the argument tree into a storyboard.
6. **Visuals** — only now, choose the chart/diagram type per slide.

If the user hands you a case prompt, do steps 1–4 explicitly and show your work (even briefly) before touching slide layout — this is the single biggest lever on deck quality and the thing most decks skip.

## Working process

**1. Understand the case.** Extract company, industry, geography, objective, problem, constraints, target customer, available data, deliverable format, time horizon, evaluation criteria. Flag what's missing rather than inventing case facts.

**2. Define the central question.** One precise sentence, e.g. "How should Company X enter India's premium wellness market while reaching ₹500 Cr revenue in 5 years?"

**3. Develop the answer and argument tree.** One-sentence recommendation, then 3–5 MECE arguments, then the evidence/analysis each needs. Check the logic (does the whole deck reduce to answer → arguments → evidence?) before moving on.

**4. Identify only the analyses actually needed.** Market sizing, segmentation, unit economics, competitive benchmarking, sensitivity analysis, etc. — pick what the argument tree requires, not every framework you know. Never force a case into SWOT/Porter's/2x2 out of habit; read `references/pyramid-principle.md` on choosing structure to fit the argument, and `references/case-comp-patterns.md` on customizing or coining frameworks that actually fit the case.

**5. Build the storyboard.** For every slide: headline (the takeaway, not a topic), purpose, evidence, recommended visual, source/assumption. Read the headlines alone, in sequence — they should tell the whole story without the bodies of the slides.

**6. Design each slide.** Apply `references/slide-design-system.md`. Choose visual type by argument (chart for a trend/comparison, waterfall for a bridge, 2x2 only for genuine positioning trade-offs, table only when precision beats visualization).

**7. Stress-test before delivery.** Run the checklist at the bottom of this file.

**8. Build the file.** Hand off to the `pptx` skill for the actual python-pptx construction, applying the layout/typography/color rules from `references/slide-design-system.md` as the concrete spec. If a chart is data-heavy, build it as a native chart (not a picture) per the `pptx` skill's guidance.

## Reference files — read before designing

- **`references/pyramid-principle.md`** — Minto's pyramid logic in practical form: SCQA openings, top-down governing thought, MECE grouping, how to test an argument tree, how title slides/headlines should read as an argument. Read this before finalizing the storyboard (Step 3–5).
- **`references/slide-design-system.md`** — the concrete visual spec (layout grid, typography scale, color system, chart rules, footer/source conventions, callout patterns) benchmarked against a real Bain & Company deliverable deck. Read this before Step 6 (slide design) and hand its specifics to the `pptx` skill during the build.
- **`references/case-comp-patterns.md`** — what separates a competition-winning deck from a merely professional one: opening hooks, customized frameworks, visual storytelling patterns, closing slides, and the density/rigor bar seen across winning decks. Read this alongside the design system when the deliverable is specifically a case-competition submission (as opposed to an internal client deck, where restraint matters more than flair).

## Language and content discipline

- Slide titles are the takeaway, never a category label. "India's EV market is approaching an inflection point" beats "Indian EV Market."
- One slide, one message. If a slide has three unrelated conclusions, split it — but don't manufacture slides just to reduce density.
- Concise business language: strong verbs, specific nouns, active voice, quantification. Cut "we believe that," "it is important to note," and similar filler — this pairs with the `clear-human-writing` skill if it's loaded.
- Make every assumption explicit and labeled as an assumption, never presented as fact. Distinguish case facts, external data, and estimates.
- Recommendations answer: what, for whom, how, why, when, at what investment, with what expected impact. Never leave a recommendation as vague as "invest in digital transformation."
- Never invent data or fabricate sources. If the case doesn't provide something needed, say so and either flag the gap or clearly label an estimate with its basis.

## Final stress-test (run before calling the deck done)

- **Pyramid test** — does the whole deck reduce to one answer → 3–5 arguments → evidence?
- **Headline test** — do the slide titles alone, read in sequence, tell the story?
- **So-what test** — does every analysis lead to a stated implication?
- **MECE test** — are the major arguments genuinely distinct, not restatements of each other?
- **Evidence test** — does every major claim have support on the slide or in an appendix?
- **Consistency test** — do numbers reconcile, do units and time periods match throughout, is terminology consistent?
- **Visual test** — can each slide be read in 5–10 seconds for its main point?
- **Design test** — does it match `references/slide-design-system.md` (margins, type scale, color restraint, footer)?
- **Competition test** (competition decks only) — would this stand out against ten other teams' decks, per `references/case-comp-patterns.md`?

If any test fails, fix the storyline before touching the aesthetics — a beautifully designed weak argument is still a weak argument.


---


# 2. references/pyramid-principle.md


# The Pyramid Principle, applied to slide decks

Distilled from Barbara Minto's *The Pyramid Principle* for the purpose of structuring a case-competition or consulting deck. This is a practical application, not a substitute for the book — it covers the ideas most relevant to turning an argument into slides.

## 1. Top-down, not bottom-up

Readers and judges absorb information top-down: they want the answer first, then the reasons, then the evidence. A deck built bottom-up — background, then analysis, then eventually a recommendation — forces the audience to hold everything in memory until the payoff. Reverse it. State the governing thought (the recommendation) as close to the front as the format allows, then let everything else support it.

This is why a weak executive summary opens with market context and a strong one opens with the recommendation itself, in one sentence, followed immediately by the 3–5 reasons it's right.

## 2. Every set of ideas is a pyramid

Any point at any level of a document is a summary of the points grouped below it. A slide title summarizes its body. A section summarizes its slides. The deck's governing thought summarizes the sections. If you can't state what a lower group of points adds up to, the grouping is wrong — you haven't found the actual insight, just collected facts.

Practical test for a slide: does the body actually prove the title, or does the title just describe the topic of the body? "Customer Segmentation" describes a topic. "Urban first-time buyers are the most attractive segment because of high willingness to pay and low switching costs" is a conclusion the body can be built to support.

## 3. Ideas relate vertically and horizontally

- **Vertical relationship**: a point at one level always answers a question raised by the point above it. State a recommendation, and the reader's next question is "why?" or "how?" — the argument beneath it must answer that specific question, not a different one.
- **Horizontal relationship**: the points grouped at any one level must be logically the same kind of thing, and must combine (by deduction or induction) to prove the point above them.

**Deductive grouping**: a chain of reasoning — situation, complication, therefore. Each point leads causally to the next.
**Inductive grouping**: several independent points of the same kind (three reasons, three risks, three market drivers) that jointly support the point above without depending on each other.

Most case-competition argument trees are inductive at the top level (3–5 parallel reasons the recommendation is right) and often deductive within a single argument (the evidence chain that proves that one reason).

## 4. MECE grouping

Mutually exclusive, collectively exhaustive — but treat this as a discipline for finding real structure, not a mechanical checklist. Two failure modes:

- **Overlap**: "the market is growing" and "demand is increasing" are the same underlying point restated. If two arguments would both be weakened by the same piece of counter-evidence, they're not actually distinct.
- **Gaps that matter**: if a judge's obvious objection isn't covered by any of the arguments, the set isn't exhaustive at the level that matters (it doesn't need to cover literally everything, just everything material to the decision).

Useful default groupings for a strategy recommendation: market attractiveness, right to win / competitive advantage, economics, execution feasibility, risk. Use only the ones the case actually needs — a 3-argument answer is often stronger than a 5-argument one padded to look thorough.

## 5. SCQA — how to open

Situation, Complication, Question, Answer. Use it to construct the opening (title slide framing or executive summary) so the audience arrives at the same question you're about to answer, before you answer it:

- **Situation**: an uncontroversial statement the audience already agrees with — grounds them.
- **Complication**: what changed, what's at risk, or what tension exists — this is what makes the situation into a problem.
- **Question**: the question the complication raises in the reader's mind (often left implicit once Situation/Complication are well written).
- **Answer**: the recommendation — the governing thought of the whole deck.

A weak SCQA spends three slides on situation and complication before reaching the question. A strong one compresses situation and complication into a few sentences or one slide, because the audience doesn't need convincing that a problem exists — they need the answer and the reasoning.

## 6. Summarizing points, not labeling them

When you group ideas together, the point that sits above them should be an actual summary of what they add up to — a real conclusion — not a category label like "Findings" or "Key Considerations." A category label tells the reader nothing they can act on; a summarized conclusion is falsifiable and specific.

Test: could two different people reasonably disagree with the point as written? "Financial Analysis" — nobody can disagree with that, it's not a claim. "The proposed model reaches ₹40 Cr revenue by Year 3 while maintaining 22%+ EBITDA" — someone could push back on this, which means it's a real point.

## 7. Choosing the pattern for problem-solving structure (Part Three)

Don't force every case into the same skeleton. Common patterns, chosen by what the case actually is:

- **Diagnostic framework**: when the task is to find the cause of a problem (e.g., declining margins) — structure around where in the system the problem could live (a value-chain or process breakdown), then narrow using data.
- **Choice framework**: when the task is to pick among alternatives — lay out the alternatives, the criteria, and why one wins, explicitly enough that a reader could reconstruct the decision.
- **Design/build framework**: when the task is to construct something new (a go-to-market plan, an operating model) — structure around the pieces of the thing being built and how they fit together.

Match the framework to the actual shape of the question before reaching for a name-brand consulting framework (Porter's Five Forces, SWOT, Ansoff, BCG matrix). Those are useful when they genuinely fit; used reflexively they read as filler to judges who have seen the same framework in eight other decks that day. See `case-comp-patterns.md` for how strong decks customize or coin frameworks instead.

## 8. Logic in presentation — carrying the pyramid onto slides

The pyramid structure needs to survive the translation from argument tree to visual slide, or the discipline above is wasted:

- The **slide title** is the point at that level of the pyramid — a conclusion, not a topic.
- The **slide body** contains only what's needed to prove that title — extra material that doesn't serve the title's claim belongs on another slide or in an appendix.
- The **sequence of slides** should read, title-only, as the argument tree in order — if you strip every slide down to just its title and read them in sequence, that sequence should be a coherent, persuasive argument on its own. This is the fastest real test of whether the storyline holds together.


---


# 3. references/case-comp-patterns.md


# What makes a deck competition-winning, not just professional

A client deliverable and a case-competition submission share the design system in `slide-design-system.md`, but competition decks are judged differently: judges see many decks on the same prompt in one sitting, often with a hard slide-count limit, and need a reason to remember yours. This file covers what to layer on top of consulting-quality design for that context.

## The judging reality

Judges are pattern-matching against every other team's deck on the same case. A deck that is merely clean and correct blends in. What separates winners across observed winning decks:

- A sharp, early point of view rather than a slow build-up through generic industry background.
- Original analytical framing — a named model, a coined framework, or a distinctive lens on the problem — used because it fits, not because it's decorative.
- Visual storytelling that does real work (mockups of the actual solution, a customer journey map, a named engine/model diagram) rather than only bar charts and bullet text.
- A closing slide that restates the recommendation and the reason to believe it, rather than a plain "Thank You."
- Numbers that are actually used to make a decision (a break-even point, an IRR, a KPI target) rather than decorative statistics.

## Opening

Skip several slides of company history or generic market sizing. Open with whichever of these fits the case: a sharp statistic, a pointed problem statement, a market inflection point, a customer insight, or the central strategic tension. The audience should know the direction of the recommendation early — competition decks that hold the answer until the end read as suspenseful in a way judges don't reward; they reward clarity.

## Customizing or coining a framework

Two legitimate paths, both requiring the framework to demonstrably fit the case rather than being bolted on:

**Extend an existing framework.** Take a well-known model that covers at least half the problem, then extend or relabel the parts that don't fit (e.g., extending the 4Ps of marketing to 8Ps by adding People, Process, Physical Evidence, Performance when the case is services-heavy). This signals fluency with the canon while showing the team adapted rather than force-fit it.

**Coin a new framework, named for the case.** Build a small model from the actual solution elements (e.g., naming a client-specific engine "Paddy Optima," or building an acronym from the specific levers identified — sector-based when it's tied to the industry, solution-based when it's tied to the specific levers proposed). This is the highest-differentiation move but only works when the underlying analysis is genuinely there — a coined acronym over thin analysis reads worse than an honest, standard framework.

Either way, the framework needs an explicit "why this, why now" — a sentence connecting the model to the specific case facts, not just a label.

## Visual storytelling techniques worth using where they fit

- **Mockups**: a rough visual of the actual proposed product, app screen, or interface, when the recommendation includes building something. Even a simple wireframe beats describing it in prose.
- **Journey maps**: for anything customer- or user-facing, mapping the current-state journey with pain points, then the intervention points, communicates more than a bulleted list of problems.
- **Financial visuals**: waterfalls for value bridges, break-even charts, and simple sensitivity tables — used to prove the business case is real, not just asserted.
- **Icons and infographics over prose blocks**: replace a paragraph explaining three enablers with three icon-labeled callouts if the content is genuinely parallel and short.
- **A runner/footer indicating current section**: helps judges tracking a slide-count-limited deck know where they are in the argument, especially useful in longer decks (10+ slides).

## Structure options for the deck as a whole

Pick the one that fits the case; don't force every case into the same nine-part shape:

- **Recommendation-first**: recommendation → why it works → evidence → economics → execution → risks. Best when the case is decision-oriented and the audience wants the answer immediately.
- **Situation–Complication–Question–Answer**, expanded across the deck rather than just the opening slide — best for diagnostic or turnaround cases where the "why now" matters.
- **Context → Problem → Insight → Strategic choice → Solution → Business case → Execution → Risks → Closing** — a fuller narrative arc, useful for longer-format competitions (10+ slides) where there's room to build the story rather than lead with the punchline.

## Executive summary as compressed deck

If the format includes (or allows) an executive summary slide, it should function as the entire deck compressed: recommendation, 3–5 reasons, quantified impact, and the critical next steps. A judge who reads only that slide should walk away understanding the full recommendation — this is the single highest-leverage slide in a competition deck and is worth disproportionate design effort.

## Closing

End on a slide that reinforces recommendation + impact + why this team's answer should win — not a bare "Thank You" or "Questions?" slide. If the format allows, a strong closer briefly names the 2–3 things that make this solution specifically defensible (not generic "feasible and impactful" language, but the actual differentiators established earlier in the deck).

## Density calibration

Competition decks tend to run denser per slide than internal client decks, because slide-count limits are common and the audience has time to read closely (unlike a live client walkthrough). This is fine as long as the hierarchy stays clear: a dense slide with a clear headline, grouped sections, and visuals carrying the analytical weight reads as rigorous; a dense slide that's just small text in paragraphs reads as a report pasted into a slide. When in doubt, ask whether removing any one element would lose information the argument needs — if not, cut it.

## Sourcing and rigor, even under time pressure

Winning decks still cite sources (company filings, government data, industry associations, reputable research) and clearly separate case-provided facts from external research from team assumptions. Under competition time pressure this discipline is often the first thing cut — it shouldn't be; judges notice unlabeled assumptions presented as facts, and it undermines an otherwise strong argument.


---


# 4. references/slide-design-system.md


# Slide design system

Benchmarked against a real Bain & Company client deliverable deck and cross-checked against patterns seen across winning case-competition decks. This is the concrete spec to hand to the `pptx` skill during the build — use it as defaults, adapt the accent color and logo area to whatever brand/case the deck is for.

## Layout grid

- **Background**: white (or off-white). Never a busy template background — it competes with the data.
- **Title zone**: top ~12–15% of the slide. Title text sits flush-left, starting at the same x-position on every slide.
- **Divider rule**: a single thin horizontal rule directly under the title block, full content width, in the accent color. This is the single most identity-defining element of the MBB look — it visually separates "the takeaway" from "the proof."
- **Body zone**: the remaining ~75–80% of the slide, divided into a grid (commonly 2–3 columns, or a left analysis / right "so what" split) depending on the slide's argument.
- **Footer zone**: bottom ~5–8%. Left-aligned source note in small gray text; far-left or bottom a one-line confidentiality/attribution note if relevant; bottom-right the logo and page number.
- **Margins**: consistent left/right margin across every slide (don't let some slides run edge-to-edge and others inset) — this is what makes a deck feel like one product instead of stitched-together slides.

## Typography

- **One sans-serif family throughout** (Arial, Calibri, or the house font if the user has one) — never mix fonts across slides.
- **Title**: 24–28pt, bold, near-black or dark navy (not pure black — a very dark gray/navy like `#1A1A1A`–`#1F2937` reads as more premium than `#000000`). Titles wrap to a maximum of two lines; if it needs a third, the title is trying to say two things — split the point or tighten the language.
- **Body text floor**: 12pt minimum for anything the audience is meant to actually read (a hard floor — smaller reads as filler text the presenter doesn't expect anyone to look at). Footnotes/sources can go smaller (8–9pt) since they're reference-only.
- **Body text color**: near-black or dark navy, not pure black, not mid-gray (mid-gray body text is a common template mistake — it looks unfinished, not sophisticated).
- **Numbers**: when a number is the point of the slide, set it larger and bolder than surrounding text (often 32–40pt) so the eye lands on it first — see "Key Insights" pattern below.
- **Bold used for emphasis only**: bold the 2–4 words in a sentence that are the actual takeaway (a number, a driver, a verb), not whole sentences. Overusing bold defeats its purpose.

## Color system

- **One primary text color** (near-black/navy), **one accent color** (used for the divider rule, key numbers, highlighted data series, and callout borders — sparingly), **one or two neutral grays** for secondary text and inactive chart series, **white** background.
- Do not introduce a new color for every category — a chart with six differently colored bars competing for attention is a common failure mode. Use the accent color to highlight the *one* data point or series that matters; render everything else in neutral gray. This single move ("highlight one thing, gray out the rest") does more for visual polish than almost anything else in this document.
- Red-on-white (Bain-style) or navy-on-white (McKinsey/BCG-style) both read as premium; pick one accent and hold it constant across the whole deck, including in charts, callout boxes, and numbered markers.

## Recurring slide patterns worth reusing

**Governing-thought / executive summary slide**: left-hand label column (e.g. "Case Context," "Key Questions," "Approach," "Key Insights," "Next Steps") with a thin vertical gray bar separating label from content; the "Key Insights" row gets a heavier accent-colored vertical bar to visually promote it above the other rows. Numbered circles for sequential questions/options, with the active/relevant one filled in the accent color and the others left as gray outlines.

**Evidence slide with side commentary**: chart or visual occupies the left ~65–70% of the body; a vertical accent-colored line runs down the right ~30%, with numbered accent-colored circles marking 2–3 "so what" callouts, each written as a short paragraph with the key figure bolded in the accent color. This is how a chart earns its "so what" — the reader never has to infer the implication themselves.

**Black/dark mini-headline bars**: a short insight sentence in white text on a dark (near-black or accent) filled bar, sitting directly above a sub-chart within a slide that has multiple sub-visuals. Functions as a title for that one chart within a multi-chart slide, keeping the "headline, not label" rule even at the sub-slide level.

**Highlight-one-series charts**: in a Pareto/bar chart, render the segment or bars that matter in the accent color and everything else in neutral gray — e.g., "top 40 [category]" in red, "next 100" in gray. Add a cumulative-percentage line overlay when the point is concentration/80-20, not just raw comparison.

**Numbered circular badges**: small filled circles containing a number (1, 2, 3...), in the accent color, used to sequence either process steps, ranked options, or callouts tied to a chart via a thin connecting line. Keep the numbering scheme consistent across the whole deck (don't restart at different visual styles slide to slide).

## Chart rules

- Label the key number directly on the chart rather than relying on a legend the reader has to cross-reference.
- Remove gridlines unless precise reading of intermediate values matters.
- No 3D charts, no decorative charts, no chart used where a single highlighted number would make the point faster.
- Clearly distinguish actuals vs. estimates vs. forecasts (dashed lines, lighter shading, or an explicit "(E)"/"(F)" label) — never let a projection look identical to a historical actual.
- Keep decimal precision consistent and no higher than the underlying data justifies (₹4,150 Cr, not ₹4,150.37 Cr, unless that precision is meaningful).
- State units once, prominently, rather than repeating them on every axis label if space is tight.

## Footer and sourcing conventions

- Every slide with data gets a source line: `Source: [specific source], [analysis type if applicable]` in small gray text, bottom-left.
- If the deck references confidential or client-specific material, a one-line disclaimer sits below the source line — keep this convention even for case-competition decks referencing a real company, adapted to something like "Analysis based on publicly available data and case-provided material."
- Page numbers bottom-right, consistent position every slide.
- Logo (competition/team/company) bottom-right or top-right, small, same position every slide — never resized slide to slide.

## What breaks the look (avoid)

- Mixing more than one font family.
- Body text below the 12pt floor, or title text over two lines.
- More than one accent color competing for attention on a single slide.
- Charts with a legend when direct labeling would work.
- Inconsistent margins, footer position, or logo placement across slides.
- Decorative clip-art style icons that don't carry information (a small monochrome icon reinforcing a label is fine; a stock-photo-style illustration usually isn't, unless the deck is deliberately going for the more illustrative case-competition style — see `case-comp-patterns.md`).
