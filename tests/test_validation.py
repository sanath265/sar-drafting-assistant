"""Adversarial fixtures from the plan (section 15)."""
import pytest

from conftest import DATASET
from sar_assistant.calculations import compute_totals
from sar_assistant.cases import case_evidence, load_case
from sar_assistant.drafting import parse_json_claims, parse_narrative
from sar_assistant.validation import Claim, Validator


@pytest.fixture
def validator():
    case = load_case(DATASET / "cases/dev/DEV-001")
    calcs = compute_totals(case)
    text = {e.source_id: e.text for e in case_evidence(case)}
    text.update({c.calculation_id: c.describe() for c in calcs})
    allowed = set(case.registry) | {c.calculation_id for c in calcs}
    return Validator(case, allowed, text, calcs)


def check(v, text, ids, kind="fact"):
    return v.validate(Claim("C001", "s", text, kind, ids))


def test_supported_claim(validator):
    c = check(validator, "On 6 March 2026, a completed outgoing transfer of USD 7,000.00 to "
              "Equipment seller was recorded.", ["TX003"])
    assert c.status == "supported", c.issues


def test_invented_evidence_id(validator):
    assert check(validator, "A transfer was recorded.", ["TX999"]).status == "unsupported"


def test_citation_to_another_case(validator):
    c = check(validator, "On 6 March 2026 a transfer of USD 7,000.00 was recorded.",
              ["TX003", "DEV-002:TX001"])
    assert c.status == "partially_supported"


def test_wrong_amount_is_contradicted(validator):
    c = check(validator, "Incoming activity totals USD 8,000.00.", ["CALC001", "TX001", "TX002"])
    assert c.status == "contradicted"


def test_correct_total_is_supported(validator):
    c = check(validator, "Completed incoming activity in USD totals USD 7,500.00 across 2 "
              "transaction(s).", ["CALC001", "TX001", "TX002"], "calculation")
    assert c.status == "supported", c.issues


def test_wrong_date_is_contradicted(validator):
    c = check(validator, "On 9 March 2026 an outgoing transfer of USD 7,000.00 was recorded.", ["TX003"])
    assert c.status == "contradicted"


def test_crime_assertion_is_unsupported(validator):
    c = check(validator, "The customer laundered USD 7,500.00.", ["CALC001"])
    assert c.status == "unsupported"


def test_filing_recommendation_is_unsupported(validator):
    assert check(validator, "The bank should file a SAR for TX003.", ["TX003"]).status == "unsupported"


def test_unattributed_note_needs_review(validator):
    c = check(validator, "I have not confirmed the business purpose of the outgoing transfer.", ["NOTE001"])
    assert c.status == "needs_review"


def test_attributed_note_supported(validator):
    c = check(validator, "The investigator noted that the business purpose of the outgoing "
              "transfer was not confirmed and the invoice was requested.", ["NOTE001"])
    assert c.status == "supported", c.issues


def test_uncited_claim(validator):
    assert check(validator, "Funds moved quickly through the account.", []).status == "unsupported"


def test_malformed_structured_output():
    with pytest.raises(ValueError):
        parse_json_claims("Sure! Here is the draft: not json")
    with pytest.raises(ValueError):
        parse_json_claims('{"claims": "oops"}')


def test_json_in_code_fence():
    out = parse_json_claims('```json\n{"claims": [{"text": "A [TX001]", "evidence_ids": ["TX001"]}]}\n```')
    assert out[0]["text"] == "A" and out[0]["evidence_ids"] == ["TX001"]


def test_narrative_keeps_quoted_sentences_together():
    claims = parse_narrative('The investigator noted: "One. Two." [NOTE001] Next fact here [TX001].')
    assert len(claims) == 2 and claims[0]["evidence_ids"] == ["NOTE001"]


def test_rate_limit_is_retried(monkeypatch):
    from sar_assistant import llm
    from sar_assistant.config import get_settings
    calls = []

    def flaky(*args):
        calls.append(1)
        if len(calls) < 3:
            raise llm.LLMError("429", status=429, retry_after=0.0)
        return "ok"

    monkeypatch.setattr(llm, "_complete_once", flaky)
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    assert llm.complete(get_settings(), "s", "u") == "ok" and len(calls) == 3


def test_non_retryable_error_raises(monkeypatch):
    from sar_assistant import llm
    from sar_assistant.config import get_settings

    def bad(*args):
        raise llm.LLMError("401", status=401)

    monkeypatch.setattr(llm, "_complete_once", bad)
    with pytest.raises(llm.LLMError):
        llm.complete(get_settings(), "s", "u")


def test_fullwidth_brackets_and_abbreviations():
    claims = parse_narrative("A payment went out 【TX001】【NOTE001】.  "
                             "East Studio vs. West Studio remains open [NOTE001, NOTE002].")
    assert len(claims) == 2
    assert claims[0]["evidence_ids"] == ["TX001", "NOTE001"]
    assert claims[1]["evidence_ids"] == ["NOTE001", "NOTE002"]


def test_free_text_open_questions_are_typed():
    claims = parse_narrative("It remains unclear who received the funds [TX002]. "
                             "The two notes give conflicting beneficiaries [NOTE001, NOTE002]. "
                             "A credit posted on 5 March [TX001].")
    assert [c["claim_type"] for c in claims] == ["gap", "contradiction", "fact"]
