"""Ask a question about one case from the terminal.

Example: python scripts/ask.py DEV-001 "What information is still missing?"
"""
import argparse
import json

import _path  # noqa: F401
from sar_assistant.rag import answer_question

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("case_id")
    parser.add_argument("question")
    parser.add_argument("--top-k", type=int, default=None)
    parser.add_argument("--json", action="store_true", help="print the full result as JSON")
    args = parser.parse_args()
    result = answer_question(args.case_id, args.question, top_k=args.top_k)
    if args.json:
        print(json.dumps(result.as_dict(), indent=2, default=str))
        raise SystemExit
    print("Retrieved evidence:")
    for hit in result.evidence:
        print(f"  [{hit['source_id']}] d={hit['distance']}  {hit['text']}")
    print("Deterministic totals:")
    for calc in result.calculations:
        print(f"  {calc['calculation_id']}: {calc['direction']} {calc['currency']} {calc['amount']} "
              f"{calc['transaction_ids']}")
    print()
    if result.answer:
        print(result.answer)
        print(f"\nCited: {result.cited_ids}  invalid: {result.invalid_citations}  "
              f"uncited sentences: {result.uncited_sentences}  ({result.llm}, {result.latency_s}s)")
    else:
        print(result.error)
    print(result.label)
