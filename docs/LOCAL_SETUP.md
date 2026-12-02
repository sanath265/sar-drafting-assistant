# Local setup: retrieval pilot

Everything runs on the workstation. Case data and the vector index stay on disk in this folder. The only network call is the LLM API request, and only when a provider is configured. With `LLM_PROVIDER=ollama` nothing leaves the machine.

## 1. Install (one time)

```bash
python3.11 -m venv .venv
.venv/bin/pip install --prefer-binary -r requirements.txt
```

## 2. Add your LLM key

```bash
cp .env.example .env   # skip if .env already exists
```

Open `.env` and set `LLM_PROVIDER` (`anthropic`, `openai`, `gemini` or `ollama`) plus the matching key. `.env` is git-ignored. Without a key the app still runs and shows retrieved evidence and deterministic totals.

## 3. Build the vector index

```bash
.venv/bin/python scripts/build_index.py
```

This embeds the 30 development cases (203 evidence chunks) into a local Chroma database in `.chroma/` using the all-MiniLM-L6-v2 ONNX model (about 80 MB, downloaded once to `~/.cache/chroma`). Gold annotations are never indexed.

## 4. Ask questions

Web UI (loopback only):

```bash
.venv/bin/python scripts/serve.py
```

Then open http://127.0.0.1:8000.

Terminal:

```bash
.venv/bin/python scripts/ask.py DEV-027 "Who received the March 7 payment?"
```

## 5. Run checks

```bash
.venv/bin/python -m pytest -q
```

The tests confirm the deterministic totals reproduce every gold aggregate in the development set and that every source ID in each case becomes citable evidence.

## How an answer is produced

1. Totals are computed in Python with `Decimal` under the dataset's aggregate policy (`backend/sar_assistant/calculations.py`).
2. The question is embedded and matched against evidence from the selected case only (Chroma `where={"case_id": ...}` filter).
3. The packet (totals plus top-k evidence) goes to the LLM with rules: cite IDs, attribute notes, no sums, no guesses, no crime determinations.
4. Cited IDs are checked against the packet. Unknown IDs and uncited sentences are flagged to the reviewer.

This is the basic-RAG stage (B2 in the plan). Structured claims, gap detection and claim validation come next.
