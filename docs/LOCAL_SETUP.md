# Local setup and usage

Everything runs on the workstation. Case data, the vector index and saved drafts stay on disk in this folder. The only network call is the LLM API request, made only when a real provider is configured. With `LLM_PROVIDER=mock` or `ollama`, nothing leaves the machine.

## 1. Install (one time)

```bash
python3.11 -m venv .venv
.venv/bin/pip install --prefer-binary -r requirements.txt
```

On Windows PowerShell, use `.venv\Scripts\python` and `.venv\Scripts\pip` in place of `.venv/bin/...`.

## 2. Choose an LLM provider

```bash
cp .env.example .env   # skip if .env already exists
```

In `.env`, set `LLM_PROVIDER`:

| Value | Needs | Use |
|---|---|---|
| `mock` | nothing | Offline extractive stand-in. Tests the whole pipeline. Its numbers are not model results. |
| `groq`, `anthropic`, `openai`, `gemini` | the matching `*_API_KEY` | Real runs for the evaluation. |
| `ollama` | a local Ollama server | Fully local open-weight model (optional). |

`.env` is git-ignored and re-read on every request, so no restart is needed after editing it. `LLM_MODEL` overrides the provider's default model. B0 (template) and retrieval work with no provider at all.

To confirm the key works: `.venv/bin/python scripts/check_llm.py`

## 3. Build the vector index

```bash
.venv/bin/python scripts/build_index.py
```

Embeds the 30 development cases (203 evidence chunks) into a local Chroma database in `.chroma/` with the all-MiniLM-L6-v2 ONNX model (about 80 MB, downloaded once to `~/.cache/chroma`). Gold annotations are never indexed.

## 4. Use the web app

```bash
.venv/bin/python scripts/serve.py
```

Open http://127.0.0.1:8000 (loopback only).

- **Draft & review:** pick a case and a system (B0, B1, B2 or P) and click Generate. Each claim shows its validation status, issues and evidence IDs. Click a claim to highlight its evidence, then Accept, Reject or edit its text or evidence IDs. Every save creates a new immutable version; edited claims are revalidated and their earlier decision is cleared. Export Markdown or JSON for any version.
- **Ask:** free-form questions answered from case-scoped retrieval with citation checks.

Terminal alternatives:

```bash
.venv/bin/python scripts/ask.py DEV-027 "Who received the March 7 payment?"
```

```bash
.venv/bin/python scripts/draft.py DEV-027 --system P --markdown
```

## 5. Run the evaluation

```bash
.venv/bin/python evaluation/run_eval.py
```

Runs every configured system on every development case and writes `case_results.csv`, `summary.json`, `summary.md` and all drafts to `evaluation/runs/<timestamp>-<provider>/` (git-ignored). Options: `--systems B0 P`, `--cases DEV-001 DEV-027`, `--repeats 3`. To exercise validation and repair with injected errors, run it with `MOCK_LLM_FAULTS=1` and `LLM_PROVIDER=mock`.

## 6. Run the tests

```bash
.venv/bin/python -m pytest -q
```

103 tests: totals reproduce every gold aggregate, timeline/gap/conflict rules, the adversarial fixtures from plan §15 (invented ID, other-case citation, wrong amount and date, crime assertion, filing recommendation, unattributed note, malformed output, embedded instruction, distractor notes), repair and fallback, review versioning and stale-decision invalidation, export labels and path-traversal rejection.

## When the API key arrives

1. Put the key in `.env` and set `LLM_PROVIDER`.
2. Generate a P draft for a few cases in the UI and read the claims and flags.
3. Run `evaluation/run_eval.py --systems B0 B1 B2 P` on the development set to tune prompts and top-k.
4. Author the validation and held-out cases before reporting results; dev-set numbers are tuning numbers.
