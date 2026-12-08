# Technical docs for a non-expert external audience

No history to calibrate against yet — this is a sensible published-practice default; correct it the first time it's used for real.

Distinct from internal technical writing (specs, READMEs, system prompts — see the functional-technical register elsewhere in this system): this profile is specifically for a reader who is not another builder. Default audience assumption unless told otherwise: smart, motivated, zero prior exposure to this domain's vocabulary. Write the toothbrush-instructions version, not the peer-review version.

## The curse of knowledge

The core failure mode this whole profile exists to counter: deep familiarity with a topic makes it nearly impossible to reconstruct what it felt like *not* to know it, so a writer unconsciously assumes the reader shares context they don't have. Named concrete mitigations: let a draft sit and reread it with distance; get an actual member of the target audience to flag confusion, not just a peer expert; replace jargon with plain language and relatable analogies rather than textbook definitions; stay consciously present to the audience's likely knowledge state while drafting, rather than writing on autopilot.

Google's own technical-writing course frames audience analysis as step one, before drafting: identify the reader's role, their proximity to the subject, their expertise level, and how long since they last touched the topic. Their own illustration is worth keeping as a mental benchmark — write toothbrushing instructions for someone who has never brushed their teeth.

## The jargon-pairing rule

Nielsen Norman Group's concrete decision rule: before using a technical term, ask (a) do readers already know it, and (b) how important is it to the point. If it's unfamiliar but important, pair the plain-language explanation with the technical term — "[plain-language phrase] (technical term)" — rather than choosing one or the other. Make the definition meaningful to the reader's actual situation, not a textbook gloss; NN/g's research specifically found readers valued seeing both registers together because it prevented confusion between similarly-named technical concepts.

Acronyms: always spell out on first use, and re-define at the start of long sections rather than assuming the first mention carries through the whole document.

## Analogy quality, not just presence

A correct analogy demonstrates real structural understanding of the underlying mechanism — the standard Feynman-technique example is cash flow as a bathtub: inflow from the faucet, outflow through the drain, the problem is specifically when outflow exceeds inflow. A sloppy or approximate analogy is worse than none at all, because it teaches a wrong mental model that then has to be unlearned. Check every analogy for structural accuracy — does its mechanism actually match the real mechanism, or does it just share a vibe.

## Structure

Open with one sentence stating what the thing does for the reader, in outcome terms, before any mechanism detail. First use of any technical term gets the plain-language pairing described above. One analogy per genuinely load-bearing concept, checked for accuracy. Acronyms spelled out on first use per section.

## Anti-patterns

- Defining a term with a dictionary-style gloss instead of situating it in the reader's actual context — technically correct, still unhelpful.
- Introducing an acronym once, then using it bare for the rest of the piece.
- Piling on hedges and caveats to sound rigorous instead of committing to the clearest true simplification — the Constitution's "commit to a position" rule applies directly against over-hedging a technical claim into vagueness.
- Explaining a mechanism by restating its name in different words rather than explaining how it actually works — "it optimizes the routing layer" is not an explanation for a non-technical reader, it's a rephrasing of the jargon.
