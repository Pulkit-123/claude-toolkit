import os
import time

import httpx

_MODEL_CACHE_TTL = 3600
_RETRIES_PER_MODEL = 2  # quick retry on the same model before falling back
_RETRY_WAIT_SECONDS = 2
_MAX_MODELS_TRIED = 4  # bound the cascade so a long model list can't stall a call
_RETRYABLE_STATUS = {429, 500, 502, 503, 504}
_BASE_URL = "https://api.groq.com/openai/v1"
_TIMEOUT_SECONDS = 60.0

# Prefer small/fast models first -- per Groq's own published limits these
# also carry the most generous free-tier daily request caps (e.g. Llama 3.1
# 8B Instant: 14,400 req/day vs ~1,000/day for larger models), same
# reasoning as gemini_client's flash-tier and mistral_client's small-model
# preference.
_SMALL_MODEL_HINTS = ("8b", "instant")
_EXCLUDED_MODEL_HINTS = ("whisper", "guard", "tts", "prompt-guard")

_api_key: str | None = None
_model_cache: dict = {"chain": None, "fetched_at": 0}


class MissingApiKeyError(RuntimeError):
    """GROQ_API_KEY isn't set. Distinct from a retryable/infra failure --
    callers should surface this message as-is instead of wrapping it in
    generic "infra is flaky, not a config problem" framing, since it is
    exactly a config problem with a specific fix. Mirrors
    gemini_client.MissingApiKeyError / mistral_client.MissingApiKeyError.
    """


class InvalidApiKeyError(RuntimeError):
    """The API rejected GROQ_API_KEY (401/403) -- a set-but-wrong key.
    Distinct from MissingApiKeyError (not set at all) and from a retryable
    infra failure: retrying across the model/fallback cascade wastes time on
    a key that will keep being rejected regardless of which model is tried.
    """


def is_configured() -> bool:
    return bool(os.environ.get("GROQ_API_KEY"))


def _get_api_key() -> str:
    global _api_key
    if _api_key is None:
        key = os.environ.get("GROQ_API_KEY")
        if not key:
            raise MissingApiKeyError(
                "GROQ_API_KEY is not set. Get a free key: go to "
                "https://console.groq.com/keys, sign in, create a key, then "
                "set it as GROQ_API_KEY (via this plugin's install-time "
                "prompt, or a .env file in the project root if running this "
                "standalone). No credit card needed for the free tier."
            )
        _api_key = key
    return _api_key


def _auth_headers() -> dict:
    return {"Authorization": f"Bearer {_get_api_key()}"}


def _check_response(response: httpx.Response) -> None:
    if response.status_code in (401, 403):
        raise InvalidApiKeyError(
            "Groq rejected GROQ_API_KEY (HTTP "
            f"{response.status_code}) -- it's set but not valid. Check for a "
            "typo, or generate a fresh key at https://console.groq.com/keys."
        )
    response.raise_for_status()


def _model_candidates(client: httpx.Client) -> list[str]:
    """Ordered chat-model fallback chain, small/free-tier-friendly first, all
    derived from the live model list (never hardcoded) -- same reasoning as
    gemini_client._model_candidates: model availability and naming drift
    over time, so react to what the API actually offers.
    """
    now = time.time()
    if _model_cache["chain"] and now - _model_cache["fetched_at"] < _MODEL_CACHE_TTL:
        return _model_cache["chain"]

    response = client.get("/models", headers=_auth_headers())
    _check_response(response)
    data = response.json().get("data", [])

    ids = [m["id"] for m in data if isinstance(m.get("id"), str)]
    ids = [i for i in ids if not any(bad in i for bad in _EXCLUDED_MODEL_HINTS)]

    small = [i for i in ids if any(hint in i for hint in _SMALL_MODEL_HINTS)]
    rest = [i for i in ids if i not in small]
    chain = small + rest

    if not chain:
        raise RuntimeError(
            "No usable chat model found via Groq's live model list. Check "
            "the API key and https://console.groq.com/docs/models"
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
    gemini_client.generate()'s interface so callers can treat every provider
    the same way.
    """
    with httpx.Client(base_url=_BASE_URL, timeout=_TIMEOUT_SECONDS) as client:
        models_to_try = [model] if model else _model_candidates(client)[:_MAX_MODELS_TRIED]

        messages = []
        if system_instruction:
            messages.append({"role": "system", "content": system_instruction})
        messages.append({"role": "user", "content": prompt})

        body: dict = {"messages": messages}
        if response_schema is not None:
            # json_object mode guarantees valid JSON but not a specific shape
            # -- validate against the Pydantic schema ourselves and treat a
            # mismatch as retryable, same pattern as the other two clients.
            body["response_format"] = {"type": "json_object"}

        last_error: Exception | None = None
        for model_name in models_to_try:
            body["model"] = model_name
            for attempt in range(_RETRIES_PER_MODEL):
                try:
                    resp = client.post(
                        "/chat/completions", json=body, headers=_auth_headers()
                    )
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
                    last_error = RuntimeError(f"Malformed Groq response: {e}")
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
            f"All {len(models_to_try)} Groq models ({', '.join(models_to_try)}) "
            f"were unavailable after retries. Last error: {last_error}"
        )
