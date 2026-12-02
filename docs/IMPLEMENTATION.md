# Implementation map

How the code realizes the plan. Module paths are under `backend/sar_assistant/`.

| Plan section | Module | Notes |
|---|---|---|
| §8 data and provenance, §9.1 ingestion | `cases.py` | Validates synthetic flag, required fields, duplicate IDs and decimal amounts. Resolves registry IDs (JSON pointer, CSV row, note file). Gold files are never read here. |
| §9.3 timeline | `timeline.py` | Every row kept with status; same-day date-only rows marked order-uncertain. |
| §9.3 calculations | `calculations.py` | Decimal totals by currency and direction under `settled_activity_after_full_reversals_v1`; matches all 30 gold aggregates. |
| §9.4 retrieval | `index.py`, `packet.py` | Local Chroma with ONNX MiniLM embeddings, `case_id` filter plus a second in-code check. P puts structured facts, totals and gaps in the packet directly and selects notes by retrieval (max 3), never dropping notes a gap depends on; omissions are recorded. |
| §9.2 extraction, §9.6 gaps/conflicts | `gaps.py` | Rule-based detection of missing counterparties, attempted rows, unordered same-day rows, mixed currencies, open items in notes, contradictions, corrections and embedded instructions. Rules were written on dev; report their accuracy on held-out cases. |
| §9.5 structured generation | `drafting.py` | JSON claims with section, type and evidence IDs. One retry on malformed JSON, then template fallback. |
| §9.6 validation and repair | `validation.py`, `drafting.py` | Evidence-ID existence, case boundary, packet allowlist, amount and date consistency, note attribution, wording overlap, prohibited determinations. Statuses: supported, partially supported, unsupported, contradicted, needs review. One repair pass; pre-repair claims are kept. |
| §9.7 review and export | `review.py`, `export.py`, `web.py`, `static/index.html` | Immutable JSON versions in `data/drafts/`; edits revalidate and clear stale decisions; optimistic version check; Markdown/JSON export with label, flags, timeline, calculations and evidence appendix. |
| Review UI | `frontend/` (React + shadcn/ui), built to `static/dist` | Draft & review, Compare systems (2-4 side by side with scorecard), Ask; evaluation-only answer-key panel via `/api/drafts/.../gold` and `/api/compare`. |
| §12 systems | `drafting.py`, `template.py` | B0 template, B1 full context, B2 basic RAG, P pipeline. All outputs are parsed into claims and validated identically. |
| §13 metrics | `evaluation.py`, `evaluation/run_eval.py` | Automated proxies: validator-supported rate, citation coverage and validity, numeric accuracy, gold evidence coverage, gap/conflict P/R/F1, prohibited language, lexical screen for gold unsupported inferences, aggregate correctness, latency and LLM calls. |
| LLM access | `llm.py`, `mock_llm.py` | Plain HTTP adapter for Anthropic, OpenAI, Gemini and Ollama; offline `mock` provider with optional fault injection. |

## Still to do outside the code

- Real-model runs once an API key is available (all systems are ready).
- Independent human review of the gold annotations; author validation (12) and held-out (18) families.
- Human claim-support labels for the primary endpoint and to calibrate the validator.
- Reviewer ratings (§14) and the dissertation write-up.
