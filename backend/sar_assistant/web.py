"""Small local web UI. Run: python scripts/serve.py  (binds to 127.0.0.1 only)."""

import json
import re
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field
from typing import List, Optional

from .calculations import compute_totals
from .cases import CaseError, case_evidence, list_case_dirs, load_case
from .config import get_settings
from . import export, review
from .drafting import SYSTEMS, generate_draft
from .evaluation import compare_with_gold, load_gold, score_draft
from .gaps import detect_review_items
from .llm import LLMError, is_configured
from .rag import answer_question
from .timeline import build_timeline

from fastapi.staticfiles import StaticFiles

app = FastAPI(title="SAR drafting assistant (local prototype)")
STATIC = Path(__file__).parent / "static"
DIST = STATIC / "dist"  # React build output (frontend/ -> npm run build)
if (DIST / "assets").exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")


class DraftRequest(BaseModel):
    case_id: str
    system: str = "P"


class Change(BaseModel):
    claim_id: str
    text: Optional[str] = None
    evidence_ids: Optional[List[str]] = None
    decision: Optional[str] = None
    comment: Optional[str] = None
    section: Optional[str] = None
    claim_type: Optional[str] = None
    delete: bool = False


class ReviewRequest(BaseModel):
    base_version: int
    reviewer: str = "reviewer"
    changes: List[Change] = Field(default_factory=list)


class CompareRequest(BaseModel):
    case_id: str
    systems: List[str]
    regenerate: bool = False


class Ask(BaseModel):
    case_id: str
    question: str
    top_k: int = 6


def _manifest_titles():
    settings = get_settings()
    path = Path(settings.dataset_dir) / "manifest.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    return {c["case_id"]: c for c in data["cases"]}


@app.get("/")
def index():
    """React UI when built; otherwise the original single-file UI."""
    built = DIST / "index.html"
    # no-cache so a rebuilt UI (new asset hashes) is picked up on refresh
    return FileResponse(built if built.exists() else STATIC / "index.html",
                        headers={"Cache-Control": "no-cache"})


@app.get("/legacy")
def legacy_index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/status")
def status():
    s = get_settings()
    return {"llm_configured": is_configured(s), "provider": s.llm_provider,
            "model": s.llm_model, "index_dir": str(s.index_dir)}


@app.get("/api/cases")
def cases():
    titles = _manifest_titles()
    s = get_settings()
    out = []
    for case_dir in list_case_dirs(s.dataset_dir):
        meta = titles.get(case_dir.name, {})
        out.append({"case_id": case_dir.name, "title": meta.get("title", ""),
                    "stratum": meta.get("stratum", "")})
    return out


@app.get("/api/cases/{case_id}")
def case_detail(case_id: str):
    if not re.fullmatch(r"[A-Z]+-\d{3}", case_id):
        raise HTTPException(404, "Unknown case")
    case_dir = Path(get_settings().dataset_dir) / "cases" / "dev" / case_id
    if not (case_dir / "case.json").exists():
        raise HTTPException(404, "Unknown case")
    case = load_case(case_dir)
    return {"case_id": case.case_id,
            "evidence": [e.__dict__ for e in case_evidence(case)],
            "calculations": [c.as_dict() for c in compute_totals(case)],
            "timeline": [t.as_dict() for t in build_timeline(case)],
            "review_items": [r.as_dict() for r in detect_review_items(case)]}


@app.post("/api/ask")
def ask(body: Ask):
    if not body.question.strip():
        raise HTTPException(400, "Question is empty")
    if not (1 <= body.top_k <= 20):
        raise HTTPException(400, "top_k must be 1-20")
    try:
        return answer_question(body.case_id, body.question, top_k=body.top_k).as_dict()
    except (CaseError, FileNotFoundError):
        raise HTTPException(404, "Unknown case")


@app.get("/api/systems")
def systems():
    return SYSTEMS


@app.post("/api/drafts")
def create_draft(body: DraftRequest):
    try:
        draft = generate_draft(body.case_id, body.system)
    except LLMError as exc:
        raise HTTPException(400, str(exc))
    except (CaseError, FileNotFoundError):
        raise HTTPException(404, "Unknown case")
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    return review.save(draft).as_dict(include_narrative=True)


@app.get("/api/drafts")
def list_drafts(case_id: str):
    try:
        return review.list_drafts(case_id)
    except review.ReviewError as exc:
        raise HTTPException(400, str(exc))


@app.get("/api/drafts/{case_id}/{draft_id}")
def get_draft(case_id: str, draft_id: str, version: Optional[int] = None):
    try:
        draft = review.load(case_id, draft_id, version)
        data = draft.as_dict(include_narrative=True)
        data["versions"] = review.list_versions(case_id, draft_id)
        return data
    except review.ReviewError as exc:
        raise HTTPException(404, str(exc))


@app.post("/api/drafts/{case_id}/{draft_id}/review")
def post_review(case_id: str, draft_id: str, body: ReviewRequest):
    changes = [{k: v for k, v in c.model_dump().items() if v is not None and v is not False}
               for c in body.changes]
    try:
        draft = review.apply_review(case_id, draft_id, body.base_version, changes, body.reviewer)
    except review.ReviewError as exc:
        raise HTTPException(409 if "changed since" in str(exc) else 400, str(exc))
    data = draft.as_dict(include_narrative=True)
    data["versions"] = review.list_versions(case_id, draft_id)
    return data


@app.get("/api/drafts/{case_id}/{draft_id}/export.md", response_class=PlainTextResponse)
def export_md(case_id: str, draft_id: str, version: Optional[int] = None):
    try:
        draft = review.load(case_id, draft_id, version)
    except review.ReviewError as exc:
        raise HTTPException(404, str(exc))
    return PlainTextResponse(export.to_markdown(draft), headers={
        "Content-Disposition": f'attachment; filename="{draft_id}-v{draft.version}.md"'})


@app.get("/api/drafts/{case_id}/{draft_id}/export.json")
def export_json(case_id: str, draft_id: str, version: Optional[int] = None):
    try:
        draft = review.load(case_id, draft_id, version)
    except review.ReviewError as exc:
        raise HTTPException(404, str(exc))
    return JSONResponse(export.to_json(draft), headers={
        "Content-Disposition": f'attachment; filename="{draft_id}-v{draft.version}.json"'})


def _gold(case_id: str) -> dict:
    try:
        return load_gold(get_settings().dataset_dir, case_id)
    except FileNotFoundError:
        raise HTTPException(404, "No answer key for this case")


@app.get("/api/drafts/{case_id}/{draft_id}/gold")
def gold_compare(case_id: str, draft_id: str, version: Optional[int] = None):
    """Evaluation-only view: compare a saved draft with the case's answer key."""
    try:
        draft = review.load(case_id, draft_id, version)
    except review.ReviewError as exc:
        raise HTTPException(404, str(exc))
    gold = _gold(case_id)
    return {"comparison": compare_with_gold(draft, gold), "score": score_draft(draft, gold)}


@app.post("/api/compare")
def compare(body: CompareRequest):
    """Compare systems on one case. Reuses each system's latest saved draft unless
    `regenerate` is set, so repeated comparisons cost no extra LLM calls."""
    systems = list(dict.fromkeys(body.systems))
    if not 2 <= len(systems) <= 4 or any(s not in SYSTEMS for s in systems):
        raise HTTPException(400, "Choose 2 to 4 of: " + ", ".join(SYSTEMS))
    if not re.fullmatch(r"[A-Z]+-\d{3}", body.case_id):
        raise HTTPException(404, "Unknown case")
    gold = _gold(body.case_id)
    saved = review.list_drafts(body.case_id)
    settings = get_settings()
    current_model = f"{settings.llm_provider}:{settings.llm_model}"
    results, errors = [], {}
    for system in systems:
        # Reuse only drafts made by the model configured now (B0 uses no model).
        existing = next((d for d in saved if d["system"] == system
                         and (system == "B0" or d.get("model") == current_model)), None)
        try:
            if existing and not body.regenerate:
                draft, source = review.load(body.case_id, existing["draft_id"]), "reused"
            else:
                draft, source = review.save(generate_draft(body.case_id, system)), "generated"
        except (LLMError, ValueError, CaseError) as exc:
            errors[system] = str(exc)
            continue
        data = draft.as_dict(include_narrative=True)
        data["versions"] = review.list_versions(body.case_id, draft.draft_id)
        results.append({"system": system, "source": source, "draft": data,
                        "score": score_draft(draft, gold),
                        "comparison": compare_with_gold(draft, gold)})
    return {"case_id": body.case_id, "results": results, "errors": errors}
