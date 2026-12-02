import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

DATASET = Path(__file__).resolve().parents[1] / "data/synthetic/v0.1/dataset"


@pytest.fixture(scope="session")
def index_dir(tmp_path_factory):
    """Build a throwaway Chroma index once per test session."""
    path = tmp_path_factory.mktemp("chroma")
    os.environ["SAR_INDEX_DIR"] = str(path)
    from sar_assistant.index import build_index
    build_index()
    return path


@pytest.fixture
def mock_llm(monkeypatch, index_dir):
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    monkeypatch.delenv("MOCK_LLM_FAULTS", raising=False)
    yield


@pytest.fixture
def drafts_dir(monkeypatch, tmp_path):
    from sar_assistant import review
    monkeypatch.setattr(review, "DRAFTS_DIR", tmp_path / "drafts")
    return tmp_path / "drafts"
