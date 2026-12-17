"""Evidence packet for drafting: what the model may see and cite.

Critical structured facts (alert, profile, every transaction, computed totals,
detected gaps) go in directly. Notes are selected by case-scoped retrieval so
that long, distractor-heavy cases are trimmed. Anything dropped for budget is
recorded, never silently discarded.
"""

import json
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from .calculations import Calculation, compute_totals
from .cases import Case, Evidence, case_evidence
from .config import Settings, get_settings
from .gaps import ReviewItem, detect_review_items
from .index import retrieve
from .timeline import TimelineEntry, build_timeline

NOTE_QUERIES = [
    "purpose explanation of the transfer or credit",
    "missing record requested not received open question",
    "different accounts correction contradiction of the same payment",
]

PACKET_START = "<<<PACKET_JSON"
PACKET_END = "PACKET_JSON>>>"


@dataclass
class Packet:
    case_id: str
    evidence: List[Evidence]
    calculations: List[Calculation]
    review_items: List[ReviewItem]
    timeline: List[TimelineEntry]
    omitted: List[str] = field(default_factory=list)
    retrieval: Dict[str, object] = field(default_factory=dict)

    @property
    def allowed_ids(self) -> set:
        return {e.source_id for e in self.evidence} | {c.calculation_id for c in self.calculations}

    def evidence_text(self) -> Dict[str, str]:
        out = {e.source_id: e.text for e in self.evidence}
        out.update({c.calculation_id: c.describe() for c in self.calculations})
        return out

    def _observation_sources(self, evidence: Evidence) -> str:
        supplied = self.allowed_ids
        return ", ".join(source for source in evidence.meta.get("evidence_ids", "").split(", ")
                         if source in supplied)

    def to_json(self) -> dict:
        return {
            "case_id": self.case_id,
            "evidence": [{"id": e.source_id, "type": e.source_type, "text": e.text, **e.meta,
                          **({"evidence_ids": self._observation_sources(e)}
                             if e.source_type == "observation" else {})}
                         for e in self.evidence],
            "calculations": [c.as_dict() | {"text": c.describe()} for c in self.calculations],
            "review_items": [r.as_dict() for r in self.review_items],
            "timeline": [t.as_dict() for t in self.timeline],
            "omitted": self.omitted,
        }

    def render(self) -> str:
        """Human-readable packet plus a machine-readable copy between markers."""
        lines = ["CASE EVIDENCE (cite these IDs):"]
        for e in self.evidence:
            sources = self._observation_sources(e) if e.source_type == "observation" else ""
            lines.append(f"[{e.source_id}] ({e.source_type}) {e.text}" +
                         (f" Supporting case sources: {sources}." if sources else ""))
        lines.append("\nCOMPUTED TOTALS (deterministic; use these for any sum):")
        lines += [f"[{c.calculation_id}] {c.describe()}" for c in self.calculations] or ["none"]
        lines.append("\nDETECTED REVIEW ITEMS (gaps, conflicts, embedded instructions):")
        lines += [f"{r.item_id} ({r.kind}) {r.question} evidence={r.evidence_ids}"
                  for r in self.review_items] or ["none"]
        if self.omitted:
            lines.append(f"\nOMITTED FOR BUDGET: {', '.join(self.omitted)}")
        lines.append(f"\n{PACKET_START}\n{json.dumps(self.to_json())}\n{PACKET_END}")
        return "\n".join(lines)


def build_packet(case: Case, mode: str = "pipeline", query: str = "",
                 top_k: Optional[int] = None, max_notes: int = 3,
                 settings: Optional[Settings] = None) -> Packet:
    """mode: 'full' (all evidence, B1), 'rag' (retrieved only, B2), 'pipeline' (P)."""
    settings = settings or get_settings()
    everything = case_evidence(case)
    timeline = build_timeline(case)

    if mode == "full":
        return Packet(case.case_id, everything, [], [], timeline,
                      retrieval={"mode": "full_context"})

    if mode == "rag":
        k = top_k or settings.top_k
        hits = retrieve(case.case_id, query or "case narrative summary", top_k=k, settings=settings)
        by_id = {e.source_id: e for e in everything}
        chosen = [by_id[h.source_id] for h in hits if h.source_id in by_id]
        omitted = [e.source_id for e in everything if e not in chosen]
        return Packet(case.case_id, chosen, [], [], timeline, omitted=omitted,
                      retrieval={"mode": "dense", "top_k": k, "query": query})

    structured = [e for e in everything if e.source_type != "note"]
    notes = {e.source_id: e for e in everything if e.source_type == "note"}
    if len(notes) <= max_notes:
        selected = list(notes)
    else:
        scored: Dict[str, float] = {}
        alert = case.raw["alert"].get("statement", "")
        for q in [alert] + NOTE_QUERIES:
            for hit in retrieve(case.case_id, q, top_k=len(everything), settings=settings):
                if hit.source_type == "note":
                    scored[hit.source_id] = min(scored.get(hit.source_id, 9.0), hit.distance)
        selected = sorted(scored, key=scored.get)[:max_notes]
    review_items = detect_review_items(case)
    # Notes cited by a detected gap/conflict are required evidence: never drop them.
    for item in review_items:
        for ev_id in item.evidence_ids:
            if ev_id in notes and ev_id not in selected:
                selected.append(ev_id)
    chosen_notes = [notes[n] for n in sorted(selected)]
    omitted = sorted(set(notes) - set(selected))
    return Packet(case.case_id, structured + chosen_notes, compute_totals(case), review_items,
                  timeline, omitted=omitted,
                  retrieval={"mode": "structured_plus_dense_notes", "max_notes": max_notes})


def extract_packet_json(prompt: str) -> Optional[dict]:
    if PACKET_START not in prompt:
        return None
    body = prompt.split(PACKET_START, 1)[1].split(PACKET_END, 1)[0]
    return json.loads(body)
