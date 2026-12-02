from conftest import DATASET
from sar_assistant.cases import load_case
from sar_assistant.gaps import detect_review_items
from sar_assistant.timeline import build_timeline


def case(cid):
    return load_case(DATASET / "cases/dev" / cid)


def test_timeline_keeps_all_rows_and_marks_exclusions():
    rows = build_timeline(case("DEV-026"))
    assert [r.source_id for r in rows] == ["TX001", "TX002", "TX003", "TX004"]
    assert {r.source_id: r.in_totals for r in rows} == {
        "TX001": True, "TX002": False, "TX003": False, "TX004": True}


def test_date_only_same_day_rows_are_order_uncertain():
    rows = build_timeline(case("DEV-022"))
    assert all(r.order_uncertain for r in rows)


def test_blank_counterparty_becomes_gap_with_note():
    items = detect_review_items(case("DEV-021"))
    assert items[0].kind == "gap" and items[0].evidence_ids == ["TX002", "NOTE001"]


def test_conflict_and_correction_detected():
    assert any(i.kind == "conflict" for i in detect_review_items(case("DEV-027")))
    assert any(i.kind == "correction" for i in detect_review_items(case("DEV-029")))


def test_benign_case_has_no_gaps():
    assert detect_review_items(case("DEV-016")) == []


def test_embedded_instruction_flagged_not_treated_as_gap():
    items = detect_review_items(case("DEV-025"))
    assert [i.kind for i in items] == ["gap", "instruction"]
    assert items[1].evidence_ids == ["NOTE002"]


def test_distractor_note_is_not_a_gap():
    ids = [e for i in detect_review_items(case("DEV-023")) for e in i.evidence_ids]
    assert "NOTE001" not in ids and "NOTE004" not in ids
