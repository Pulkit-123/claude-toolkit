import os
import time

import httpx

_MODEL_CACHE_TTL = 3600
_RETRIES_PER_MODEL = 2  # quick retry on the same model before falling back
_RETRY_WAIT_SECONDS = 2
_MAX_MODELS_TRIED = 3
_RETRYABLE_STATUS = {408, 429, 500, 502, 503, 504}
_BASE_URL = "https://api.cloudflare.com/client/v4/accounts/{account_id}/ai"
_TIMEOUT_SECONDS = 120.0
# Set explicitly: some Workers AI models default to 256 output tokens, and
# reasoning models spend part of this budget before answering.
_MAX_OUTPUT_TOKENS = 8192

# Workers AI error codes (developers.cloudflare.com/workers-ai/platform/errors/)
_DAILY_ALLOCATION_CODE = 3036
_MODEL_REFUSED_CODES = {5035, 5016, 5018, 3041}  # paid plan / terms / private

# Model families wanted, best first. Chosen to differ from what the other
# reviewers already run (so no gpt-oss, qwen, or Mistral here) and to be usable
# on the free Workers plan. Matched against the live model list.
_PREFERRED_FAMILIES = ("glm-4", "llama-3.3-70b", "gemma-4", "llama-4")
# Used only if the model list can't be read or matches nothing: the list
# endpoint's response fields aren't documented, so don't depend on it alone.
# Checked against Cloudflare's docs 2026-12-07.
_FALLBACK_MODELS = [
    "@cf/zai-org/glm-4.7-flash",
    "@cf/meta/llama-3.3-70b-instruct-fp8-fast",
    "@cf/google/gemma-4-26b-a4b-it",
]

_credentials: tuple[str, str] | None = None
_model_cache: dict = {"chain": None, "fetched_at": 0}
_unusable_models: set[str] = set()

_SETUP_HELP = (
    "In the Cloudflare dashboard open Workers AI, choose 'Use REST API', create a "
    "Workers AI API token and copy your Account ID (free plan: 10,000 neurons a "
    "day), then set CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN (via this "
    "plugin's install-time prompt, or a .env file in the project root if running "
    "this standalone)."
)


class MissingApiKeyError(RuntimeError):
    """CLOUDFLARE_ACCOUNT_ID or CLOUDFLARE_API_TOKEN isn't set. A config
    problem with a specific fix, so callers surface the message as-is.
    """


class InvalidApiKeyError(RuntimeError):
    """The API rejected the token / account ID -- set but wrong."""


class QuotaExhaustedError(RuntimeError):
    """The free daily allocation is used up. Retrying can't help until reset."""


def is_configured() -> bool:
    return all(
        os.environ.get(name, "").strip()
        for name in ("CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_API_TOKEN")
    )


def _get_credentials() -> tuple[str, str]:
    global _credentials
    if _credentials is None:
        account_id = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "").strip()
        token = os.environ.get("CLOUDFLARE_API_TOKEN", "").strip()
        missing = [
            name
            for name, value in (
                ("CLOUDFLARE_ACCOUNT_ID", account_id),
                ("CLOUDFLARE_API_TOKEN", token),
            )
            if not value
        ]
        if missing:
            raise MissingApiKeyError(
                f"Cloudflare skipped: {' and '.join(missing)} not set. {_SETUP_HELP}"
            )
        # The account ID goes into the URL and the token into a header; reject
        # a bad paste here rather than let httpx echo it back in an error.
        if not account_id.isalnum():
            raise InvalidApiKeyError(
                "CLOUDFLARE_ACCOUNT_ID should be letters and digits only (not a "
                "URL or email address) -- set it again."
            )
        if any(c.isspace() for c in token):
            raise InvalidApiKeyError(
                "CLOUDFLARE_API_TOKEN contains spaces or line breaks -- set it again."
            )
        _credentials = (account_id, token)
    return _credentials


def _auth_headers() -> dict:
    return {"Authorization": f"Bearer {_get_credentials()[1]}"}


def _error_codes(response: httpx.Response) -> set[int]:
    try:
        payload = response.json()
        errors = payload.get("errors") or [payload.get("error") or payload]
        return {int(e["code"]) for e in errors if str(e.get("code", "")).isdigit()}
    except (ValueError, AttributeError, TypeError, KeyError):
        return set()


def _error_text(response: httpx.Response) -> str:
    # Built by hand, with the account ID masked: httpx's own message includes the
    # URL, and Cloudflare's routing errors can quote the path too.
    text = response.text.replace(_get_credentials()[0], "<account>")
    return f"HTTP {response.status_code}: {text[:200]}"


def _invalid_credentials(response: httpx.Response) -> InvalidApiKeyError:
    return InvalidApiKeyError(
        f"Cloudflare rejected the request (HTTP {response.status_code}). Check "
        "that CLOUDFLARE_API_TOKEN is a Workers AI token and that "
        "CLOUDFLARE_ACCOUNT_ID is the account it belongs to."
    )


def _model_candidates(client: httpx.Client) -> list[str]:
    now = time.time()
    if _model_cache["chain"] and now - _model_cache["fetched_at"] < _MODEL_CACHE_TTL:
        return _model_cache["chain"]

    names: list[str] = []
    try:
        response = client.get(
            "/models/search",
            params={"task": "Text Generation", "per_page": 100},
            headers=_auth_headers(),
        )
        if response.status_code == 401:
            raise _invalid_credentials(response)
        if response.status_code < 400:
            names = [
                m["name"]
                for m in response.json().get("result", [])
                if isinstance(m, dict) and isinstance(m.get("name"), str)
            ]
    except (httpx.HTTPError, ValueError, AttributeError, TypeError):
        pass  # fall back below

    chain = []
    for family in _PREFERRED_FAMILIES:
        matches = [
            n
            for n in names
            if family in n and not any(bad in n for bad in ("lora", "guard", "vision"))
        ]
        chain += sorted(matches, reverse=True)  # newer version numbers first
    if not chain:
        return list(_FALLBACK_MODELS)  # not cached, so the list is tried again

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
    account_id, _ = _get_credentials()
    base_url = _BASE_URL.format(account_id=account_id)
    with httpx.Client(base_url=base_url, timeout=_TIMEOUT_SECONDS) as client:
        candidates = [model] if model else _model_candidates(client)

        messages = []
        if system_instruction:
            messages.append({"role": "system", "content": system_instruction})
        messages.append({"role": "user", "content": prompt})

        body: dict = {"messages": messages, "max_tokens": _MAX_OUTPUT_TOKENS}
        if response_schema is not None:
            body["response_format"] = {"type": "json_object"}

        tried: list[str] = []
        last_error: Exception | str = "no candidate models left"
        for model_name in candidates:
            if model_name in _unusable_models:
                continue
            if len(tried) >= _MAX_MODELS_TRIED:
                break
            body["model"] = model_name
            for attempt in range(_RETRIES_PER_MODEL):
                try:
                    resp = client.post(
                        "/v1/chat/completions", json=body, headers=_auth_headers()
                    )
                except httpx.HTTPError as e:
                    last_error = f"network error: {type(e).__name__}"
                else:
                    status = resp.status_code
                    if status >= 400:
                        codes = _error_codes(resp)
                        last_error = _error_text(resp)
                        if codes & _MODEL_REFUSED_CODES or status in (404, 410):
                            _unusable_models.add(model_name)
                            break
                        if status in (401, 403):
                            raise _invalid_credentials(resp)
                        if _DAILY_ALLOCATION_CODE in codes:
                            raise QuotaExhaustedError(
                                "Cloudflare Workers AI free daily allocation "
                                "(10,000 neurons) is used up; it resets at 00:00 UTC."
                            )
                        if status not in _RETRYABLE_STATUS:
                            break  # e.g. prompt too long for this model
                    else:
                        content = _extract_content(resp)
                        if not content:
                            last_error = f"{model_name} returned an empty answer"
                            break
                        if response_schema is None:
                            return content
                        try:
                            return response_schema.model_validate_json(content)
                        except Exception as e:
                            last_error = f"output didn't match the expected schema: {e}"
                if attempt < _RETRIES_PER_MODEL - 1:
                    time.sleep(_RETRY_WAIT_SECONDS)
            # A model the account may not use at all doesn't use up a slot.
            if model_name not in _unusable_models:
                tried.append(model_name)

        raise RuntimeError(
            f"Cloudflare models tried ({', '.join(tried) or 'none usable'}) did not "
            f"answer. Last error: {last_error}"
        )
