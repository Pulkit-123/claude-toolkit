# Consulting reports / business analysis

Dense-consulting register, draft-then-discuss mode. Opinionated, no fluff, information-dense, self-explanatory. Inherits the constitution's full voice rules — this is prose meant to be read, not scanned like a spec.

## The governing structure: Minto's Pyramid Principle

Barbara Minto developed this at McKinsey in the 1970s; it's still the firm's own internal training material and has been adopted in some form by nearly every major consulting firm since ([barbaraminto.com](https://www.barbaraminto.com/); [McKinsey alumni site](https://www.mckinsey.com/alumni/news-and-events/global-news/alumni-news/barbara-minto-mece-i-invented-it-so-i-get-to-say-how-to-pronounce-it)).

**Structure top-down, not chronologically.** Lead with the governing thought — the single answer or recommendation — then group supporting arguments underneath it, each backed by evidence. Minto explicitly argued against the "detective novel" structure: building up to a conclusion in the order you discovered it. A reader with real stakes doesn't want to be walked through the investigation; they want the answer, then the case for it.

**SCQA** is the standard device for arriving at the governing thought before you write it down:
- **Situation** — context the reader already agrees with, stated briefly.
- **Complication** — what changed, or why the status quo doesn't hold.
- **Question** — the question the complication raises.
- **Answer** — the governing thought, stated immediately. Everything after this point supports it.

**MECE (Mutually Exclusive, Collectively Exhaustive)** is the companion discipline: the arguments grouped under the governing idea must not overlap and must not leave gaps. One clean distinction from Animalz's explainer: MECE governs *what* to cover; the Pyramid Principle governs the *order* to present it in.

## BLUF — the same instinct, arrived at independently

The U.S. military's Bottom Line Up Front standard puts the conclusion first, then supporting detail — built for readers under time pressure. That it converges with Minto's structure, arrived at in a completely different institutional context, is useful corroboration: answer-first isn't a McKinsey affectation, it's the convergent solution wherever a reader's attention is scarce and the stakes are real. Journalism's inverted pyramid (most important fact first) is the same idea in a third domain.

## Executive-summary craft

- **Write it last.** Draft the exec summary only after the full report is done, so it genuinely summarizes the argument instead of pre-guessing it.
- **Lead with the recommendation, not the background.** The instinct to open with history or context is the "detective novel" failure mode again. Start with the answer, then reasoning, then evidence.
- **Lead with your strongest number.** Put the single most compelling quantitative finding in the opening paragraph — it signals rigor and gives the reader a concrete anchor before anything else.
- **Length discipline.** No more than roughly a tenth of the full document; aim for one page, two at most.
- **Audience-tailored, jargon-stripped.** Written for the reader's actual knowledge level and priorities.

This matches the user's own established habit exactly — exec summary opens with the recommendation, not market context — which is textbook Pyramid Principle correctly applied, not a deviation from it.

## The `reasoning` target stays off here by default

A report built to be skimmed earns its keep by answering first, and a reader who wants the working can be given an appendix. Take the `reasoning` target (`reference/targets/reasoning.md`) on a report only when the client is buying the analysis itself, a diligence memo or a model review, rather than a decision. Then put the trail in an appendix, never in the exec summary.

## Tables vs. prose

Same rule as the constitution states generally, doubly load-bearing here: a table earns its place only when the reader is meant to glance across genuinely parallel, comparable items. If a result can be stated clearly in a sentence or two, prose is the better choice — a table forces false parallelism onto content that doesn't have it. Within a table, keep column-by-column parallelism (same grammatical form, same logical category per column).

The user's own stated test, worth repeating because it's more precise than most published versions of this rule: keep a table only when someone should just glance over it and everything in it is genuinely related; when the reader needs to follow where an action item or conclusion is coming from, use prose subsections instead.

## Comparison to established habits — where this confirms, and one nuance to check

| Established habit | Match to published practice |
|---|---|
| Exec summary opens with the recommendation | Exact match to BLUF and Minto's Answer-first structure. Not a deviation, textbook application. |
| Opinionated, no fluff | Matches the "governing thought" discipline — a pyramid document argues for one answer, not a balanced survey of every option. |
| Tables only for genuinely parallel items | Matches Google's technical-writing guidance and Scribbr's table-vs-prose rule almost exactly — the user's version is more precisely stated than most published sources. |

## Confirmed: the exec summary carries the actual recommendation

Resolved. The exec summary states the recommendation up front, in full — a later "Recommendations" section restates and details the same answer with more evidence, it never introduces the recommendation for the first time. This is the standing rule for this profile, and it's the textbook Pyramid Principle application, not a deviation from it. Never structure a report so the exec summary withholds the actual answer for a later section to reveal.
