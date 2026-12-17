"""End-to-end with the offline mock LLM: generate, validate, repair, review, export."""
import pytest

from sar_assistant import export, review
from sar_assistant.drafting import generate_draft
from sar_assistant.llm import LLMError


def test_b0_needs_no_llm(monkeypatch, index_dir):
    monkeypatch.setenv("LLM_PROVIDER", "")
    d = generate_draft("DEV-001", "B0")
    assert d.llm_calls == 0 and d.claims and d.status_counts["unsupported"] == 0


def test_llm_systems_refuse_without_provider(monkeypatch, index_dir):
    monkeypatch.setenv("LLM_PROVIDER", "")
    import sar_assistant.config as config
    monkeypatch.setattr(config, "dotenv_values", lambda *_: {})
    with pytest.raises(LLMError):
        generate_draft("DEV-001", "P")


@pytest.mark.parametrize("system", ["B1", "B2", "P"])
def test_systems_run_with_mock(mock_llm, system):
    d = generate_draft("DEV-027", system)
    assert d.claims and not d.errors
    assert all(i in d.packet_ids for c in d.claims for i in c.evidence_ids)


def test_pipeline_repairs_injected_faults(mock_llm, monkeypatch):
    monkeypatch.setenv("MOCK_LLM_FAULTS", "1")
    d = generate_draft("DEV-001", "P")
    pre = {c.status for c in d.pre_repair_claims}
    assert {"unsupported", "contradicted"} <= pre
    assert d.repaired and d.llm_calls == 2
    assert all(c.status == "supported" for c in d.claims)
    assert not any("launder" in c.text for c in d.claims)


def test_malformed_output_falls_back_to_template(mock_llm, monkeypatch):
    import sar_assistant.drafting as drafting
    monkeypatch.setattr(drafting, "complete", lambda *a, **k: "not json at all")
    d = generate_draft("DEV-001", "P")
    assert d.fallback and d.llm_calls == 2 and d.claims


def test_pipeline_keeps_gap_notes_in_long_case(mock_llm):
    d = generate_draft("DEV-023", "P")
    assert "NOTE003" in d.packet_ids
    assert d.omitted_evidence  # some distractor notes were left out, and recorded


def test_review_versioning_and_stale_decisions(mock_llm, drafts_dir):
    d = review.save(generate_draft("DEV-001", "P"))
    target = d.claims[2].claim_id
    v2 = review.apply_review(d.case_id, d.draft_id, 1, [{"claim_id": target, "decision": "accepted"}])
    assert v2.version == 2 and next(c for c in v2.claims if c.claim_id == target).review == "accepted"
    v3 = review.apply_review(d.case_id, d.draft_id, 2,
                             [{"claim_id": target, "text": "The customer laundered funds."}])
    edited = next(c for c in v3.claims if c.claim_id == target)
    assert edited.review == "edited" and edited.status == "unsupported"
    assert review.list_versions(d.case_id, d.draft_id) == [1, 2, 3]
    assert review.load(d.case_id, d.draft_id, 2).claims[2].text != edited.text  # history kept
    with pytest.raises(review.ReviewError):
        review.apply_review(d.case_id, d.draft_id, 2, [])  # stale base version


def test_export_keeps_label_and_flags(mock_llm, drafts_dir):
    d = review.save(generate_draft("DEV-021", "P"))
    md = export.to_markdown(d)
    assert md.count("Human-review draft") >= 2
    assert "## Evidence appendix" in md and "TX002" in md
    assert export.to_json(d)["label"].startswith("Human-review draft")


@pytest.mark.parametrize("system", ["B0", "B1", "B2", "P"])
def test_bank_narrative_paragraphs_use_case_evidence(mock_llm, system):
    draft = generate_draft("DEV-031", system)
    paragraphs = draft.as_dict(include_narrative=True)["narrative_paragraphs"]
    assert len(paragraphs) >= 2
    assert all(source in draft.packet_ids for claim in draft.claims for source in claim.evidence_ids)
    if system in ("B0", "P"):
        observation = next(claim for claim in draft.claims if "OBS001" in claim.evidence_ids)
        assert {"OBS001", "PROFILE001", "TX001", "TX002", "TX003"} <= set(observation.evidence_ids)
        assert observation.status == "supported"
    assert draft.timeline[0]["location"] == "Tacoma, WA"


def test_narrative_uses_current_review_version_and_retains_questions(drafts_dir):
    draft = review.save(generate_draft("DEV-033", "B0"))
    attempt = next(c for c in draft.claims if "did not post" in c.text)
    text = export.to_markdown(draft)
    narrative, questions = text.split("## Narrative", 1)[1].split("## Draft review questions", 1)
    assert attempt.text in narrative
    assert f"- {attempt.text}" not in narrative
    assert "Who" in questions or "identify" in questions
    assert draft.calculations == []
    revised = review.apply_review(draft.case_id, draft.draft_id, 1,
                                  [{"claim_id": attempt.claim_id, "decision": "rejected"}])
    assert all(attempt.claim_id not in p["claim_ids"]
               for p in revised.as_dict(include_narrative=True)["narrative_paragraphs"])
    assert attempt.text in export.to_markdown(review.load(draft.case_id, draft.draft_id, 1))


def test_review_rejects_path_traversal(drafts_dir):
    with pytest.raises(review.ReviewError):
        review.load("..", "x")


def test_compare_with_gold_details(mock_llm):
    from conftest import DATASET
    from sar_assistant.evaluation import compare_with_gold, load_gold
    d = generate_draft("DEV-027", "B0")
    cmp = compare_with_gold(d, load_gold(DATASET, "DEV-027"))
    assert all(f["found"] for f in cmp["required_facts"])
    assert all(t["match"] for t in cmp["totals"])
    assert cmp["conflicts"][0]["found"] and cmp["open_questions"][0]["found"]
    assert not any(f["violated"] for f in cmp["forbidden_statements"])


def test_compare_endpoint_reuses_saved_drafts(mock_llm, drafts_dir):
    from fastapi.testclient import TestClient
    from sar_assistant.web import app
    client = TestClient(app)
    first = client.post("/api/compare", json={"case_id": "DEV-026", "systems": ["B0", "P"]}).json()
    assert [r["source"] for r in first["results"]] == ["generated", "generated"]
    second = client.post("/api/compare", json={"case_id": "DEV-026", "systems": ["B0", "P"]}).json()
    assert [r["source"] for r in second["results"]] == ["reused", "reused"]
    assert first["results"][1]["draft"]["draft_id"] == second["results"][1]["draft"]["draft_id"]
    assert client.post("/api/compare", json={"case_id": "DEV-026", "systems": ["P"]}).status_code == 400
    draft = second["results"][0]["draft"]
    gold = client.get(f"/api/drafts/DEV-026/{draft['draft_id']}/gold").json()
    assert gold["comparison"]["totals"][0]["match"] is True
