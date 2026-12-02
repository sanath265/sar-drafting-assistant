# SAR drafting development dataset

Version 0.1 contains 30 fictional development case bundles for the Explainable NLP Assistant for Suspicious Activity Report Drafting. The cases support local ingestion, evidence lookup, deterministic calculations, narrative drafting and validation. Everything is included as local files.

| Scenario category | Cases |
| --- | --- |
| Repeated credits followed by outgoing transfers | DEV-001 to DEV-005 |
| Activity different from the customer profile | DEV-006 to DEV-010 |
| Ambiguous purposes or counterparties | DEV-011 to DEV-015 |
| Documented benign explanations | DEV-016 to DEV-020 |
| Missing identities, purposes or times | DEV-021 to DEV-025 |
| Contradictions, corrections, duplicates and reversals | DEV-026 to DEV-030 |

## Open a case

Start with `dataset/cases/dev/DEV-001/`. Its `case.json` holds the alert, customer, account and case-local source registry. Its `transactions.csv` contains the USD 4,000 and USD 3,500 credits and the USD 7,000 outgoing transfer. Its `notes/NOTE001.txt` records the investigator's request for an invoice.

The corresponding `dataset/gold/dev/DEV-001.json` records expected economic totals of USD 7,500 incoming and USD 7,000 outgoing, required facts, supporting evidence identifiers and the open question about the invoice. Load only the individual case directory as model or retrieval input. Use the corresponding gold file to score outputs. The root manifest is a developer index and contains labels and paths for locating both directories.

## Rebuild locally

The data is ready to use. To regenerate an identical copy from `scenarios.json`, run the command below with Python 3.8 or later. The destination must be new or empty.

```bash
python3 generate.py --output rebuilt_dataset
```

## Interpret and check the annotations

- Treat each `required_facts` entry as a reference assertion and its cited identifiers as one supporting set. Accept different wording when the facts and attribution agree. The expected aggregates are also reference assertions.
- Resolve an evidence ID within its case. Alert and profile references use JSON pointers. Transaction references use a CSV record ID. Note references point to the full text of a single note. Preserve the stated speaker and context when quoting a note.
- Parse CSV amounts as decimals, treat a blank counterparty as missing, and keep date-only values at date precision. Rows on the same date with date-only precision have no established intraday order.
- The supplied aggregate policy counts completed economic activity by currency and direction. It excludes cancelled and attempted records, duplicate source rows, and both ends of a linked full reversal. The timeline still retains every row and its status. Empty buckets are omitted. Apply no currency conversion. Partial reversals and exchange rates fall outside this fixture policy.
- Score open questions and contradictory notes separately. A correction can resolve a conflict. For `DEV-029`, the later note explicitly supersedes the earlier note. `unsupported_inferences` lists candidate statements for negative checks.
- Review each gold file against the inputs before using scores in the dissertation. The annotations are first-pass references pending independent human review. The package supplies development cases only. Keep any future variant of one of these families in development, and author disjoint validation and held-out families before final evaluation.
