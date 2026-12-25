import os
import time

import httpx

# A trial key allows 1,000 calls a month (and 20 chat requests a minute), shared
# by everything using that key. So unlike the other clients this one never
# retries a model, stops at once on a rate/quota error, and tries at most
# _MAX_MODELS_TRIED models per call.
_MODEL_CACHE_TTL = 24 * 3600
_MAX_MODELS_TRIED = 2
_CHAT_URL = "https://api.cohere.ai/compatibility/v1/chat/completions"
# The OpenAI-compatibility API documents no model list; the native API does.
_MODELS_URL = "https://api.cohere.com/v1/models"
_TIMEOUT_SECONDS = 120.0

_EXCLUDED_MODEL_HINTS = ("vision", "translate", "embed", "rerank", "transcribe")

_api_key: str | None = None
_model_cache: dict = {"chain": None, "fetched_at": 0}
# Models this key was refused (403/404) -- not worth spending a call on again.
_unusable_models: set[str] = set()


class MissingApiKeyError(RuntimeError):
    """COHERE_API_KEY isn't set. A config problem with a specific fix, so
    callers surface the message as-is. Mirrors the other clients.
    """


class InvalidApiKeyError(RuntimeError):
    """The API rejected COHERE_API_KEY -- set but wrong."""


class QuotaExhaustedError(RuntimeError):
    """Rate limit or monthly trial allowance hit. Retrying only burns calls."""


def is_configured() -> bool:
    return bool(os.environ.get("COHERE_API_KEY", "").strip())


def _get_api_key() -> str:
    global _api_key
    if _api_key is None:
        key = os.environ.get("COHERE_API_KEY", "").strip()
        if not key:
            raise MissingApiKeyError(
                "Cohere skipped: COHERE_API_KEY is not set. Get a free trial key "
                "at https://dashboard.cohere.com/api-keys (1,000 calls a month), "
                "then set it as COHERE_API_KEY (via this plugin's install-time "
                "prompt, or a .env file in the project root if running this "
                "standalone)."
            )
        if any(c.isspace() for c in key):
            # Caught here because httpx would echo the header value in its error.
            raise InvalidApiKeyError(
                "COHERE_API_KEY contains spaces or line breaks -- set it again."
            )
        _api_key = key
    return _api_key


def _auth_headers() -> dict:
    return {"Authorization": f"Bearer {_get_api_key()}"}


def _error_text(response: httpx.Response) -> str:
    return f"HTTP {response.status_code}: {response.text[:200]}"


def _check_key_and_quota(response: httpx.Response) -> None:
    if response.status_code == 401:
        raise InvalidApiKeyError(
            "Cohere rejected COHERE_API_KEY (HTTP 401) -- it's set but not valid. "
            "Check for a typo, or generate a fresh key at "
            "https://dashboard.cohere.com/api-keys."
        )
    if response.status_code in (402, 429):
        raise QuotaExhaustedError(
            "Cohere rate or usage limit hit, not retrying (a trial key allows 20 "
            "chat requests a minute and 1,000 calls a month). "
            f"{_error_text(response)}"
        )


def _rank(model_id: str) -> int:
    if model_id.startswith("command-a-plus"):
        return 0
    if model_id.startswith("command-a-reasoning"):
        return 2
    if model_id.startswith("command-a"):
        return 1
    if model_id.startswith("command-r-plus"):
        return 3
    if model_id.startswith("command-r"):
        return 4
    return 5


def _model_candidates(client: httpx.Client) -> list[str]:
    """Command-family chat models from the live list, strongest first."""
    now = time.time()
    if _model_cache["chain"] and now - _model_cache["fetched_at"] < _MODEL_CACHE_TTL:
        return _model_cache["chain"]

    response = client.get(
        _MODELS_URL,
        params={"endpoint": "chat", "page_size": 1000},
        headers=_auth_headers(),
    )
    _check_key_and_quota(response)
    if response.status_code >= 400:
        raise RuntimeError(f"Cohere model list failed. {_error_text(response)}")

    ids = [
        m["name"]
        for m in response.json().get("models", [])
        if isinstance(m.get("name"), str)
        and m["name"].startswith("command")
        and not m.get("is_deprecated")
        and not any(bad in m["name"] for bad in _EXCLUDED_MODEL_HINTS)
    ]
    chain = sorted(ids, key=lambda i: (_rank(i), i))
    if not chain:
        raise RuntimeError(
            "No usable chat model found via Cohere's live model list. Check "
            "https://docs.cohere.com/docs/models"
        )

    _model_cache["chain"] = chain
    _model_cache["fetched_at"] = now
    return chain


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
    _get_api_key()
    with httpx.Client(timeout=_TIMEOUT_SECONDS) as client:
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

        body: dict = {"messages": messages}
        if response_schema is not None:
            body["response_format"] = {"type": "json_object"}

        last_error: Exception | str = "no candidate models left"
        for model_name in models_to_try:
            body["model"] = model_name
            # Network errors and timeouts propagate: the request may already
            # have counted against the monthly allowance.
            resp = client.post(_CHAT_URL, json=body, headers=_auth_headers())
            _check_key_and_quota(resp)
            if resp.status_code in (403, 404):
                _unusable_models.add(model_name)
                last_error = _error_text(resp)
                continue
            if resp.status_code >= 500:
                last_error = _error_text(resp)
                continue
            if resp.status_code >= 400:
                # A bad request would be just as bad on the next model.
                raise RuntimeError(f"Cohere refused the request. {_error_text(resp)}")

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

        raise RuntimeError(
            f"Cohere models tried ({', '.join(models_to_try) or 'none'}) did not "
            f"answer. Last error: {last_error}"
        )
