import os
import sys
from typing import Literal

from dotenv import load_dotenv
from mcp.server.mcpserver import MCPServer
from pydantic import BaseModel, Field

sys.path.insert(0, os.path.dirname(__file__))
load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))

import cloudflare_client
import cohere_client
import feedback_log
import gemini_client
import groq_client
import mistral_client
import openrouter_client
import plan_review_state
import tracking

mcp = MCPServer(
    name="gemini-second-opinion",
    instructions=(
        "Tools for getting an independent Gemini, Mistral, Groq, Cohere, "
        "Cloudflare Workers AI, or OpenRouter review of a plan or approach, and "
        "for tracking repeated-failure / repeated-edit signals so Claude can "
        "decide when to escalate on its own."
    ),
)

_BLIND_REVIEWER_INSTRUCTION = """You are an independent technical reviewer. You were \
brought in specifically because you have no stake in, and were not involved in \
producing, whatever you're about to see. Your job is not to validate it.

Assume nothing described is already correct. For the problem/situation given, check:
1. Is there established prior art or a standard approach for this?
2. What would break with the approach described (scalability, dependencies, edge cases)?
3. Is there a simpler alternative that solves the same problem?
4. What's being overlooked?

Be direct about problems. Agreement is not the default — if something is genuinely \
fine, say so briefly and move on, but do not agree just to be agreeable."""

_PLAN_CRITIC_INSTRUCTION = """You are an independent reviewer checking a project plan \
against a standard pre-build checklist, before any code is written. You were not \
involved in producing this plan. Evaluate it against each of these, briefly:

1. Problem clarity — is the problem stated without assuming the chosen solution?
2. Prior art & alternatives — has this been solved before, and were simpler options \
   considered and rejected for a real reason (not just unconsidered)?
3. Pre-mortem — assume this plan fails in 6 months; what's the most likely reason \
   (scalability, third-party dependency/rate limits, latency, integration points)?
4. Scope guard — is there a clear boundary on what this does NOT do?
5. Definition of ready — is the scope clear enough to estimate and know when to stop?

Don't rubber-stamp. Flag anything genuinely missing or weak; say briefly if a section \
is solid.

Separately, list every distinct concern significant enough to deserve deeper, \
narrower scrutiny than this broad pass gives it -- not just the top one, as many as \
are genuinely real (could be 2, could be 15)."""


class _Concern(BaseModel):
    severity: Literal["HIGH", "MEDIUM", "LOW"] = Field(
        description="How critical this concern is"
    )
    question: str = Field(
        description="A precise, self-contained question someone could investigate on its own"
    )


class _PlanCritique(BaseModel):
    critique_text: str = Field(
        description="The full prose critique against the 5-point checklist"
    )
    concerns: list[_Concern] = Field(
        description="Every distinct concern worth deeper scrutiny, most important first"
    )


# (client_module, display name, possessive form for the unavailable-message text)
_PROVIDERS = {
    "gemini": (gemini_client, "Gemini", "Google's"),
    "mistral": (mistral_client, "Mistral", "Mistral's"),
    "groq": (groq_client, "Groq", "Groq's"),
    "cohere": (cohere_client, "Cohere", "Cohere's"),
    "cloudflare": (cloudflare_client, "Cloudflare Workers AI", "Cloudflare's"),
    "openrouter": (openrouter_client, "OpenRouter", "OpenRouter's"),
}


def _safe_generate(provider: str, prompt: str, system_instruction: str) -> str:
    client_module, name, possessive = _PROVIDERS[provider]
    try:
        return client_module.generate(prompt, system_instruction=system_instruction)
    except Exception as e:
        return _unavailable_message(e, name, possessive)


def _unavailable_message(e: Exception, provider: str, possessive: str) -> str:
    # Each client module defines its own MissingApiKeyError/InvalidApiKeyError
    # (and, where limits are hard, QuotaExhaustedError)
    # rather than sharing a base class (keeps the modules independent, no
    # cross-provider coupling) -- check by name instead of isinstance against
    # every module, so this stays correct as more providers get added.
    if type(e).__name__ in (
        "MissingApiKeyError",
        "InvalidApiKeyError",
        "QuotaExhaustedError",
    ):
        return str(e)
    msg = str(e)
    lower = msg.lower()
    is_infra = any(
        hint in lower
        for hint in ("rate", "429", "503", "502", "504", "overload", "timeout", "timed out", "all ")
    )
    if not is_infra:
        return f"{provider} call failed: {msg}"
    return (
        f"{provider} is currently unavailable (all fallback models were overloaded or "
        f"rate-limited after retries): {msg}\n\n"
        f"This is {possessive} free-tier infrastructure, not a config problem — proceed "
        "on your own judgment for now and retry the second opinion shortly."
    )


def _deep_dive_one(plan_summary: str, severity: str, question: str) -> str:
    answer = _safe_generate(
        "gemini",
        f"A broad review of this plan flagged the following as needing deeper, "
        f"more specific scrutiny than a checklist pass gives it (severity: "
        f"{severity}):\n{question}\n\n"
        f"Full plan for reference:\n{plan_summary}\n\n"
        f"Go deep on this one point -- precise and detailed. Don't repeat the "
        f"broad checklist; focus entirely on answering this question.",
        _BLIND_REVIEWER_INSTRUCTION,
    )
    return f"### [{severity}] {question}\n\n{answer}"


def _deep_dive_batch(plan_summary: str, batch: list[tuple[str, str]]) -> str:
    # One call per concern (not one combined call) -- batching multiple deep
    # dives into a single prompt was found to dilute depth and risk output
    # truncation, defeating the point of asking for specificity.
    return "\n\n".join(
        _deep_dive_one(plan_summary, severity, question)
        for severity, question in batch
    )


def _pending_note(plan_id: str) -> str:
    remaining = plan_review_state.pending_count(plan_id)
    if remaining == 0:
        return ""
    high = plan_review_state.pending_high_count(plan_id)
    urgency = f" ({high} marked HIGH)" if high else ""
    return (
        f"\n\n---\n\n{remaining} more concern(s) identified but not yet gone deep on"
        f"{urgency}. Call continue_plan_review(plan_id=\"{plan_id}\") for the next batch."
    )


@mcp.tool(
    description=(
        "Get an independent Gemini review of a specific problem/approach. Pass the "
        "situation neutrally (what's being done and why it's needed) — do NOT include "
        "your own justification for why the approach is correct, since that biases the "
        "review. If the problem swaps or extends one component behind an existing "
        "interface (e.g. a new implementation of some Extractor/Client/Repository), "
        "describe what already calls it and how — caching, batching, retries — not just "
        "the interface's own input/output contract, or a cost/repetition critique will "
        "reason from an incomplete picture and can get the caller's behavior backwards. "
        "Use for on-demand checks and for ambiguity/fork triggers. If the "
        "response comes back wrong, unhelpful, or oddly framed, call log_feedback "
        "rather than just silently discounting it. Also call log_feedback if it "
        "does something notably well — e.g. catches a real issue you'd have missed, "
        "or independently converges with something already found elsewhere — but "
        "only for genuinely surprising/validating outcomes, not every routine call."
    )
)
def ask_gemini(problem: str, attempts_tried: str = "") -> str:
    prompt = f"Problem / situation:\n{problem}"
    if attempts_tried:
        prompt += f"\n\nWhat's been tried so far (outcomes, not reasoning):\n{attempts_tried}"
    return _safe_generate("gemini", prompt, _BLIND_REVIEWER_INSTRUCTION)


@mcp.tool(
    description=(
        "Get an independent Mistral review of a specific problem/approach -- same "
        "purpose as ask_gemini, but a genuinely different model lineage (different "
        "lab, different training approach), for when you specifically want model "
        "diversity rather than another Gemini call -- e.g. cross-checking a Gemini "
        "finding independently, or when Gemini's answer felt uncertain or you want a "
        "second, differently-biased take. Pass the situation neutrally (what's being "
        "done and why it's needed) — do NOT include your own justification for why "
        "the approach is correct, since that biases the review. If the problem swaps "
        "or extends one component behind an existing interface, describe what "
        "already calls it and how — caching, batching, retries — not just the "
        "interface's own input/output contract, or a cost/repetition critique will "
        "reason from an incomplete picture and can get the caller's behavior "
        "backwards. If the response comes back wrong, unhelpful, or oddly framed, "
        "call log_feedback rather than just silently discounting it. Also call "
        "log_feedback if it does something notably well — but only for genuinely "
        "surprising/validating outcomes, not every routine call."
    )
)
def ask_mistral(problem: str, attempts_tried: str = "") -> str:
    prompt = f"Problem / situation:\n{problem}"
    if attempts_tried:
        prompt += f"\n\nWhat's been tried so far (outcomes, not reasoning):\n{attempts_tried}"
    return _safe_generate("mistral", prompt, _BLIND_REVIEWER_INSTRUCTION)


@mcp.tool(
    description=(
        "Get an independent Groq review of a specific problem/approach -- same "
        "purpose as ask_gemini/ask_mistral, a third, differently-trained model for "
        "when you want diversity rather than another Gemini call, or when Gemini's "
        "daily free-tier quota is exhausted and you still want a second opinion "
        "today. Pass the situation neutrally (what's being done and why it's "
        "needed) — do NOT include your own justification for why the approach is "
        "correct, since that biases the review. If the problem swaps or extends "
        "one component behind an existing interface, describe what already calls "
        "it and how — caching, batching, retries — not just the interface's own "
        "input/output contract, or a cost/repetition critique will reason from an "
        "incomplete picture and can get the caller's behavior backwards. If the "
        "response comes back wrong, unhelpful, or oddly framed, call log_feedback "
        "rather than just silently discounting it. Also call log_feedback if it "
        "does something notably well — but only for genuinely surprising/"
        "validating outcomes, not every routine call."
    )
)
def ask_groq(problem: str, attempts_tried: str = "") -> str:
    prompt = f"Problem / situation:\n{problem}"
    if attempts_tried:
        prompt += f"\n\nWhat's been tried so far (outcomes, not reasoning):\n{attempts_tried}"
    return _safe_generate("groq", prompt, _BLIND_REVIEWER_INSTRUCTION)


_REVIEW_TAIL = (
    "Pass the situation neutrally (what's being done and why it's needed) -- do "
    "NOT include your own justification for why the approach is correct, since "
    "that biases the review. If the problem swaps or extends one component behind "
    "an existing interface, describe what already calls it and how. If the "
    "response is wrong, unhelpful, or notably good, call log_feedback."
)


@mcp.tool(
    description=(
        "Get an independent Cohere (Command family) review of a specific "
        "problem/approach -- same purpose as ask_gemini, from another lab. The "
        "trial key allows only 1,000 calls a month, so use it when you want this "
        "extra angle, not as the routine reviewer. Needs COHERE_API_KEY; says so "
        "if it isn't set. " + _REVIEW_TAIL
    )
)
def ask_cohere(problem: str, attempts_tried: str = "") -> str:
    prompt = f"Problem / situation:\n{problem}"
    if attempts_tried:
        prompt += f"\n\nWhat's been tried so far (outcomes, not reasoning):\n{attempts_tried}"
    return _safe_generate("cohere", prompt, _BLIND_REVIEWER_INSTRUCTION)


@mcp.tool(
    description=(
        "Get an independent review of a specific problem/approach from an open "
        "model on Cloudflare Workers AI (GLM first, then Llama/Gemma) -- same "
        "purpose as ask_gemini, with a model family the other reviewers don't "
        "use. Free plan: 10,000 neurons a day. Needs CLOUDFLARE_ACCOUNT_ID and "
        "CLOUDFLARE_API_TOKEN; says so if they aren't set. " + _REVIEW_TAIL
    )
)
def ask_cloudflare(problem: str, attempts_tried: str = "") -> str:
    prompt = f"Problem / situation:\n{problem}"
    if attempts_tried:
        prompt += f"\n\nWhat's been tried so far (outcomes, not reasoning):\n{attempts_tried}"
    return _safe_generate("cloudflare", prompt, _BLIND_REVIEWER_INSTRUCTION)


@mcp.tool(
    description=(
        "Get an independent review of a specific problem/approach from a free "
        "model on OpenRouter (NVIDIA Nemotron first) -- same purpose as "
        "ask_gemini. Only ':free' models are ever called. Limits: 20 requests a "
        "minute and 50 a day, so don't use it as the routine reviewer. Free "
        "providers may log or train on what is sent, so leave out anything "
        "private. Needs OPENROUTER_API_KEY; says so if it isn't set. "
        + _REVIEW_TAIL
    )
)
def ask_openrouter(problem: str, attempts_tried: str = "") -> str:
    prompt = f"Problem / situation:\n{problem}"
    if attempts_tried:
        prompt += f"\n\nWhat's been tried so far (outcomes, not reasoning):\n{attempts_tried}"
    return _safe_generate("openrouter", prompt, _BLIND_REVIEWER_INSTRUCTION)


_DEFAULT_PERSONAS = [
    "a pragmatic engineer who has to build and maintain this",
    "the end user who has to actually live with the result",
    "someone accountable for cost, timeline, or resourcing",
    "a skeptic doing a pre-mortem, looking for why this fails in six months",
    "a security and privacy reviewer looking at data handling and misuse",
    "someone who inherits this a year from now and has to change it",
]
_MULTI_ANGLE_PROVIDERS = [
    "gemini",
    "mistral",
    "groq",
    "cohere",
    "cloudflare",
    "openrouter",
]


@mcp.tool(
    description=(
        "Run the same plan/problem through several independent reviewer personas "
        "(e.g. a skeptical engineer, an end user, a budget owner), each a "
        "separate blind call spread round-robin across whichever of Gemini/"
        "Mistral/Groq/Cohere/Cloudflare/OpenRouter have keys configured -- both "
        "for genuinely different stakeholder angles and to avoid burning through "
        "any single provider's daily free-tier quota on one review. Use this "
        "instead of several separate ask_gemini calls when a decision has real "
        "tradeoffs across different concerns (technical soundness, user "
        "experience, cost, risk) and a single broad critique_plan pass would "
        "flatten them into one voice. Pass personas as a list of short role "
        "descriptions (2-5 recommended, e.g. 'a security engineer reviewing "
        "attack surface', 'a first-time user with no context'); omit to use "
        "sensible defaults (engineer, end user, budget owner, pre-mortem "
        "skeptic, security/privacy, future maintainer). Each persona's answer is independent and blind to the "
        "others and to any prior persona's answer in this same call -- this is "
        "deliberately parallel/independent framing, not a live debate between "
        "personas. If a section's provider was unavailable, that's noted "
        "inline rather than silently dropped."
    )
)
def multi_angle_review(plan_summary: str, personas: list[str] | None = None) -> str:
    personas = personas or _DEFAULT_PERSONAS
    available = [p for p in _MULTI_ANGLE_PROVIDERS if _PROVIDERS[p][0].is_configured()]
    skipped = [_PROVIDERS[p][1] for p in _MULTI_ANGLE_PROVIDERS if p not in available]
    if not available:
        return (
            "No review provider has a key configured. Set at least one of "
            "GEMINI_API_KEY, MISTRAL_API_KEY, GROQ_API_KEY, COHERE_API_KEY, "
            "OPENROUTER_API_KEY, or CLOUDFLARE_ACCOUNT_ID with CLOUDFLARE_API_TOKEN."
        )
    sections = []
    for i, persona in enumerate(personas):
        provider = available[i % len(available)]
        instruction = (
            f"You are reviewing as: {persona}. You were not involved in "
            "producing this plan and have no stake in defending it. Evaluate it "
            "strictly from this perspective -- what would concern someone in "
            "this specific role, not a generic technical review. Be direct; "
            "agreement is not the default."
        )
        answer = _safe_generate(provider, f"Plan to review:\n{plan_summary}", instruction)
        _, provider_name, _ = _PROVIDERS[provider]
        sections.append(f"### {persona} (via {provider_name})\n\n{answer}")
    if skipped:
        sections.append(f"Skipped, no key configured: {', '.join(skipped)}.")
    return "\n\n---\n\n".join(sections)


@mcp.tool(
    description=(
        "Get an independent Gemini critique of a drafted plan, checked against a "
        "standard pre-build checklist (prior art, pre-mortem, scope, definition of "
        "ready). Automatically follows up with a second call that drills into the "
        "batch of concerns (up to 5, highest severity first) that most need deeper "
        "scrutiny than a broad checklist pass gives them -- so the result is a "
        "broad pass plus a focused deep-dive, not just a broad pass. If more than 5 "
        "real concerns were found, the response includes a plan_id and says how "
        "many are pending -- check for that note and call "
        "continue_plan_review(plan_id) for the next batch, don't assume one call "
        "covered everything on a large/complex plan. Use right after a plan is "
        "drafted, before implementation starts. plan_summary should be more than "
        "the interface being changed: if it swaps or extends one component behind "
        "an existing interface, say what already calls it and how -- caching, "
        "batching, retries -- or a cost/repetition concern will reason from an "
        "incomplete picture (see ask_gemini's description for why). "
        "If the critique is off-base or "
        "unhelpful, call log_feedback about it. Also log it if the critique is "
        "notably good (catches something real, converges independently with "
        "existing findings) — only for genuinely surprising/validating outcomes, "
        "not every routine call."
    )
)
def critique_plan(plan_summary: str) -> str:
    try:
        result: _PlanCritique = gemini_client.generate(
            f"Plan to review:\n{plan_summary}",
            system_instruction=_PLAN_CRITIC_INSTRUCTION,
            response_schema=_PlanCritique,
        )
    except Exception as e:
        return _unavailable_message(e, "Gemini", "Google's")

    if not result.concerns:
        return result.critique_text

    concerns = [(c.severity, c.question) for c in result.concerns]
    plan_id = plan_review_state.start(plan_summary, concerns)
    batch = plan_review_state.next_batch(plan_id)
    deep_dive = _deep_dive_batch(plan_summary, batch)

    return (
        f"{result.critique_text}\n\n---\n\n## Deep dive\n\n{deep_dive}"
        f"{_pending_note(plan_id)}"
    )


@mcp.tool(
    description=(
        "Continue a critique_plan review that had more concerns than fit in one "
        "batch -- goes deep on the next batch (up to 5, highest severity first) of "
        "that review's previously-identified concerns. plan_id comes from the "
        "critique_plan (or a prior continue_plan_review) response that reported "
        "concerns pending. Returns a message if plan_id is unknown/expired (only "
        "the 5 most recent plan reviews are kept) or everything's already covered."
    )
)
def continue_plan_review(plan_id: str) -> str:
    plan_summary = plan_review_state.get_plan_summary(plan_id)
    if plan_summary is None:
        return f"Unknown or expired plan_id ({plan_id!r}) — call critique_plan again."

    batch = plan_review_state.next_batch(plan_id)
    if not batch:
        return "No pending concerns — everything from that critique_plan run has been covered."

    deep_dive = _deep_dive_batch(plan_summary, batch)
    return f"## Deep dive (continued)\n\n{deep_dive}{_pending_note(plan_id)}"


@mcp.tool(
    description=(
        "Record a repeated error or repeated edit-without-progress event. event_type "
        "is 'error' or 'edit'; signature identifies what's repeating (e.g. the error "
        "message, or the file+symptom being edited); context is a short factual note "
        "on that specific occurrence. Returns whether the repeat threshold (3) has "
        "been crossed — if triggered is true, call ask_gemini next with the "
        "accumulated contexts."
    )
)
def track_event(event_type: str, signature: str, context: str) -> dict:
    return tracking.record_event(event_type, signature, context)


@mcp.tool(
    description=(
        "Clear repeat-tracking counters, e.g. once a stuck problem is actually "
        "resolved or abandoned. Omit both args to clear everything."
    )
)
def reset_tracking(event_type: str | None = None, signature: str | None = None) -> str:
    tracking.reset_event(event_type, signature)
    return "cleared"


@mcp.tool(
    description=(
        "Record one small planning decision into the batch (for the 'small aspect' "
        "go-ahead gate). Returns whether the batch is ready to flush (5 accumulated) "
        "— if ready_to_flush is true, call flush_decision_batch next."
    )
)
def record_decision(context: str) -> dict:
    return tracking.record_decision(context)


@mcp.tool(
    description=(
        "Flush the accumulated small-decision batch and get one independent Gemini "
        "check covering all of them together, instead of one call per decision."
    )
)
def flush_decision_batch() -> str:
    items = tracking.flush_decisions()
    if not items:
        return "No pending decisions to review."
    joined = "\n".join(f"- {item}" for item in items)
    return _safe_generate(
        "gemini",
        f"Small planning decisions made so far, batched for review:\n{joined}",
        _BLIND_REVIEWER_INSTRUCTION,
    )


@mcp.tool(
    description=(
        "Log an issue, feedback, or idea about this tool's own behavior, to be "
        "reviewed later from within the gemini-second-opinion project itself (that "
        "project stays scoped to maintaining this tool — it doesn't do other "
        "projects' work, so findings get recorded here instead of acted on inline). "
        "Use this when: a response from ask_gemini/critique_plan was wrong, "
        "unhelpful, or missed something obvious; a trigger threshold felt "
        "mis-calibrated; a usage pattern suggests this tool should support "
        "something it doesn't yet; or (less often) it did something notably well "
        "-- caught something real, or independently converged with an existing "
        "finding -- worth remembering as a validated win, not a routine success. "
        "project_name should identify the calling project (e.g. its directory "
        "name). category is a short free-text label like 'issue', 'feedback', "
        "'idea', or 'win'."
    )
)
def log_feedback(project_name: str, category: str, note: str) -> str:
    return feedback_log.log(project_name, category, note)


if __name__ == "__main__":
    mcp.run()
