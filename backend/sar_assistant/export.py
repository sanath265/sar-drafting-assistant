"""Markdown and JSON export of a draft version with its evidence appendix."""

from pathlib import Path
from typing import Dict

from . import DRAFT_LABEL
from .cases import case_evidence, load_case
from .config import get_settings
from .drafting import SYSTEMS, Draft
from .template import SECTION_TITLES

STATUS_MARK = {"supported": "supported", "partially_supported": "PARTIAL",
               "unsupported": "UNSUPPORTED", "contradicted": "CONTRADICTED",
               "needs_review": "NEEDS REVIEW"}


def _evidence(case_id: str) -> Dict[str, str]:
    settings = get_settings()
    case = load_case(Path(settings.dataset_dir) / "cases" / "dev" / case_id)
    return {e.source_id: e.text for e in case_evidence(case)}


def to_json(draft: Draft) -> dict:
    data = draft.as_dict()
    data["label"] = DRAFT_LABEL
    data["evidence_appendix"] = _evidence(draft.case_id)
    return data


def to_markdown(draft: Draft) -> str:
    evidence = _evidence(draft.case_id)
    out = [f"# SAR narrative draft — {draft.case_id}", "",
           f"**{DRAFT_LABEL}**", "",
           f"- Draft: `{draft.draft_id}` version {draft.version}"
           + (f" (from version {draft.parent_version})" if draft.parent_version else ""),
           f"- System: {draft.system} — {SYSTEMS.get(draft.system, '')}",
           f"- Model: {draft.model or 'none (deterministic)'}; prompt hash {draft.prompt_hash or 'n/a'}",
           f"- Created: {draft.created_at}" + (f" by {draft.reviewer}" if draft.reviewer else ""),
           f"- Claim status counts: " + ", ".join(f"{k} {v}" for k, v in draft.status_counts.items() if v),
           "- Synthetic data only.", ""]
    if draft.fallback or draft.errors:
        out += ["> Generation notes: " + " ".join(draft.errors), ""]

    sections: Dict[str, list] = {}
    for c in draft.claims:
        if c.review == "rejected":
            continue
        sections.setdefault(c.section, []).append(c)
    out.append("## Narrative")
    for key, claims in sections.items():
        out += ["", f"### {SECTION_TITLES.get(key, key.replace('_', ' ').title())}", ""]
        for c in claims:
            cite = f" [{', '.join(c.evidence_ids)}]" if c.evidence_ids else " [no citation]"
            flag = "" if c.status == "supported" else f" _({STATUS_MARK.get(c.status, c.status)})_"
            review = "" if c.review in ("pending", "accepted") else f" _(review: {c.review})_"
            out.append(f"- {c.text}{cite}{flag}{review}")

    unresolved = [c for c in draft.claims if c.status != "supported" and c.review != "rejected"]
    out += ["", "## Unresolved validation flags", ""]
    out += [f"- {c.claim_id} ({c.status}): {'; '.join(c.issues)}" for c in unresolved] or ["- none"]

    if draft.review_items:
        out += ["", "## Detected gaps and conflicts", ""]
        out += [f"- {r['item_id']} ({r['kind']}): {r['question']} [{', '.join(r['evidence_ids'])}]"
                for r in draft.review_items]

    out += ["", "## Timeline", "", "| # | Source | Date | Direction | Amount | Counterparty | Status | In totals |",
            "|---|---|---|---|---|---|---|---|"]
    for t in draft.timeline:
        out.append(f"| {t['position']} | {t['source_id']} | {t['date']}{' (order uncertain)' if t['order_uncertain'] else ''} "
                   f"| {t['direction']} | {t['currency']} {t['amount']} | {t['counterparty'] or '(missing)'} "
                   f"| {t['status_label']} | {'yes' if t['in_totals'] else 'no'} |")
    if draft.calculations:
        out += ["", "## Calculations", ""]
        out += [f"- {c['calculation_id']}: {c['direction']} {c['currency']} {c['amount']} = sum of "
                f"{', '.join(c['transaction_ids'])} (policy {c['policy']})" for c in draft.calculations]

    cited = sorted({i for c in draft.claims for i in c.evidence_ids if i in evidence})
    out += ["", "## Evidence appendix", ""]
    out += [f"- **{i}**: {evidence[i]}" for i in cited] or ["- none cited"]
    out += ["", f"_{DRAFT_LABEL}_", ""]
    return "\n".join(out)
