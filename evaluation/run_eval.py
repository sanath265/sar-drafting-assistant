"""Run drafting systems over the development cases and score them against gold.

Examples:
  python evaluation/run_eval.py                      # all systems, all dev cases
  python evaluation/run_eval.py --systems B0 P --cases DEV-001 DEV-027
  python evaluation/run_eval.py --repeats 3 --cases DEV-001 DEV-002

Results go to evaluation/runs/<timestamp>-<provider>/ (git-ignored):
case_results.csv, summary.json, summary.md and every draft as JSON.
"""
import argparse
import csv
import json
import platform
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from sar_assistant.cases import list_case_dirs  # noqa: E402
from sar_assistant.config import get_settings  # noqa: E402
from sar_assistant.drafting import SYSTEMS, generate_draft  # noqa: E402
from sar_assistant.evaluation import load_gold, score_draft, summarize  # noqa: E402
from sar_assistant.llm import LLMError, is_configured  # noqa: E402

METRICS = ["supported_rate", "citation_coverage", "citation_validity", "numeric_accuracy",
           "gold_evidence_coverage", "aggregates_correct", "prohibited_language_claims",
           "unsupported_inference_hits", "repaired_runs", "fallback_runs", "error_runs",
           "latency_median_s", "llm_calls"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--systems", nargs="+", default=list(SYSTEMS), choices=list(SYSTEMS))
    parser.add_argument("--cases", nargs="+", default=None)
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--rescore", type=Path, default=None,
                        help="re-parse and re-score the drafts of an earlier run (no LLM calls)")
    parser.add_argument("--pause", type=float, default=0.0,
                        help="seconds to wait after each LLM draft (helps with free-tier rate limits)")
    args = parser.parse_args()

    settings = get_settings()
    if args.rescore:
        return rescore(args.rescore, settings)
    cases = args.cases or [p.name for p in list_case_dirs(settings.dataset_dir)]
    systems = [s for s in args.systems if s == "B0" or is_configured(settings)]
    skipped = sorted(set(args.systems) - set(systems))
    if skipped:
        print(f"No LLM configured: skipping {', '.join(skipped)}. "
              "Set LLM_PROVIDER in .env (or LLM_PROVIDER=mock to test offline).")

    provider = settings.llm_provider or "none"
    run_id = f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}-{provider}"
    out_dir = Path(__file__).resolve().parent / "runs" / run_id
    (out_dir / "drafts").mkdir(parents=True)

    rows = []
    for case_id in cases:
        gold = load_gold(settings.dataset_dir, case_id)
        for system in systems:
            for rep in range(args.repeats):
                try:
                    draft = generate_draft(case_id, system, settings=settings)
                except LLMError as exc:
                    print(f"{case_id} {system}: {exc}")
                    continue
                row = score_draft(draft, gold) | {"repeat": rep + 1}
                rows.append(row)
                if args.pause and draft.llm_calls:
                    time.sleep(args.pause)
                (out_dir / "drafts" / f"{draft.draft_id}.json").write_text(
                    json.dumps(draft.as_dict(), indent=2, default=str))
                print(f"{case_id} {system} r{rep + 1}: supported={row['supported_rate']} "
                      f"gaps tp/fp/fn={row['gap_tp']}/{row['gap_fp']}/{row['gap_fn']}")

    write_outputs(out_dir, rows, settings, provider, cases, systems, args.repeats, args.pause)


def rescore(run_dir: Path, settings):
    from sar_assistant.drafting import Draft, reparse_draft
    from sar_assistant.review import _validator_for
    old = json.loads((run_dir / "summary.json").read_text())["meta"]
    rows = []
    for path in sorted((run_dir / "drafts").glob("*.json")):
        draft = Draft.from_dict(json.loads(path.read_text()))
        draft = reparse_draft(draft, _validator_for(draft))
        rows.append(score_draft(draft, load_gold(settings.dataset_dir, draft.case_id)) | {"repeat": 1})
        path.write_text(json.dumps(draft.as_dict(), indent=2, default=str))
    out_dir = run_dir
    write_outputs(out_dir, rows, settings, old["provider"], old["cases"], old["systems"],
                  old["repeats"], old.get("pause_s", 0), model=old["model"], rescored=True)


def write_outputs(out_dir, rows, settings, provider, cases, systems, repeats, pause,
                  model=None, rescored=False):
    model = model or settings.llm_model
    if not rows:
        print("No runs completed.")
        return
    with (out_dir / "case_results.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    summary = summarize(rows)
    run_id = out_dir.name
    meta = {"run_id": run_id, "provider": provider, "model": model,
            "mock": provider == "mock", "cases": cases, "systems": systems,
            "repeats": repeats, "python": platform.python_version(),
            "machine": platform.platform(), "top_k": settings.top_k, "pause_s": pause,
            "rescored_at": datetime.now(timezone.utc).isoformat(timespec="seconds") if rescored else None}
    (out_dir / "summary.json").write_text(json.dumps({"meta": meta, "summary": summary}, indent=2))

    lines = [f"# Evaluation run {run_id}", ""]
    if provider == "mock":
        lines += ["**MOCK LLM: these numbers test the pipeline only and are not model results.**", ""]
    lines += [f"Provider/model: {provider} / {model or 'n/a'}; cases: {len(cases)}; "
              f"repeats: {repeats}{' (rescored with current parser)' if rescored else ''}. Automated proxies; human claim labels are still required.", "",
              "| Metric | " + " | ".join(summary) + " |", "|---|" + "---|" * len(summary)]
    for m in METRICS:
        lines.append(f"| {m} | " + " | ".join(str(summary[s][m]) for s in summary) + " |")
    for kind in ("gap_detection", "conflict_detection"):
        for k in ("precision", "recall", "f1"):
            lines.append(f"| {kind} {k} | " + " | ".join(str(summary[s][kind][k]) for s in summary) + " |")
    (out_dir / "summary.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"\nSaved to {out_dir}")


if __name__ == "__main__":
    main()
