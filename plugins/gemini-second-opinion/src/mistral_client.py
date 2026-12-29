import os
import re
import time

import httpx

_MODEL_CACHE_TTL = 3600
_RETRIES_PER_MODEL = 2  # quick retry on the same model before falling back
_RETRY_WAIT_SECONDS = 2
_MAX_MODELS_TRIED = 4  # bound the cascade so a long model list can't stall a call
# Models refused outright for this subscription don't count toward that bound
# (the refusal is instant), but get their own so a call can't probe forever.
_MAX_REFUSALS = 20
_RETRYABLE_STATUS = {429, 500, 502, 503, 504}
_BASE_URL = "https://api.mistral.ai/v1"
_TIMEOUT_SECONDS = 60.0

# Family order for the fallback chain. The free plan decides which models a key
# may actually use, and that changes; these only decide what is probed first.
_FAMILY_HINTS = (("ministral", "nemo"), ("small",))
_EXCLUDED_MODEL_HINTS = ("embed", "moderation", "ocr", "audio", "transcribe", "voxtral")

_api_key: str | None = None
_model_cache: dict = {"chain": None, "fetched_at": 0}
# Models this subscription can never call (found out from the API's answer).
_unusable_models: set[str] = set()


class MissingApiKeyError(RuntimeError):
    """MISTRAL_API_KEY isn't set. Distinct from a retryable/infra failure --
    callers should surface this message as-is instead of wrapping it in
    generic "infra is flaky, not a config problem" framing, since it is
    exactly a config problem with a specific fix. Mirrors
    gemini_client.MissingApiKeyError.
    """


class InvalidApiKeyError(RuntimeError):
    """The API rejected MISTRAL_API_KEY (401/403) -- a set-but-wrong key.
    Distinct from MissingApiKeyError (not set at all) and from a retryable
    infra failure: retrying across the model/fallback cascade wastes time on
    a key that will keep being rejected regardless of which model is tried.
    """


class QuotaExhaustedError(RuntimeError):
    """The plan or balance blocks API use; retrying can't help."""


def is_configured() -> bool:
    return bool(os.environ.get("MISTRAL_API_KEY"))


def _get_api_key() -> str:
    global _api_key
    if _api_key is None:
        key = os.environ.get("MISTRAL_API_KEY")
        if not key:
            raise MissingApiKeyError(
                "MISTRAL_API_KEY is not set. Create a key at "
                "https://console.mistral.ai/api-keys (API calls may need "
                "pay-as-you-go credit), then set it as MISTRAL_API_KEY (via "
                "this plugin's configuration prompt, or a .env file in the "
                "project root if running this standalone)."
            )
        _api_key = key
    return _api_key


def _auth_headers() -> dict:
    return {"Authorization": f"Bearer {_get_api_key()}"}


def _is_unusable_model(response: httpx.Response) -> bool:
    """True when this model will never work on this plan, however long we wait:
    a rate limit of zero, or a "not in your subscription tier" refusal. Neither
    says anything bad about the key.
    """
    if response.status_code == 429:
        return any(
            name.lower().startswith("x-ratelimit-limit-") and value.strip() == "0"
            for name, value in response.headers.items()
        )
    if response.status_code == 403:
        try:
            payload = response.json()
            error = payload.get("error") or payload
            return error.get("type") == "tier_not_allowed"
        except (ValueError, AttributeError):
            return False
    return False


def _check_response(response: httpx.Response) -> None:
    if response.status_code == 402:
        raise QuotaExhaustedError(
            "Mistral refused the request (HTTP 402): this account's plan has no "
            "API usage. Add pay-as-you-go credit or a plan that includes the API "
            "in the Mistral admin console, or use another reviewer."
        )
    if response.status_code in (401, 403):
        raise InvalidApiKeyError(
            "Mistral rejected MISTRAL_API_KEY (HTTP "
            f"{response.status_code}) -- it's set but not valid. Check for a "
            "typo, or generate a fresh key at "
            "https://console.mistral.ai/api-keys."
        )
    response.raise_for_status()


def _chain_order(model_id: str) -> tuple:
    """Sort key: preferred families first, "-latest" aliases before dated
    snapshots, and within those the larger size ("14b" before "8b").
    """
    family = next(
        (
            rank
            for rank, hints in enumerate(_FAMILY_HINTS)
            if any(hint in model_id for hint in hints)
        ),
        len(_FAMILY_HINTS),
    )
    size = re.search(r"(\d+)b(?:-|$)", model_id)
    return (family, not model_id.endswith("-latest"), -int(size.group(1)) if size else 0)


def _model_candidates(client: httpx.Client) -> list[str]:
    """Ordered chat-model fallback chain derived from the live model list (never
    hardcoded) -- same reasoning as gemini_client._model_candidates: model
    availability and naming drift over time, so react to what the API offers.
    """
    now = time.time()
    if _model_cache["chain"] and now - _model_cache["fetched_at"] < _MODEL_CACHE_TTL:
        return _model_cache["chain"]

    response = client.get("/models", headers=_auth_headers())
    _check_response(response)
    data = response.json().get("data", [])

    ids = [
        m["id"]
        for m in data
        if isinstance(m.get("id"), str)
        and (m.get("capabilities") or {}).get("completion_chat", True)
        and not any(bad in m["id"] for bad in _EXCLUDED_MODEL_HINTS)
    ]
    chain = sorted(dict.fromkeys(ids), key=_chain_order)

    if not chain:
        raise RuntimeError(
            "No usable chat model found via Mistral's live model list. "
            "Check the API key and https://docs.mistral.ai/getting-started/models/"
        )

    _model_cache["chain"] = chain
    _model_cache["fetched_at"] = now
    return chain


def generate(
    prompt: str,
    system_instruction: str | None = None,
    model: str | None = None,
    response_schema: type | None = None,
):
    """Returns response text normally, or a parsed instance of
    response_schema (a Pydantic model class) when given -- mirrors
    gemini_client.generate()'s interface so callers can treat both providers
    the same way.
    """
    with httpx.Client(base_url=_BASE_URL, timeout=_TIMEOUT_SECONDS) as client:
        candidates = [model] if model else _model_candidates(client)

        messages = []
        if system_instruction:
            messages.append({"role": "system", "content": system_instruction})
        messages.append({"role": "user", "content": prompt})

        body: dict = {"messages": messages}
        if response_schema is not None:
            # json_object mode guarantees valid JSON but not a specific shape
            # (Mistral's json_schema mode support/quirks are less proven) --
            # validate against the Pydantic schema ourselves and treat a
            # mismatch as retryable, same pattern as gemini_client's
            # None-.parsed handling.
            body["response_format"] = {"type": "json_object"}

        tried: list[str] = []
        refused = 0
        last_error: Exception | str | None = None
        for model_name in candidates:
            if model_name in _unusable_models:
                continue
            if len(tried) >= _MAX_MODELS_TRIED or refused >= _MAX_REFUSALS:
                break
            tried.append(model_name)
            body["model"] = model_name
            for attempt in range(_RETRIES_PER_MODEL):
                try:
                    resp = client.post(
                        "/chat/completions", json=body, headers=_auth_headers()
                    )
                    if _is_unusable_model(resp):
                        _unusable_models.add(model_name)
                        tried.pop()
                        refused += 1
                        last_error = (
                            f"{model_name} is not available on this plan "
                            f"(HTTP {resp.status_code})"
                        )
                        break  # no wait, no retry: it would be refused again
                    _check_response(resp)
                except httpx.HTTPStatusError as e:
                    status = e.response.status_code
                    last_error = e
                    if status not in _RETRYABLE_STATUS:
                        raise
                    if attempt < _RETRIES_PER_MODEL - 1:
                        time.sleep(_RETRY_WAIT_SECONDS)
                    continue  # exhausted retries on this model, fall through to next one
                except httpx.HTTPError as e:
                    # network-level failure (timeout, connection reset) -- treat as retryable
                    last_error = e
                    if attempt < _RETRIES_PER_MODEL - 1:
                        time.sleep(_RETRY_WAIT_SECONDS)
                    continue

                try:
                    data = resp.json()
                    content = data["choices"][0]["message"]["content"] or ""
                except (ValueError, KeyError, IndexError, TypeError) as e:
                    last_error = RuntimeError(f"Malformed Mistral response: {e}")
                    if attempt < _RETRIES_PER_MODEL - 1:
                        time.sleep(_RETRY_WAIT_SECONDS)
                    continue

                if response_schema is None:
                    return content

                try:
                    return response_schema.model_validate_json(content)
                except Exception as e:
                    last_error = RuntimeError(
                        "Model output didn't match the expected schema "
                        f"(raw response started: {content[:200]!r}): {e}"
                    )
                    if attempt < _RETRIES_PER_MODEL - 1:
                        time.sleep(_RETRY_WAIT_SECONDS)

        raise RuntimeError(
            f"All {len(tried)} Mistral models tried ({', '.join(tried) or 'none'}) "
            f"were unavailable after retries; {len(_unusable_models)} more are not "
            f"allowed on this plan. Last error: {last_error}"
        )
