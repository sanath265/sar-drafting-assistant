"""Generate one draft from the terminal and print its claims or Markdown export.

Example: python scripts/draft.py DEV-027 --system P --markdown
"""
import argparse

import _path  # noqa: F401
from sar_assistant import export
from sar_assistant.drafting import SYSTEMS, generate_draft

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("case_id")
    parser.add_argument("--system", default="P", choices=list(SYSTEMS))
    parser.add_argument("--markdown", action="store_true")
    args = parser.parse_args()
    draft = generate_draft(args.case_id, args.system)
    if args.markdown:
        print(export.to_markdown(draft))
    else:
        for c in draft.claims:
            print(f"{c.claim_id} [{c.status}] {c.text} {c.evidence_ids}")
            for issue in c.issues:
                print(f"    ! {issue}")
        print(draft.status_counts, draft.errors or "")
