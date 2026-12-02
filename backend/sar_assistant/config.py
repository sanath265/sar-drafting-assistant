"""Runtime settings read from environment variables (and an optional .env file)."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import dotenv_values

REPO_ROOT = Path(__file__).resolve().parents[2]

DEFAULT_MODELS = {
    "anthropic": "claude-haiku-5-5",
    "openai": "gpt-4.1-mini",
    "groq": "llama-3.3-70b-versatile",
    "gemini": "gemini-2.5-flash",
    "ollama": "llama3.2:3b",
    "mock": "offline-extractive-v1",
}


@dataclass(frozen=True)
class Settings:
    dataset_dir: Path
    index_dir: Path
    collection: str
    top_k: int
    llm_provider: str
    llm_model: str
    llm_api_key: str
    llm_base_url: str
    llm_timeout: float


def get_settings() -> Settings:
    # Re-read .env on each call so a newly added key works without a restart.
    # A non-empty shell environment variable wins over the .env value.
    file_values = dotenv_values(REPO_ROOT / ".env") if (REPO_ROOT / ".env").exists() else {}

    def env(name: str, default: str = "") -> str:
        return (os.environ.get(name) or file_values.get(name) or default).strip()

    provider = env("LLM_PROVIDER").lower()
    key_var = {
        "anthropic": "ANTHROPIC_API_KEY",
        "openai": "OPENAI_API_KEY",
        "gemini": "GEMINI_API_KEY",
        "groq": "GROQ_API_KEY",
    }.get(provider, "")
    return Settings(
        dataset_dir=Path(env("SAR_DATASET_DIR", str(REPO_ROOT / "data/synthetic/v0.1/dataset"))),
        index_dir=Path(env("SAR_INDEX_DIR", str(REPO_ROOT / ".chroma"))),
        collection=env("SAR_COLLECTION", "sar_case_evidence_v1"),
        top_k=int(env("SAR_TOP_K", "6")),
        llm_provider=provider,
        llm_model=env("LLM_MODEL") or DEFAULT_MODELS.get(provider, ""),
        llm_api_key=env(key_var) if key_var else "",
        llm_base_url=env("LLM_BASE_URL"),
        llm_timeout=float(env("LLM_TIMEOUT_SECONDS", "60")),
    )
