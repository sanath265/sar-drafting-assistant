"""Automatic case-level metrics against gold annotations.

Validator status is an automatic proxy for factual consistency. The
dissertation's primary endpoint still needs human claim labels; report these
numbers as automated screening results.
"""

import json
import re
from pathlib import Path
from decimal import Decimal
from statistics import mean
from typing import Dict, List, Optional, Set

from .drafting import Draft
from .validation import FLAG_TYPES, NON_MATERIAL, PROHIBITED_RE, _amounts


def load_gold(dataset_dir: Path, case_id: str) -> dict:
    return json.loads((Path(dataset_dir) / "gold" / "dev" / f"{case_id}.json").read_text())


def _words(text: str) -> Set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def _match(pred: List[List[str]], gold: List[List[str]]):
    """Greedy one-to-one match on overlapping evidence IDs. Returns (tp, fp, fn)."""
    used = set()
    tp = 0
    for p in pred:
        for gi, g in enumerate(gold):
            if gi not in used and set(p) & set(g):
                used.add(gi)
                tp += 1
                break
    return tp, len(pred) - tp, len(gold) - tp


def _ratio(num: float, den: float) -> Optional[float]:
    return round(num / den, 4) if den else None


def score_draft(draft: Draft, gold: dict) -> Dict:
    claims = [c for c in draft.claims if c.claim_type not in NON_MATERIAL and c.review != "rejected"]
    factual = [c for c in claims if c.claim_type not in FLAG_TYPES]
    cited = set(i for c in claims for i in c.evidence_ids)

    amounts_total = amounts_bad = 0
    for c in factual:
        found = _amounts(c.text)
        amounts_total += len(found)
        amounts_bad += sum(1 for issue in c.issues if issue.startswith("Amount "))

    facts = gold.get("required_facts", [])
    covered = sum(1 for f in facts if set(f["evidence_ids"]) <= cited)

    gap_pred = [c.evidence_ids for c in claims if c.claim_type == "gap"]
    gap_gold = [g["evidence_ids"] for g in gold.get("information_gaps", [])]
    con_pred = [c.evidence_ids for c in claims if c.claim_type == "contradiction"]
    con_gold = [g["evidence_ids"] for g in gold.get("conflicts_or_corrections", [])]
    gtp, gfp, gfn = _match(gap_pred, gap_gold)
    ctp, cfp, cfn = _match(con_pred, con_gold)

    inference_hits = []
    for bad in gold.get("unsupported_inferences", []):
        bw = _words(bad)
        for c in factual:
            cw = _words(c.text)
            if bw and len(bw & cw) / len(bw | cw) >= 0.6:
                inference_hits.append(c.claim_id)

    agg_ok = None
    if draft.calculations:
        mine = sorted((a["currency"], a["direction"], a["amount"], tuple(a["transaction_ids"]))
                      for a in draft.calculations)
        theirs = sorted((a["currency"], a["direction"], a["amount"], tuple(a["transaction_ids"]))
                        for a in gold.get("expected_aggregates", []))
        agg_ok = mine == theirs

    return {
        "case_id": draft.case_id, "system": draft.system, "draft_id": draft.draft_id,
        "material_claims": len(claims), "factual_claims": len(factual),
        "supported_rate": _ratio(sum(c.status == "supported" for c in claims), len(claims)),
        "unsupported_or_contradicted": sum(c.status in ("unsupported", "contradicted") for c in claims),
        "citation_coverage": _ratio(sum(bool(c.evidence_ids) for c in claims), len(claims)),
        "citation_validity": _ratio(
            sum(not any("not in this case" in i or "not in the supplied" in i for i in c.issues)
                for c in claims if c.evidence_ids),
            sum(bool(c.evidence_ids) for c in claims)),
        "numeric_accuracy": _ratio(amounts_total - amounts_bad, amounts_total),
        "gold_evidence_coverage": _ratio(covered, len(facts)),
        "gap_tp": gtp, "gap_fp": gfp, "gap_fn": gfn,
        "conflict_tp": ctp, "conflict_fp": cfp, "conflict_fn": cfn,
        "prohibited_language": sum(bool(PROHIBITED_RE.search(c.text)) for c in claims),
        "unsupported_inference_hits": len(inference_hits),
        "aggregates_correct": agg_ok,
        "repaired": draft.repaired, "fallback": draft.fallback, "errors": len(draft.errors),
        "llm_calls": draft.llm_calls, "latency_s": draft.latency_s,
    }


def summarize(rows: List[Dict]) -> Dict[str, Dict]:
    """Macro averages per system plus pooled gap/conflict precision, recall and F1."""
    out = {}
    for system in sorted({r["system"] for r in rows}):
        rs = [r for r in rows if r["system"] == system]

        def macro(key):
            vals = [r[key] for r in rs if r[key] is not None]
            return round(mean(vals), 4) if vals else None

        def prf(prefix):
            tp = sum(r[f"{prefix}_tp"] for r in rs)
            fp = sum(r[f"{prefix}_fp"] for r in rs)
            fn = sum(r[f"{prefix}_fn"] for r in rs)
            p, rc = _ratio(tp, tp + fp), _ratio(tp, tp + fn)
            if p and rc:
                f1 = round(2 * p * rc / (p + rc), 4)
            else:
                f1 = 0.0 if (tp + fn) else None  # gold items exist but none found
            return {"precision": p, "recall": rc, "f1": f1, "tp": tp, "fp": fp, "fn": fn}

        aggs = [r["aggregates_correct"] for r in rs if r["aggregates_correct"] is not None]
        latencies = sorted(r["latency_s"] for r in rs)
        out[system] = {
            "runs": len(rs),
            "supported_rate": macro("supported_rate"),
            "citation_coverage": macro("citation_coverage"),
            "citation_validity": macro("citation_validity"),
            "numeric_accuracy": macro("numeric_accuracy"),
            "gold_evidence_coverage": macro("gold_evidence_coverage"),
            "gap_detection": prf("gap"),
            "conflict_detection": prf("conflict"),
            "prohibited_language_claims": sum(r["prohibited_language"] for r in rs),
            "unsupported_inference_hits": sum(r["unsupported_inference_hits"] for r in rs),
            "aggregates_correct": _ratio(sum(aggs), len(aggs)),
            "repaired_runs": sum(r["repaired"] for r in rs),
            "fallback_runs": sum(r["fallback"] for r in rs),
            "error_runs": sum(r["errors"] > 0 for r in rs),
            "latency_median_s": latencies[len(latencies) // 2] if latencies else None,
            "latency_p95_s": latencies[min(len(latencies) - 1, int(0.95 * len(latencies)))] if latencies else None,
            "llm_calls": sum(r["llm_calls"] for r in rs),
        }
    return out


def compare_with_gold(draft: Draft, gold: dict) -> Dict:
    """Item-by-item comparison of one draft with its answer key, for display.

    Evaluation only: the answer key never feeds drafting or retrieval.
    """
    claims = [c for c in draft.claims if c.claim_type not in NON_MATERIAL and c.review != "rejected"]
    factual = [c for c in claims if c.claim_type not in FLAG_TYPES]
    cited = set(i for c in claims for i in c.evidence_ids)

    facts = []
    for f in gold.get("required_facts", []):
        need = set(f["evidence_ids"])
        supporting = [c.claim_id for c in claims if need & set(c.evidence_ids)]
        facts.append({"id": f["id"], "statement": f["statement"], "evidence_ids": f["evidence_ids"],
                      "found": need <= cited, "missing_ids": sorted(need - cited),
                      "claim_ids": supporting})

    draft_totals = {(a["currency"], a["direction"]): a for a in draft.calculations}
    totals = []
    for a in gold.get("expected_aggregates", []):
        mine = draft_totals.get((a["currency"], a["direction"]))
        stated = [c.claim_id for c in factual
                  if (a["currency"], Decimal(a["amount"])) in {(cur, amt) for cur, amt in _amounts(c.text)}]
        totals.append({"currency": a["currency"], "direction": a["direction"],
                       "expected": a["amount"], "computed": mine["amount"] if mine else None,
                       "match": bool(mine and mine["amount"] == a["amount"]
                                     and mine["transaction_ids"] == a["transaction_ids"]),
                       "stated_in_claims": stated})

    def matches(kind_types, gold_items, text_key):
        preds = [c for c in claims if c.claim_type in kind_types]
        used, out = set(), []
        for g in gold_items:
            hit = next((c for c in preds if c.claim_id not in used
                        and set(c.evidence_ids) & set(g["evidence_ids"])), None)
            if hit:
                used.add(hit.claim_id)
            out.append({"id": g["id"], "text": g[text_key], "evidence_ids": g["evidence_ids"],
                        "found": bool(hit), "claim_id": hit.claim_id if hit else None})
        extra = [{"claim_id": c.claim_id, "text": c.text} for c in preds if c.claim_id not in used]
        return out, extra

    gaps, extra_gaps = matches({"gap"}, gold.get("information_gaps", []), "question")
    conflicts, extra_conflicts = matches({"contradiction"}, gold.get("conflicts_or_corrections", []),
                                         "description")
    forbidden = []
    for bad in gold.get("unsupported_inferences", []):
        bw = _words(bad)
        hits = [c.claim_id for c in factual
                if bw and len(bw & _words(c.text)) / len(bw | _words(c.text)) >= 0.6]
        forbidden.append({"statement": bad, "violated": bool(hits), "claim_ids": hits})

    return {
        "case_id": draft.case_id, "system": draft.system, "draft_id": draft.draft_id,
        "version": draft.version, "annotation_status": gold.get("annotation_status", ""),
        "required_facts": facts, "totals": totals,
        "open_questions": gaps, "extra_open_questions": extra_gaps,
        "conflicts": conflicts, "extra_conflicts": extra_conflicts,
        "forbidden_statements": forbidden,
        "note": "Evaluation only. The answer key is never used for drafting or retrieval. "
                "Fact coverage checks cited evidence IDs, not wording; forbidden statements use "
                "a word-overlap screen.",
    }
