# Explainable SAR Drafting Assistant

BITS Pilani WILP final-semester project: a local assistant that drafts evidence-grounded, human-reviewed Suspicious Activity Report (SAR) narratives from synthetic case records.

Every material claim in a draft links to a source record, note or reproducible calculation. Missing information and contradictions stay visible as review flags. **All outputs are drafts: the system never files reports or determines that a crime occurred. Synthetic data only.**

## What it does

- **Case-scoped retrieval** over a local Chroma vector database (embeddings computed on your machine).
- **Deterministic timeline and totals** in Python `Decimal`, separated by currency and direction; reversals, duplicates and attempted payments handled explicitly.
- **Gap and conflict detection**: missing counterparties, unordered same-day records, mixed currencies, open requests in notes, contradictory or corrected notes, and embedded instructions.
- **Four drafting systems** for the experiment: B0 template (no LLM), B1 direct full-context LLM, B2 basic RAG, P proposed evidence-validation pipeline.
- **Claim validation**: evidence-ID existence, case boundary, amounts, dates, attribution of notes, and no crime or filing language, with one automatic repair pass.
- **Reviewer UI** (React + shadcn/ui): accept, reject or edit claims; every save is a new immutable version; Markdown/JSON export with an evidence appendix.
- **Compare view**: pick 2 to 4 systems and see them side by side with a scorecard against the answer key (saved drafts are reused, so re-comparing costs no API calls).
- **Answer-key panel** (evaluation only): for any draft, which required facts are covered, whether totals match, which open questions and conflicts were raised, and whether any forbidden statement appears.
- **Evaluation runner** scoring all systems against gold annotations.

## Requirements

- Python **3.11** (3.9+ should work; 3.8 is too old for Chroma)
- About 1 GB of disk for the virtual environment, plus an 80 MB embedding model downloaded on first run
- Optional: Node.js 20+ only if you want to change the UI (the built UI is included)
- Optional: an LLM API key (Groq, Anthropic, OpenAI or Gemini). Without one, use the offline `mock` mode.

## Run it locally

### 1. Clone and install

```bash
git clone https://github.com/sanath265/sar-drafting-assistant.git
cd sar-drafting-assistant
python3.11 -m venv .venv
.venv/bin/pip install --prefer-binary -r requirements.txt
```

On Windows use `.venv\Scripts\python` and `.venv\Scripts\pip` in place of `.venv/bin/...`.

### 2. Configure the LLM

```bash
cp .env.example .env
```

Open `.env` in a text editor (it is hidden in Finder; use `open -e .env` on macOS) and set the provider and its key. For Groq:

```
LLM_PROVIDER=groq
GROQ_API_KEY=gsk_your_key_here
```

| `LLM_PROVIDER` | Key variable | Default model (override with `LLM_MODEL`) |
|---|---|---|
| `groq` | `GROQ_API_KEY` | `openai/gpt-oss-120b` |
| `anthropic` | `ANTHROPIC_API_KEY` | `claude-haiku-5-5` |
| `openai` | `OPENAI_API_KEY` | `gpt-4.1-mini` |
| `gemini` | `GEMINI_API_KEY` | `gemini-2.5-flash` |
| `ollama` | none (local server on port 11434) | `llama3.2:3b` |
| `mock` | none | Offline extractive stand-in for testing; its outputs are not model results |

`.env` is git-ignored and never committed. It is re-read on every request, so edits take effect without a restart. Check the key works (the key itself is never printed):

```bash
.venv/bin/python scripts/check_llm.py
```

If the default model is unavailable, this lists the models your key can use; put one in `LLM_MODEL=`.

### 3. Build the vector index

```bash
.venv/bin/python scripts/build_index.py
```

Indexes the 30 development cases (203 evidence chunks) into `.chroma/`. Gold annotations are never indexed.

### 4. Start the web app

```bash
.venv/bin/python scripts/serve.py
```

Open **http://127.0.0.1:8000** (bound to localhost only).

The case picker is in the header; the three pages are tabs under it (and have their own URLs: `#draft`, `#compare`, `#ask`).

- **Draft & review**: pick a case and a system, click **Generate**, click a claim to highlight its evidence in the left panel, then Accept, Reject or edit it. Use the version menu, **Answer key** (evaluation-only comparison) and **Markdown/JSON** export.
- **Compare systems** (full width): tick 2 to 4 systems (or Select all) and click **Compare**. One aligned grid shows a row per item (summary metrics, each required fact, each total, each open question and conflict, each forbidden statement, and the claims grouped by the evidence they cite) with a column per system; a red "missing" cell shows where a system has nothing for that row. Missing drafts are generated first; drafts from the current model are reused unless you tick Regenerate.
- **Ask**: free-form questions answered from the selected case with citation checks.

The previous single-file UI is still available at http://127.0.0.1:8000/legacy.

### Changing the UI (optional)

```bash
cd frontend
npm install
npm run dev
```

The dev server runs at http://localhost:5173 and forwards `/api` to the backend on port 8000, so keep `scripts/serve.py` running. After changes, `npm run build` writes the production UI to `backend/sar_assistant/static/dist/`, which `serve.py` serves.

Terminal alternatives:

```bash
.venv/bin/python scripts/draft.py DEV-027 --system P --markdown
```

```bash
.venv/bin/python scripts/ask.py DEV-027 "Who received the March 7 payment?"
```

### 5. Run the tests

```bash
.venv/bin/python -m pytest -q
```

103 tests cover the totals against every gold aggregate, timeline and gap rules, adversarial fixtures (invented IDs, other-case citations, wrong amounts and dates, crime assertions, unattributed notes, malformed output, prompt injection), repair and fallback, review versioning and export.

### 6. Run the evaluation

```bash
.venv/bin/python evaluation/run_eval.py --pause 20
```

Writes `case_results.csv`, `summary.json`, `summary.md` and every draft to `evaluation/runs/<timestamp>-<provider>/`. Useful options:

- `--systems B0 P` and `--cases DEV-001 DEV-027` to run a subset
- `--repeats 3` for run-to-run variance
- `--pause 20` to stay under free-tier rate limits (Groq free tier is about 8,000 tokens/minute; rate-limited calls are retried automatically)
- `--rescore evaluation/runs/<run>` to re-score saved drafts with the current parser, without new API calls

To exercise validation and repair offline, run with `LLM_PROVIDER=mock MOCK_LLM_FAULTS=1`.

## What to test

See the [hands-on testing guide](docs/TESTING_GUIDE.md) for a case-by-case checklist (conflicting notes, reversals, duplicates, mixed currencies, prompt injection, the reviewer workflow and export).

## Project layout

```
backend/sar_assistant/   pipeline, validation, review store, web API; static/dist holds the built UI
frontend/                React + TypeScript + Tailwind + shadcn/ui source for the UI
data/synthetic/v0.1/     30 synthetic development cases and gold annotations
evaluation/run_eval.py   evaluation runner (results in evaluation/runs/, git-ignored)
scripts/                 index, serve, draft, ask and key-check commands
tests/                   pytest suite
docs/                    plan, decisions, setup, implementation map, testing guide, results
```

## Documentation

- [Local setup details](docs/LOCAL_SETUP.md)
- [Implementation map (plan section to module)](docs/IMPLEMENTATION.md)
- [Hands-on testing guide](docs/TESTING_GUIDE.md)
- [Pilot results with Groq](docs/results/pilot-groq-gpt-oss-120b-2026-12-02.md)
- [Synthetic dataset and annotation notes](data/synthetic/v0.1/README.md)
- [Full project plan](docs/PROJECT_PLAN.md)
- [Project abstract and outline](docs/PROJECT_OUTLINE.md)
- [Decisions and assumptions](docs/DECISIONS.md)
- [Git workflow](docs/GIT_WORKFLOW.md)

## Troubleshooting

- **`bcrypt` fails to build (Intel Mac):** install with `--prefer-binary`; `requirements.txt` pins `bcrypt==4.3.0`, which ships a wheel.
- **"LLM not configured":** check `LLM_PROVIDER` and the matching key in `.env`, then run `scripts/check_llm.py`.
- **HTTP 429 / rate limit:** use `--pause` for evaluation; the app retries automatically.
- **Model not found (404):** set `LLM_MODEL` to one listed by `scripts/check_llm.py`.
- **Port 8000 in use:** `SAR_PORT=8010 .venv/bin/python scripts/serve.py`.

## Scope and limits

The dataset is synthetic and contains development cases only; validation and held-out cases are still to be authored. The automatic "supported" label is a screening aid, not a human judgement of truth. Retrieval similarity is not factual confidence, and a citation is not proof of support.
