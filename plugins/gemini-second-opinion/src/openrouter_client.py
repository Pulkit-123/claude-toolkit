import os
import time
from datetime import datetime, timezone

import httpx

# FREE MODELS ONLY. Every request goes through _require_free(), so this client
# can't be made to spend credits, by the model list or by a caller.
#
# Free-model limits are 20 requests a minute and 50 a day, and failed requests
# count. So: no same-model retries, and at most _MAX_MODELS_TRIED per call.
_FREE_SUFFIX = ":free"
_MODEL_CACHE_TTL = 3600
_MAX_MODELS_TRIED = 2
_BASE_URL = "https://openrouter.ai/api/v1"
_TIMEOUT_SECONDS = 120.0
_MAX_OUTPUT_TOKENS = 8192  # reasoning models spend part of this before answering

# What to try first among whatever free models are listed; the rest follow.
_PREFERRED_HINTS = ("nemotron-3-ultra", "-super", "nemotron", "gemma-4-31b", "gemma")
_EXCLUDED_MODEL_HINTS = ("guard", "safety", "embed", "toolcall", "code")

_api_key: str | None = None
_model_cache: dict = {"chain": None, "fetched_at": 0}
_unusable_models: set[str] = set()


class MissingApiKeyError(RuntimeError):
    """OPENROUTER_API_KEY isn't set. A config problem with a specific fix, so
    callers surface the message as-is. Mirrors the other clients.
    """


class InvalidApiKeyError(RuntimeError):
    """The API rejected OPENROUTER_API_KEY -- set but wrong."""


class QuotaExhaustedError(RuntimeError):
    """The account's free-model limit (or balance) blocks any model."""


def is_configured() -> bool:
    return bool(os.environ.get("OPENROUTER_API_KEY", "").strip())


def _get_api_key() -> str:
    global _api_key
    if _api_key is None:
        key = os.environ.get("OPENROUTER_API_KEY", "").strip()
        if not key:
            raise MissingApiKeyError(
                "OpenRouter skipped: OPENROUTER_API_KEY is not set. Get a free "
                "key at https://openrouter.ai/settings/keys (only free models "
                "are used), then set it as OPENROUTER_API_KEY (via this plugin's "
                "install-time prompt, or a .env file in the project root if "
                "running this standalone)."
            )
        if any(c.isspace() for c in key):
            # Caught here because httpx would echo the header value in its error.
            raise InvalidApiKeyError(
                "OPENROUTER_API_KEY contains spaces or line breaks -- set it again."
            )
        _api_key = key
    return _api_key


def _auth_headers() -> dict:
    return {"Authorization": f"Bearer {_get_api_key()}"}


def _require_free(model_id: str) -> None:
    if not model_id.endswith(_FREE_SUFFIX):
        raise ValueError(
            f"Refusing to call {model_id!r}: only OpenRouter models ending in "
            f"'{_FREE_SUFFIX}' are allowed, so nothing can be charged."
        )


def _usable(model: dict, today: str) -> bool:
    model_id = model.get("id")
    if not isinstance(model_id, str) or not model_id.endswith(_FREE_SUFFIX):
        return False
    if model_id.startswith("~") or any(h in model_id for h in _EXCLUDED_MODEL_HINTS):
        return False
    outputs = (model.get("architecture") or {}).get("output_modalities")
    if outputs and "text" not in outputs:
        return False
    expires = model.get("expiration_date")  # "YYYY-MM-DD" or null
    return not expires or str(expires)[:10] > today


def _model_candidates(client: httpx.Client) -> list[str]:
    now = time.time()
    if _model_cache["chain"] and now - _model_cache["fetched_at"] < _MODEL_CACHE_TTL:
        return _model_cache["chain"]

    response = client.get("/models", headers=_auth_headers())
    if response.status_code == 401:
        raise _invalid_key()
    if response.status_code >= 400:
        raise RuntimeError(f"OpenRouter model list failed (HTTP {response.status_code}).")

    today = datetime.now(timezone.utc).date().isoformat()
    ids = [m["id"] for m in response.json().get("data", []) if _usable(m, today)]
    rank = lambda i: next(
        (n for n, hint in enumerate(_PREFERRED_HINTS) if hint in i),
        len(_PREFERRED_HINTS),
    )
    chain = sorted(ids, key=lambda i: (rank(i), i))
    if not chain:
        raise RuntimeError(
            "OpenRouter lists no usable free model right now. See "
            "https://openrouter.ai/collections/free-models"
        )

    _model_cache["chain"] = chain
    _model_cache["fetched_at"] = now
    return chain


def _invalid_key() -> InvalidApiKeyError:
    return InvalidApiKeyError(
        "OpenRouter rejected OPENROUTER_API_KEY (HTTP 401) -- it's set but not "
        "valid. Check for a typo, or create a fresh key at "
        "https://openrouter.ai/settings/keys."
    )


def _error_of(response: httpx.Response) -> tuple[int | None, str]:
    """(code, message) if the response is an error, else (None, ""). Errors can
    arrive with HTTP 200, at the top level or on the first choice.
    """
    try:
        payload = response.json()
        error = payload.get("error")
        if not error and payload.get("choices"):
            error = payload["choices"][0].get("error")
    except (ValueError, AttributeError, IndexError, TypeError, KeyError):
        error = None
    if response.status_code >= 400:
        message = error.get("message") if isinstance(error, dict) else error
        return response.status_code, str(message or response.text)[:200]
    if error:
        if isinstance(error, dict):
            raw_code = error.get("code")
            code = int(raw_code) if str(raw_code).isdigit() else 502
            message = error.get("message") or error
        else:
            code, message = 502, error
        return code, str(message)[:200]
    return None, ""


def _check_account_wide(response: httpx.Response, code: int, message: str) -> None:
    """Raise for failures that another model can't get around."""
    if code == 401:
        raise _invalid_key()
    if code == 402:
        raise QuotaExhaustedError(
            f"OpenRouter returned 402 (negative credit balance): {message}"
        )
    if code == 429 and (
        "free-models-per" in message
        or response.headers.get("x-ratelimit-remaining") == "0"
    ):
        raise QuotaExhaustedError(
            "OpenRouter free-model limit reached, not retrying (20 requests a "
            f"minute, 50 a day): {message}"
        )
    if code == 403:
        raise RuntimeError(f"OpenRouter blocked the request (HTTP 403): {message}")


def _extract_content(response: httpx.Response) -> str | None:
    try:
        return response.json()["choices"][0]["message"].get("content")
    except (ValueError, KeyError, IndexError, TypeError, AttributeError):
        return None


def generate(
    prompt: str,
    system_instruction: str | None = None,
    model: str | None = None,
    response_schema: type | None = None,
):
    """Returns response text normally, or a parsed instance of response_schema
    (a Pydantic model class) when given -- same interface as the other clients.
    """
    if model:
        _require_free(model)
    _get_api_key()
    with httpx.Client(base_url=_BASE_URL, timeout=_TIMEOUT_SECONDS) as client:
        if model:
            models_to_try = [model]
        else:
            models_to_try = [
                m for m in _model_candidates(client) if m not in _unusable_models
            ][:_MAX_MODELS_TRIED]

        messages = []
        if system_instruction:
            messages.append({"role": "system", "content": system_instruction})
        messages.append({"role": "user", "content": prompt})

        body: dict = {"messages": messages, "max_tokens": _MAX_OUTPUT_TOKENS}
        if response_schema is not None:
            body["response_format"] = {"type": "json_object"}

        last_error: Exception | str = "no candidate models left"
        for model_name in models_to_try:
            _require_free(model_name)
            body["model"] = model_name
            try:
                resp = client.post("/chat/completions", json=body, headers=_auth_headers())
            except httpx.HTTPError as e:
                last_error = f"network error: {type(e).__name__}"
                continue

            code, message = _error_of(resp)
            if code is not None:
                _check_account_wide(resp, code, message)
                if code == 404:
                    _unusable_models.add(model_name)
                last_error = f"HTTP {code}: {message}"
                continue

            content = _extract_content(resp)
            if not content:
                last_error = f"{model_name} returned an empty answer"
                continue
            if response_schema is None:
                return content
            try:
                return response_schema.model_validate_json(content)
            except Exception as e:
                last_error = f"output didn't match the expected schema: {e}"

        hint = (
            " If this mentions a data policy, check which free-model providers your "
            "account allows at https://openrouter.ai/settings/privacy."
            if "data policy" in str(last_error).lower()
            else ""
        )
        raise RuntimeError(
            f"OpenRouter free models tried ({', '.join(models_to_try) or 'none'}) did "
            f"not answer. Last error: {last_error}{hint}"
        )
