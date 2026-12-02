# Evaluation run 20261202T080327Z-groq

Provider/model: groq / openai/gpt-oss-120b; cases: 10; repeats: 1 (rescored with current parser). Automated proxies; human claim labels are still required.

| Metric | B0 | B1 | B2 | P |
|---|---|---|---|---|
| supported_rate | 1.0 | 0.7972 | 0.8067 | 1.0 |
| citation_coverage | 1.0 | 0.8542 | 0.9194 | 1.0 |
| citation_validity | 1.0 | 1.0 | 1.0 | 1.0 |
| numeric_accuracy | 1.0 | 0.975 | 0.9467 | 1.0 |
| gold_evidence_coverage | 1.0 | 1.0 | 1.0 | 1.0 |
| aggregates_correct | 1.0 | None | None | 1.0 |
| prohibited_language_claims | 0 | 0 | 0 | 0 |
| unsupported_inference_hits | 0 | 0 | 0 | 0 |
| repaired_runs | 0 | 0 | 0 | 3 |
| fallback_runs | 0 | 0 | 0 | 0 |
| error_runs | 0 | 0 | 0 | 0 |
| latency_median_s | 0.005 | 2.264 | 2.971 | 4.146 |
| llm_calls | 0 | 10 | 10 | 13 |
| gap_detection precision | 0.875 | 0.2632 | 0.3889 | 0.5833 |
| gap_detection recall | 1.0 | 0.7143 | 1.0 | 1.0 |
| gap_detection f1 | 0.9333 | 0.3847 | 0.56 | 0.7368 |
| conflict_detection precision | 1.0 | 0.5 | 0.0 | 0.6667 |
| conflict_detection recall | 1.0 | 0.5 | 0.0 | 1.0 |
| conflict_detection f1 | 1.0 | 0.5 | 0.0 | 0.8 |

## Notes

- Pilot on 10 development cases (DEV-001, 005, 008, 012, 016, 022, 025, 026, 027, 029), one generation each. Development data: these are tuning numbers, not held-out results.
- "supported_rate" is the automatic validator's label, not a human judgement. The validator is lenient on paraphrase (word-overlap screen), so P's 1.0 needs human claim labels before it can be claimed.
- B1/B2 free text was re-parsed after the run (`--rescore`) to accept full-width citation brackets and to type open-question and conflict sentences; no new model calls.
- P produced more gap and conflict claims than the gold set (lower precision); B0 uses the same rules that were written on these dev cases, so its gap scores are optimistic.
- An earlier full 30-case run hit the Groq free-tier limit (8,000 tokens/minute) and fell back to the template; it was discarded. Calls now retry with backoff.
