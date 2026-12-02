from conftest import DATASET
from sar_assistant.drafting import generate_draft
from sar_assistant.evaluation import load_gold, score_draft, summarize


def test_scoring_against_gold(mock_llm):
    gold = load_gold(DATASET, "DEV-027")
    row = score_draft(generate_draft("DEV-027", "P"), gold)
    assert row["aggregates_correct"] is True
    assert row["conflict_tp"] == 1 and row["gap_tp"] == 1
    summary = summarize([row])
    assert summary["P"]["conflict_detection"]["recall"] == 1.0


def test_unsupported_inference_screen(mock_llm):
    d = generate_draft("DEV-028", "P")
    d.claims[0].text = "Two USD 2,700 credits settled."
    row = score_draft(d, load_gold(DATASET, "DEV-028"))
    assert row["unsupported_inference_hits"] == 1
