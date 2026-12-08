import os
import re
import time

import httpx
from google import genai
from google.genai import errors, types

try:  # newer google-genai releases use httpx2 as their transport
    import httpx2
except ImportError:
    httpx2 = None

_MODEL_CACHE_TTL = 3600
_RETRIES_PER_MODEL = 2  # quick retry on the same model before falling back
_RETRY_WAIT_SECONDS = 2
# Bound the cascade against a pathological case (Google's list growing huge),
# not against the current real list -- 20 comfortably covers the full
# filtered chain today (~15: 12 Flash-tier + 3 Pro-tier) so Pro is actually
# reachable, not just present in theory. Each model has its own separate
# daily free-tier quota bucket, so a wide cascade meaningfully improves the
# odds *some* model still has quota left when the usual ones are exhausted
# (see CONTEXT.md, 2026-09-03).
_MAX_MODELS_TRIED = 20
_RETRYABLE_STATUS = {429, 503}
# A model can accept a request and never answer (seen 2026-12-07 on a Flash
# model). Without a limit that blocks the whole review, so: cap each request,
# cap the whole cascade, and skip a model that timed out for a while.
_REQUEST_TIMEOUT_SECONDS = 60
_TOTAL_BUDGET_SECONDS = 240
_SLOW_SKIP_SECONDS = 3600
_TIMEOUT_ERRORS = (httpx.TimeoutException,) + ((httpx2.TimeoutException,) if httpx2 else ())
_TRANSPORT_ERRORS = (httpx.TransportError,) + ((httpx2.TransportError,) if httpx2 else ())
# Model names that match on tier substrings (e.g. "gemini-2.5-flash-image")
# but are actually a different modality/specialty -- wrong for a text
# critique call regardless of tier or quota.
_EXCLUDED_MODEL_HINTS = (
    "tts", "image", "transcribe", "robotics", "computer-use", "customtools", "omni",
)

_client: genai.Client | None = None
_model_cache: dict = {"name": None, "fetched_at": 0}
# Models confirmed exhausted for the day (not just rate-limited) this process
# lifetime -- skipped on later calls instead of re-wasting 2 retries x 2s
# sleep on a model that won't recover until tomorrow regardless. A wider
# fallback cascade (see _MAX_MODELS_TRIED) makes this matter more: without
# it, a bad day means re-paying the same latency on every single call.
_exhausted_today: set[str] = set()
# model name -> time until which it is skipped after not answering in time
_slow_until: dict[str, float] = {}


class MissingApiKeyError(RuntimeError):
    """GEMINI_API_KEY isn't set. Distinct from a retryable/infra failure --
    callers should surface this message as-is instead of wrapping it in
    generic "infra is flaky, not a config problem" framing, since it is
    exactly a config problem with a specific fix.
    """


def is_configured() -> bool:
    return bool(os.environ.get("GEMINI_API_KEY"))


def _get_client() -> genai.Client:
    global _client
    if _client is None:
        api_key = os.environ.get("GEMINI_API_KEY")
        if not api_key:
            raise MissingApiKeyError(
                "GEMINI_API_KEY is not set. Get a free-tier key: go to "
                "https://aistudio.google.com/apikey, sign in with a Google "
                'account, click "Create API key", then set it as '
                "GEMINI_API_KEY (via this plugin's install-time prompt, or a "
                ".env file in the project root if running this standalone)."
            )
        _client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=_REQUEST_TIMEOUT_SECONDS * 1000),
        )
    return _client


def _tier_chain(names: set[str], versioned: list[tuple[tuple[int, int], str]], latest_alias: str) -> list[str]:
    versioned.sort(reverse=True)
    chain = [name for _, name in versioned]
    if latest_alias in names and latest_alias in chain:
        chain = [latest_alias] + [n for n in chain if n != latest_alias]
    return chain


def _model_candidates(client: genai.Client) -> list[str]:
    """Ordered fallback chain: Flash tier first (cheap, fast, the default
    preference), then Pro tier as a real fallback -- not just Flash-tier
    variants -- since each model has its own separate daily free-tier quota,
    so Pro having spare quota when every Flash model is exhausted for the day
    is a real, useful case, not a theoretical one. All derived from the live
    model list (never hardcoded).

    Within each tier: Google's "-latest" alias first (their pointer to
    current stable), then versioned models newest-to-oldest. If the top
    choice is overloaded or out of quota, generate() falls back down this
    list rather than hammering the same model.
    """
    now = time.time()
    if _model_cache["name"] and now - _model_cache["fetched_at"] < _MODEL_CACHE_TTL:
        return _model_cache["name"]

    names = set()
    flash_versioned = []
    pro_versioned = []
    for m in client.models.list():
        name = getattr(m, "name", "") or ""
        short = name.split("/")[-1]
        if not short.startswith("gemini-"):
            continue
        if "generateContent" not in (getattr(m, "supported_actions", None) or []):
            continue
        if any(bad in short for bad in _EXCLUDED_MODEL_HINTS):
            continue
        names.add(short)
        match = re.search(r"gemini-(\d+)\.(\d+)", short)
        version = (int(match.group(1)), int(match.group(2))) if match else (0, 0)
        if "flash" in short:  # covers both "flash" and "flash-lite"
            flash_versioned.append((version, short))
        elif "pro" in short:
            pro_versioned.append((version, short))

    chain = _tier_chain(names, flash_versioned, "gemini-flash-latest") + _tier_chain(
        names, pro_versioned, "gemini-pro-latest"
    )

    if not chain:
        raise RuntimeError(
            "No usable Gemini model found via the live model list. "
            "Check the API key and https://ai.google.dev/gemini-api/docs/models"
        )

    _model_cache["name"] = chain
    _model_cache["fetched_at"] = now
    return chain


def generate(
    prompt: str,
    system_instruction: str | None = None,
    model: str | None = None,
    response_schema: type | None = None,
):
    """Returns response.text normally, or a parsed instance of response_schema
    (a Pydantic model class) when response_schema is given -- for structured
    output that doesn't depend on regex-parsing free text.
    """
    client = _get_client()
    models_to_try = [model] if model else _model_candidates(client)[:_MAX_MODELS_TRIED]
    # Skip models already confirmed exhausted for today, unless that would
    # empty the cascade entirely -- in the rare true-worst-case (everything
    # exhausted), still try them rather than failing with no attempt at all.
    fresh = [
        m for m in models_to_try
        if m not in _exhausted_today and _slow_until.get(m, 0) <= time.time()
    ]
    models_to_try = fresh or models_to_try

    config_kwargs = {"system_instruction": system_instruction}
    if response_schema is not None:
        config_kwargs["response_mime_type"] = "application/json"
        config_kwargs["response_schema"] = response_schema
    config = types.GenerateContentConfig(**config_kwargs)

    last_error: Exception | None = None
    deadline = time.monotonic() + _TOTAL_BUDGET_SECONDS
    tried: list[str] = []
    for model_name in models_to_try:
        if time.monotonic() >= deadline:
            break
        tried.append(model_name)
        for attempt in range(_RETRIES_PER_MODEL):
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=config,
                )
            except _TRANSPORT_ERRORS as e:
                # no retry on the same model: another wait would likely be the same
                last_error = e
                if isinstance(e, _TIMEOUT_ERRORS):
                    _slow_until[model_name] = time.time() + _SLOW_SKIP_SECONDS
                break
            except errors.APIError as e:
                status = getattr(e, "code", None)
                last_error = e
                if status == 504:  # server-side version of the same timeout
                    _slow_until[model_name] = time.time() + _SLOW_SKIP_SECONDS
                    break
                if status not in _RETRYABLE_STATUS:
                    raise
                # "PerDay" in the quota id (vs a per-minute rate limit) means
                # this model won't recover until tomorrow -- no point paying
                # the retry wait on it again this process lifetime.
                if status == 429 and "PerDay" in str(e):
                    _exhausted_today.add(model_name)
                    break
                if attempt < _RETRIES_PER_MODEL - 1:
                    time.sleep(_RETRY_WAIT_SECONDS)
                continue  # exhausted retries on this model, fall through to next one

            if response_schema is None:
                return response.text or ""

            if response.parsed is not None:
                return response.parsed

            # The SDK sets .parsed to None (no exception) when the model's output
            # didn't validate against response_schema -- treat that as retryable,
            # same as a 429/503, rather than silently returning None (which used
            # to crash the caller with an unhelpful AttributeError further up).
            last_error = RuntimeError(
                "Model output didn't match the expected schema "
                f"(raw response started: {(response.text or '')[:200]!r})"
            )
            if attempt < _RETRIES_PER_MODEL - 1:
                time.sleep(_RETRY_WAIT_SECONDS)

    raise RuntimeError(
        f"All {len(tried)} Gemini models tried ({', '.join(tried)}) were unavailable "
        f"or did not answer in time (limit {_REQUEST_TIMEOUT_SECONDS}s each, "
        f"{_TOTAL_BUDGET_SECONDS}s in total). Last error: {type(last_error).__name__}: {last_error}"
    )
