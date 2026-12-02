"""Check the configured LLM: one tiny request, without printing the key.

For OpenAI-compatible providers (groq, openai, ollama) it also lists the
available model IDs, which helps when choosing LLM_MODEL.
"""
import httpx

import _path  # noqa: F401
from sar_assistant.config import get_settings
from sar_assistant.llm import LLMError, complete, is_configured

if __name__ == "__main__":
    s = get_settings()
    if not is_configured(s):
        raise SystemExit("Not configured: set LLM_PROVIDER and the matching API key in .env.")
    print(f"Provider: {s.llm_provider}  model: {s.llm_model}  key set: {bool(s.llm_api_key)}")
    if s.llm_provider in ("groq", "openai", "ollama"):
        base = s.llm_base_url or {"groq": "https://api.groq.com/openai/v1",
                                  "openai": "https://api.openai.com/v1",
                                  "ollama": "http://127.0.0.1:11434/v1"}[s.llm_provider]
        try:
            r = httpx.get(base.rstrip("/") + "/models", timeout=20,
                          headers={"Authorization": f"Bearer {s.llm_api_key}"} if s.llm_api_key else {})
            r.raise_for_status()
            ids = sorted(m["id"] for m in r.json().get("data", []))
            print("Available models:", ", ".join(ids))
            if s.llm_model not in ids:
                print(f"WARNING: {s.llm_model} is not in the list; set LLM_MODEL in .env.")
        except httpx.HTTPError as exc:
            print(f"Could not list models: {exc.__class__.__name__}")
    try:
        reply = complete(s, "Reply with exactly: OK", "Say OK.", max_tokens=300)
        print("Test call reply:", reply)
    except LLMError as exc:
        raise SystemExit(f"Test call failed: {exc}")
