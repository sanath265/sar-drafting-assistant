"""Versioned draft storage and reviewer actions (local JSON files).

Layout: <drafts_dir>/<case_id>/<draft_id>/v<N>.json. Versions are immutable:
every save writes a new file. Edited claims are revalidated and their review
decision is reset, so a stale approval never carries over to changed text.
"""

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from .calculations import compute_totals
from .cases import load_case
from .config import REPO_ROOT, get_settings
from .drafting import Draft
from .validation import Claim, Validator, summarize

DRAFTS_DIR = REPO_ROOT / "data" / "drafts"
ID_RE = re.compile(r"^[A-Za-z0-9_-]+$")
DECISIONS = {"accepted", "rejected", "pending"}


class ReviewError(ValueError):
    pass


def _dir(case_id: str, draft_id: str) -> Path:
    if not (ID_RE.match(case_id) and ID_RE.match(draft_id)):
        raise ReviewError("Invalid identifier.")
    return DRAFTS_DIR / case_id / draft_id


def save(draft: Draft) -> Draft:
    folder = _dir(draft.case_id, draft.draft_id)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"v{draft.version}.json"
    if path.exists():
        raise ReviewError(f"Version {draft.version} already exists; versions are immutable.")
    path.write_text(json.dumps(draft.as_dict(), indent=2, default=str), encoding="utf-8")
    return draft


def load(case_id: str, draft_id: str, version: Optional[int] = None) -> Draft:
    folder = _dir(case_id, draft_id)
    versions = list_versions(case_id, draft_id)
    if not versions:
        raise ReviewError("Draft not found.")
    v = version or versions[-1]
    path = folder / f"v{v}.json"
    if not path.exists():
        raise ReviewError("Version not found.")
    return Draft.from_dict(json.loads(path.read_text(encoding="utf-8")))


def list_versions(case_id: str, draft_id: str) -> List[int]:
    folder = _dir(case_id, draft_id)
    if not folder.exists():
        return []
    return sorted(int(p.stem[1:]) for p in folder.glob("v*.json"))


def list_drafts(case_id: str) -> List[Dict]:
    if not ID_RE.match(case_id):
        raise ReviewError("Invalid identifier.")
    root = DRAFTS_DIR / case_id
    out = []
    if root.exists():
        for folder in sorted(root.iterdir(), reverse=True):
            versions = list_versions(case_id, folder.name)
            if versions:
                d = load(case_id, folder.name, versions[-1])
                out.append({"draft_id": d.draft_id, "system": d.system, "versions": versions,
                            "created_at": d.created_at, "status_counts": d.status_counts,
                            "model": d.model})
    return out


def _validator_for(draft: Draft) -> Validator:
    settings = get_settings()
    case = load_case(Path(settings.dataset_dir) / "cases" / "dev" / draft.case_id)
    from .cases import case_evidence  # local import keeps module load light
    text = {e.source_id: e.text for e in case_evidence(case)}
    calcs = compute_totals(case)
    text.update({c.calculation_id: c.describe() for c in calcs})
    return Validator(case, set(draft.packet_ids), text, calcs)


def apply_review(case_id: str, draft_id: str, base_version: int, changes: List[Dict],
                 reviewer: str = "reviewer") -> Draft:
    """Create a new version from reviewer changes.

    Each change: {claim_id, text?, evidence_ids?, decision?, comment?}. Also
    {"claim_id": "new", ...} adds a claim and {"claim_id": X, "delete": true}
    removes one (kept in history through earlier versions).
    """
    latest = list_versions(case_id, draft_id)[-1]
    if base_version != latest:
        raise ReviewError(f"Draft changed since version {base_version}; reload version {latest}.")
    draft = load(case_id, draft_id, base_version)
    validator = _validator_for(draft)
    by_id = {c.claim_id: c for c in draft.claims}

    for change in changes:
        cid = change.get("claim_id")
        if cid == "new":
            n = 1 + max([int(c.claim_id[1:]) for c in draft.claims if c.claim_id[1:].isdigit()] or [0])
            claim = Claim(claim_id=f"C{n:03d}", section=change.get("section", "narrative"),
                          text=str(change.get("text", "")).strip(),
                          claim_type=change.get("claim_type", "fact"),
                          evidence_ids=[str(i).strip() for i in change.get("evidence_ids", [])])
            validator.validate(claim)
            claim.review = "edited"
            draft.claims.append(claim)
            by_id[claim.claim_id] = claim
            continue
        if cid not in by_id:
            raise ReviewError(f"Unknown claim {cid}.")
        claim = by_id[cid]
        if change.get("delete"):
            draft.claims = [c for c in draft.claims if c.claim_id != cid]
            continue
        edited = False
        if "text" in change and str(change["text"]).strip() != claim.text:
            claim.text = str(change["text"]).strip()
            edited = True
        if "evidence_ids" in change:
            ids = [str(i).strip() for i in change["evidence_ids"] if str(i).strip()]
            if ids != claim.evidence_ids:
                claim.evidence_ids = ids
                edited = True
        if edited:
            validator.validate(claim)
            claim.review = "edited"  # earlier decision is stale
        decision = change.get("decision")
        if decision:
            if decision not in DECISIONS:
                raise ReviewError(f"Unknown decision {decision}.")
            claim.review = decision
        if "comment" in change:
            claim.review_comment = str(change["comment"])[:1000]

    draft.parent_version = base_version
    draft.version = base_version + 1
    draft.reviewer = reviewer[:80]
    draft.created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    draft.status_counts = summarize(draft.claims)
    return save(draft)
