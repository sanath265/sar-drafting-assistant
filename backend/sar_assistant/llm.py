"""Minimal provider adapter: one `complete(system, user)` call over HTTPS.

Supported LLM_PROVIDER values: anthropic, openai, groq, gemini, ollama (local) and
mock (offline extractive stand-in for testing; see mock_llm.py).
The API key comes from the environment / .env and is never logged.
"""

import os
import re
import time

import httpx

from .config import Settings

RETRYABLE = {429, 500, 502, 503, 504}


class LLMError(RuntimeError):
    def __init__(self, message: str, status: int = 0, retry_after: float = 0.0):
        super().__init__(message)
        self.status = status
        self.retry_after = retry_after


def _retry_after(response: httpx.Response) -> float:
    header = response.headers.get("retry-after", "")
    try:
        return float(header)
    except ValueError:
        pass
    match = re.search(r"try again in (?:(\d+)m)?([\d.]+)(ms|s)", response.text)
    if match:
        minutes = float(match.group(1) or 0)
        value = float(match.group(2)) / (1000 if match.group(3) == "ms" else 1)
        return minutes * 60 + value
    return 0.0


def is_configured(settings: Settings) -> bool:
    if settings.llm_provider == "mock":
        return True
    if settings.llm_provider == "ollama":
        return bool(settings.llm_model)
    return bool(settings.llm_provider and settings.llm_api_key and settings.llm_model)


def complete(settings: Settings, system: str, user: str, max_tokens: int = 900) -> str:
    """Call the provider, retrying rate limits and transient server errors with backoff.

    LLM_MAX_RETRIES (default 5) bounds the retries; each wait is capped at 60 s.
    """
    retries = int(os.getenv("LLM_MAX_RETRIES", "5"))
    for attempt in range(retries + 1):
        try:
            return _complete_once(settings, system, user, max_tokens)
        except LLMError as exc:
            if exc.status not in RETRYABLE or attempt == retries:
                raise
            time.sleep(min(60.0, max(exc.retry_after, 2.0 * (2 ** attempt))) + 0.5)
    raise LLMError("unreachable")


def _complete_once(settings: Settings, system: str, user: str, max_tokens: int) -> str:
    if not is_configured(settings):
        raise LLMError("LLM is not configured. Set LLM_PROVIDER and the matching API key in .env.")
    provider = settings.llm_provider
    if provider == "mock":
        from .mock_llm import respond
        return respond(system, user)
    try:
        with httpx.Client(timeout=settings.llm_timeout) as client:
            if provider == "anthropic":
                resp = client.post(
                    settings.llm_base_url or "https://api.anthropic.com/v1/messages",
                    headers={"x-api-key": settings.llm_api_key,
                             "anthropic-version": "2023-06-01"},
                    json={"model": settings.llm_model, "max_tokens": max_tokens,
                          "temperature": 0, "system": system,
                          "messages": [{"role": "user", "content": user}]})
                resp.raise_for_status()
                return "".join(b.get("text", "") for b in resp.json()["content"]).strip()

            if provider in ("openai", "groq", "ollama"):
                default = {"openai": "https://api.openai.com/v1",
                           "groq": "https://api.groq.com/openai/v1",
                           "ollama": "http://127.0.0.1:11434/v1"}[provider]
                headers = ({"Authorization": f"Bearer {settings.llm_api_key}"}
                           if settings.llm_api_key else {})
                resp = client.post(
                    (settings.llm_base_url or default).rstrip("/") + "/chat/completions",
                    headers=headers,
                    json={"model": settings.llm_model, "temperature": 0,
                          "max_tokens": max_tokens,
                          "messages": [{"role": "system", "content": system},
                                       {"role": "user", "content": user}]})
                resp.raise_for_status()
                return resp.json()["choices"][0]["message"]["content"].strip()

            if provider == "gemini":
                base = settings.llm_base_url or "https://generativelanguage.googleapis.com/v1beta"
                resp = client.post(
                    f"{base.rstrip('/')}/models/{settings.llm_model}:generateContent",
                    headers={"x-goog-api-key": settings.llm_api_key},
                    json={"systemInstruction": {"parts": [{"text": system}]},
                          "contents": [{"role": "user", "parts": [{"text": user}]}],
                          "generationConfig": {"temperature": 0,
                                               "maxOutputTokens": max_tokens}})
                resp.raise_for_status()
                parts = resp.json()["candidates"][0]["content"]["parts"]
                return "".join(p.get("text", "") for p in parts).strip()
    except httpx.HTTPStatusError as exc:
        body = re.sub(r"org_[A-Za-z0-9]+", "org_[redacted]", exc.response.text[:300])
        raise LLMError(f"{provider} returned HTTP {exc.response.status_code}: {body}",
                       exc.response.status_code, _retry_after(exc.response)) from exc
    except httpx.HTTPError as exc:
        raise LLMError(f"Could not reach {provider}: {exc.__class__.__name__}") from exc
    raise LLMError(f"Unknown LLM_PROVIDER '{provider}'.")
