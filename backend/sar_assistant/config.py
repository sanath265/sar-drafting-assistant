"""Runtime settings read from environment variables (and an optional .env file)."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[2]

DEFAULT_MODELS = {
    "anthropic": "claude-haiku-5-5",
    "openai": "gpt-4.1-mini",
    "gemini": "gemini-2.5-flash",
    "ollama": "llama3.2:3b",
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
    load_dotenv(REPO_ROOT / ".env", override=True)
    provider = os.getenv("LLM_PROVIDER", "").strip().lower()
    key_var = {
        "anthropic": "ANTHROPIC_API_KEY",
        "openai": "OPENAI_API_KEY",
        "gemini": "GEMINI_API_KEY",
    }.get(provider, "")
    return Settings(
        dataset_dir=Path(os.getenv(
            "SAR_DATASET_DIR", REPO_ROOT / "data/synthetic/v0.1/dataset")),
        index_dir=Path(os.getenv("SAR_INDEX_DIR", REPO_ROOT / ".chroma")),
        collection=os.getenv("SAR_COLLECTION", "sar_case_evidence_v1"),
        top_k=int(os.getenv("SAR_TOP_K", "6")),
        llm_provider=provider,
        llm_model=os.getenv("LLM_MODEL", "").strip() or DEFAULT_MODELS.get(provider, ""),
        llm_api_key=os.getenv(key_var, "").strip() if key_var else "",
        llm_base_url=os.getenv("LLM_BASE_URL", "").strip(),
        llm_timeout=float(os.getenv("LLM_TIMEOUT_SECONDS", "60")),
    )
