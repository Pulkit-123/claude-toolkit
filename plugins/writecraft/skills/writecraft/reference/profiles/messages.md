# Messages: Email, Slack, DM

Validation status: partially grounded. Audience-tiering below matches one real data point from the user's history (a handoff email: warm, grateful, professional, flagged open questions instead of guessing). The operational-managerial cluster (status updates, feedback, crisis writing, escalation) is **forward-looking**, not yet backed by real use, so treat every framework in sections 2-5 as the sensible default until a real instance corrects it. Don't present these as the user's style; they aren't yet.

Inherits the constitution's banned-word list, no-em-dash rule, and anti-scaffolding rules by default. This file only adds message-specific structure.

**A specific correction, found in testing:** a message where the actual reason/cause was already given (e.g. "the timeline needs to slip because a vendor integration isn't ready") still got blocked pending the recipient's name, the project name, and other pure metadata. That's over-applying the constitution's precision rule. If the substance — the actual reason, the actual ask — is already in hand, draft the complete message with bracketed placeholders for missing names/dates/titles (`[Manager's name]`) and flag them at the end, rather than holding the whole draft hostage to details that don't change what the message says. Only stop and ask when the *cause or claim itself* is missing, not when it's just addressed to a placeholder.

## 1. Audience tiers

Pick the tier from who's reading, not from the topic. Match the recipient's own usual register — mirroring a casual sender is not unprofessional.

**Peer/casual** (colleagues at your level, daily collaborators)
- Semi-formal greeting fine ("Hi Name," "Hey team"). Can open straight into the point.
- Short. Familiarity substitutes for context-setting — don't re-explain what they already know.

**Operational/internal** (cross-functional partners, your manager, stakeholders you don't work with daily)
- Subject line does real work — specific enough to triage without opening ("Question about Q3 budget timeline," not "Question" or "Quick q").
- Purpose stated in the first 2-3 sentences. One topic per message — multiple asks get partial answers, split them.
- Standard shape: greeting → purpose → 1-2 body sections → explicit next step/ask → sign-off. Short paragraphs, bullets only for genuinely parallel items.
- No jargon/acronyms the recipient may not share, even inside the same company.

**Senior/external/formal** (executives, clients, anyone without established standing)
- Higher formality is the default until you have evidence the relationship allows otherwise — full sentences, no emoji, "Dear Name" over "Hi" for a first contact.
- For executives specifically: time, not politeness, is the constraint. They're scanning for "on track / at risk / blocked" and "what decision do you need from me" in under a minute — lead with that, not a narrative build-up.
- For external/client messages: warmth and gratitude aren't in tension with professionalism — they're expected — but don't let warmth substitute for clarity on open items. Flag what's genuinely unresolved rather than guessing at an answer to sound complete. A good handoff email does exactly this: grateful, professional, and explicit about open questions (recipient, signer, attachment names) instead of filling them in.

Universal, regardless of tier: draft it, let anything with real stakes sit before sending; proofread.

## 2. Async status updates

Two skeletons, pick by audience.

**Peer/team-facing — three buckets:**
- What I did / What's next / Blockers (or: Wins → In progress → Blockers).
- Keep blockers in their own labeled section. Don't bury a blocker inside a paragraph of accomplishments — it's the one thing the reader needs to act on.

**Executive-facing — Jacob Kaplan-Moss's five-part frame** (Kaplan-Moss, Django co-creator and former VP Eng at Heroku, writing from his own operating experience — [jacobian.org](https://jacobian.org/2021/mar/5/exec-status-update/)):
1. Overall read first — "on track" / "worried about," then the number that backs it up.
2. Highlights — one or two real wins, credit people by name.
3. Risks — one or two things that actually need executive attention, not a full risk register.
4. Request — the specific thing you need from them.
5. Open floor — invite questions.

His core point, worth keeping verbatim in spirit: executives value someone who **filters** for what matters over someone who proves effort by including everything. Over-inclusion reads as inability to prioritize, not thoroughness.

**BLUF** (Bottom Line Up Front — US military doctrine, adapted into business writing): the first line should be answerable as on-track/at-risk/blocked, not a scene-setting preamble. Applies to both skeletons above.

**Failure modes to actively avoid** (Atlassian's incident-writing guidance, generalizes past incidents):
- Passive voice reads as evasion — "we implemented a fix," not "a fix has been implemented."
- Vague quantifiers erode trust — a real number, not "over an hour."
- Non-apologies ("we apologize for any inconvenience") read worse than no apology. Say what happened and what you're doing.
- No flippancy while something is actually broken.

## 3. Feedback and delegation

**SBI — Situation, Behavior, Impact** (Center for Creative Leadership): anchor feedback to a specific moment ("at the 11am team meeting," not "lately"), describe only observed behavior with no character judgment ("you interrupted the budget presentation," not "you were rude"), then state the actual effect. CCL's own extension, **SBI-I**, adds Intent: ask what the person meant to do rather than assuming — turns one-way feedback into a conversation.

**Radical Candor** (Kim Scott): feedback sits at the intersection of caring personally and challenging directly. The trap to name explicitly — **Ruinous Empathy**, staying silent or softening to protect the relationship, which damages it worse long-term because the problem doesn't get fixed. Scott's own check: dressing up unkindness as "radical candor" is still unkindness — the label doesn't launder the tone.

**Delegation messages need three things explicit**, converged across BetterUp and Asana's guidance:
1. What exactly, to what standard — how will both of you know it's done right.
2. What the person can decide alone vs. what comes back to you first.
3. When progress gets checked — a date, never "soon."
State *why* it matters, not just the instruction — that's what separates delegation from a task dump.

## 4. Crisis / hard-conversation writing

**Structure choice**: buffer-first (context → bad news in the middle → remedy) for lower-trust or first-contact relationships; direct (bad news immediately, then explain) for people who already trust you or when stakes/time pressure make buffering read as evasive. Either way: truth and sincerity are non-negotiable — buffer the delivery, never the facts.

**Acknowledge → Own → Plan**, for anything crisis-adjacent:
- Speed matters more than polish — a holding statement now beats a perfect one later. Silence reads as guilt.
- Own it plainly. Don't minimize, don't shift blame even when responsibility is shared.
- A real apology has: regret, an explanation of what went wrong, acknowledged responsibility, a concrete plan, and a timeline. Sorry without a next step and a date is what makes "sorry" read as empty.
- Same failure modes as status updates: passive voice, hedged timelines, corporate-speak all read as concealment.

**DESC script** (Sharon and Gordon Bower; adopted into clinical team-communication training) — for confronting a specific behavior directly, distinct from broadcasting bad news:
- **D**escribe the behavior factually, no judgment language.
- **E**xpress the effect on you, "I" statements.
- **S**pecify the change you want, concretely.
- **C**onsequences — what happens if it does or doesn't change.

**Before writing any of this as an email**: Crucial Learning's own guidance (the publisher of *Crucial Conversations*) is that email is the *last resort* for genuinely crucial conversations — tone and repair signals don't survive text. If a conversation is adversarial or emotionally loaded, flag to the user that a call might serve them better before drafting the written version.

**The professional "no"** (smaller-stakes cousin): Acknowledge the request as reasonable → Explain briefly, one reason → Offer an alternative or partial yes. Order matters — acknowledgment before refusal keeps a no from reading as dismissive.

## 5. Escalation

**CLEAR framework:**
- **C**larity — state the issue plainly at the top (BLUF again).
- **L**ogical structure — how it got here, including what you already tried through normal channels. Skipping this is what makes an escalation read as jumping the chain of command.
- **E**mpathy — acknowledge impact on the people involved, not just the business problem.
- **A**ctionable — propose a solution, don't just report the problem.
- **R**esponse — what you need, by when, stated explicitly.

Documenting prior attempts is the single highest-leverage move here: it reframes the message from "complaint" to "next logical step." Executives operate under time scarcity, not information scarcity — same over-inclusion trap as status updates.

## Writing as the user (added 2026-12-09)
When drafting text the user will say or send as themselves (prompts for another chat, messages, points to read out), match how they dictate and write, not a polished corporate register. Read a few of the user's own messages in the session first and mirror sentence length and word choice.

## Anti-patterns (on top of the constitution's universal list)

Operational-managerial register specifically should avoid corporate passive-aggression: "per my last email," "just bubbling this up," "as previously mentioned." These read as veiled criticism dressed as neutrality — say the actual thing.
