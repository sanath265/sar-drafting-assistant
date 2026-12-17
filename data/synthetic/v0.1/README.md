# SAR drafting development dataset

Version 0.2 contains 33 fictional development case bundles for the Explainable NLP Assistant for Suspicious Activity Report Drafting. The original 30 case IDs remain available. The cases support local ingestion, evidence lookup, deterministic calculations, narrative drafting and validation.

| Scenario category | Cases |
| --- | --- |
| Repeated credits followed by outgoing transfers | DEV-001 to DEV-005 |
| Activity different from the customer profile | DEV-006 to DEV-010 |
| Ambiguous purposes or counterparties | DEV-011 to DEV-015 |
| Documented benign explanations | DEV-016 to DEV-020 |
| Missing identities, purposes or times | DEV-021 to DEV-025 |
| Contradictions, corrections, duplicates and reversals | DEV-026 to DEV-030 |
| Bank investigation examples | DEV-031 to DEV-033 |

## Open a case

Start with `dataset/cases/dev/DEV-001/`. Its `case.json` holds the alert, customer, account and case-local source registry. Its `transactions.csv` contains the USD 4,000 and USD 3,500 credits and the USD 7,000 outgoing transfer. Its `notes/NOTE001.txt` records the investigator's request for an invoice.

The corresponding `dataset/gold/dev/DEV-001.json` records expected economic totals of USD 7,500 incoming and USD 7,000 outgoing, required facts, supporting evidence identifiers and the open question about the invoice. Load only the individual case directory as model or retrieval input. Use the corresponding gold file to score outputs. The root manifest is a developer index and contains labels and paths for locating both directories.

## Bank investigation examples

| Case | What to look for |
| --- | --- |
| DEV-031 | The investigator compares cash activity with expected ACH receipts. The wire follows the cash deposits. The customer's explanation is attributed and still needs records. |
| DEV-032 | An internal control review links a small manual adjustment to an employee credential and a related payee. The source authorization and identity of the person who used the credential are unresolved. |
| DEV-033 | A freight provider disputes changed payment instructions. The wire was attempted and never posted. A callback and a request for further records are documented. |
| DEV-016 | An insurance reimbursement has a documented explanation and provides a comparison case. |

`ACCOUNT001` identifies account context when supplied. `OBSnnn` identifies an attributed investigator observation with supporting case-local IDs. In the extended CSV, `instrument` is the payment mechanism, `channel` is how it was initiated or recorded, and `location` is the documented branch location or payment geography. Blank fields represent information unavailable in the case. Transaction status and the aggregation policy still govern whether a row is counted.

The examples use the structure in [FinCEN’s public depository institution narratives](https://www.fincen.gov/system/files/shared/sarnarrcompletguidfinal_112003.pdf#page=15) and [FFIEC Appendix L](https://bsaaml.ffiec.gov/manual/Appendices/13). They are original fictional cases for practicing paragraph drafting.

Under 31 CFR § 1020.320(a)(2), the mandatory bank rule requires a conducted or attempted transaction or covered activity aggregating at least USD 5,000 and a specified basis for suspicion. The rule also permits voluntary reporting of relevant suspicious transactions. OCC rules for national banks and OCC-licensed federal branches and agencies have distinct criteria for insider abuse at any amount and for certain federal criminal violations. The thresholds for those violations are USD 5,000 with an identifiable suspect and USD 25,000 without regard to whether a suspect can be identified. Interagency guidance explains that proximity to the currency transaction reporting threshold alone is insufficient to establish potential evasion. The dataset records investigation facts and gaps. [31 CFR § 1020.320](https://www.ecfr.gov/current/title-31/subtitle-B/chapter-X/part-1020/subpart-C/section-1020.320) · [12 CFR § 21.11](https://www.govinfo.gov/content/pkg/CFR-2026-title12-vol1/xhtml/CFR-2026-title12-vol1-part21.html) · [Interagency SAR FAQs](https://www.fincen.gov/system/files/2025-10/SAR-FAQs-October-2025.pdf)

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
