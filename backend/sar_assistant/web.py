"""Small local web UI. Run: python scripts/serve.py  (binds to 127.0.0.1 only)."""

import json
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .calculations import compute_totals
from .cases import CaseError, case_evidence, list_case_dirs, load_case
from .config import get_settings
from .llm import is_configured
from .rag import answer_question

app = FastAPI(title="SAR drafting assistant (local pilot)")
STATIC = Path(__file__).parent / "static"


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
    s = get_settings()
    case_dir = Path(s.dataset_dir) / "cases" / "dev" / case_id
    if not (case_dir / "case.json").exists() or "/" in case_id or ".." in case_id:
        raise HTTPException(404, "Unknown case")
    case = load_case(case_dir)
    return {"case_id": case.case_id,
            "evidence": [e.__dict__ for e in case_evidence(case)],
            "calculations": [c.as_dict() for c in compute_totals(case)]}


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
