"""Deterministic totals must reproduce every gold aggregate in the dev set."""
import json
from pathlib import Path

import pytest

from sar_assistant.calculations import compute_totals
from sar_assistant.cases import case_evidence, list_case_dirs, load_case

DATASET = Path(__file__).resolve().parents[1] / "data/synthetic/v0.1/dataset"
CASE_DIRS = list_case_dirs(DATASET)


def test_development_case_ids_match_manifest():
    manifest = json.loads((DATASET / "manifest.json").read_text())
    expected = [f"DEV-{number:03d}" for number in range(1, 34)]
    assert manifest["case_count"] == len(expected)
    assert sorted(case["case_id"] for case in manifest["cases"]) == expected
    assert [case_dir.name for case_dir in CASE_DIRS] == expected


@pytest.mark.parametrize("case_dir", CASE_DIRS, ids=lambda p: p.name)
def test_totals_match_gold(case_dir):
    gold = json.loads((DATASET / "gold/dev" / f"{case_dir.name}.json").read_text())
    got = [c.as_dict() for c in compute_totals(load_case(case_dir))]
    expected = [{k: a[k] for k in ("calculation_id", "currency", "direction", "count",
                                   "amount", "transaction_ids")}
                for a in gold["expected_aggregates"]]
    assert [{k: g[k] for k in expected[0]} for g in got] == expected if expected else got == []


@pytest.mark.parametrize("case_dir", CASE_DIRS, ids=lambda p: p.name)
def test_every_registry_id_becomes_evidence(case_dir):
    case = load_case(case_dir)
    assert {e.source_id for e in case_evidence(case)} == set(case.registry)
