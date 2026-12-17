"""Build the SAR development dataset with the Python standard library."""

import argparse
import csv
import json
from collections import defaultdict
from datetime import date, time, timedelta
from decimal import Decimal
from pathlib import Path

SOURCE = Path(__file__).resolve().parent / "scenarios.json"
START = date(2026, 3, 1)
CENT = Decimal("0.01")
STATUSES = {"completed", "attempted", "cancelled", "duplicate", "reversal"}
FIELDS = [
    "transaction_id", "timestamp", "timestamp_precision", "direction", "amount",
    "currency", "counterparty", "status", "related_transaction_id",
]
BANKING_FIELDS = ["instrument", "channel", "location"]


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def timestamp(value):
    day, separator, clock = value.partition("@")
    date_only = day.endswith("d")
    calendar_day = START + timedelta(days=int(day.rstrip("d")) - 1)
    if date_only:
        if separator:
            raise ValueError(f"Date-only value cannot carry a time: {value}")
        return calendar_day.isoformat(), "date"
    minute = time.fromisoformat(clock if separator else "12:00")
    return f"{calendar_day.isoformat()}T{minute.isoformat(timespec='seconds')}Z", "second"


def parse_transactions(lines):
    rows = []
    for number, line in enumerate(lines, 1):
        day, direction, raw_amount, counterparty, *options = line.split("|")
        if len(options) > 3:
            raise ValueError(f"Unexpected transaction fields: {line}")
        status, currency, related = (options + [""] * (3 - len(options)))
        status, currency = status or "completed", currency or "USD"
        amount = Decimal(raw_amount)
        if (
            direction not in {"in", "out"} or status not in STATUSES
            or len(currency) != 3 or not currency.isupper()
            or not amount.is_finite() or amount <= 0 or amount != amount.quantize(CENT)
            or bool(related) != (status in {"duplicate", "reversal"})
        ):
            raise ValueError(f"Invalid transaction: {line}")
        when, precision = timestamp(day)
        rows.append(dict(zip(FIELDS, [
            f"TX{number:03d}", when, precision, direction, f"{amount:.2f}", currency,
            counterparty, status, related,
        ])))
    return rows


def expected_totals(rows):
    by_id = {row["transaction_id"]: row for row in rows}
    reversed_ids = set()
    for row in rows:
        related = row["related_transaction_id"]
        if not related:
            continue
        original = by_id.get(related)
        if not original or original["status"] != "completed":
            raise ValueError(f"Link must identify an original completed row: {row}")
        if any(row[field] != original[field] for field in ("amount", "currency", "counterparty")):
            raise ValueError(f"Linked rows must agree on amount, currency and counterparty: {row}")
        if row["status"] == "reversal":
            if row["direction"] == original["direction"] or related in reversed_ids:
                raise ValueError(f"Invalid full reversal: {row}")
            reversed_ids.add(related)
        elif any(row[field] != original[field] for field in ("direction", "timestamp", "timestamp_precision")):
            raise ValueError(f"Duplicate row disagrees with the original: {row}")
    by_bucket = defaultdict(list)
    for row in rows:
        if row["status"] == "completed" and row["transaction_id"] not in reversed_ids:
            by_bucket[row["currency"], row["direction"]].append(row)
    return [
        {
            "calculation_id": f"CALC{index:03d}",
            "policy": "settled_activity_after_full_reversals_v1",
            "currency": currency,
            "direction": direction,
            "count": len(members),
            "amount": f"{sum(Decimal(row['amount']) for row in members):.2f}",
            "transaction_ids": [row["transaction_id"] for row in members],
        }
        for index, ((currency, direction), members) in enumerate(sorted(by_bucket.items()), 1)
    ]


def annotations(entries, prefix, registry, text_field):
    results = []
    for index, (refs, description) in enumerate(entries, 1):
        evidence_ids = refs.split(",")
        if not evidence_ids or set(evidence_ids).difference(registry):
            raise ValueError(f"Unknown evidence references: {refs}")
        results.append({
            "id": f"{prefix}{index:03d}",
            text_field: description,
            "evidence_ids": evidence_ids,
        })
    return results


def write_case(output, case_id, category, spec):
    case_dir = output / "cases" / "dev" / case_id
    case_dir.mkdir(parents=True, exist_ok=True)

    rows = parse_transactions(spec["tx"])
    registry = {
        "ALERT001": {"file": "case.json", "json_pointer": "/alert"},
        "PROFILE001": {"file": "case.json", "json_pointer": "/customer"},
    }
    for row in rows:
        tx_id = row["transaction_id"]
        registry[tx_id] = {"file": "transactions.csv", "transaction_id": tx_id}
    tx_details = spec.get("transaction_details", {})
    if set(tx_details).difference(row["transaction_id"] for row in rows):
        raise ValueError(f"{case_id}: transaction details reference an unknown row")
    for row in rows:
        details = tx_details.get(row["transaction_id"], {})
        if set(details).difference(BANKING_FIELDS):
            raise ValueError(f"{case_id}: unknown banking fields in {row['transaction_id']}")
        row.update(details)
    for index, (day, author, body) in enumerate(spec["notes"], 1):
        note_id = f"NOTE{index:03d}"
        when, precision = timestamp(day)
        note_path = case_dir / "notes" / f"{note_id}.txt"
        note_path.parent.mkdir(exist_ok=True)
        note_path.write_text(body + "\n", encoding="utf-8")
        registry[note_id] = {
            "file": f"notes/{note_path.name}", "author_role": author,
            "timestamp": when, "timestamp_precision": precision,
        }

    name, segment, expected = spec["profile"]
    account = {"account_id": f"{case_id}-A01", **spec.get("account", {})}
    if "account" in spec:
        registry["ACCOUNT001"] = {"file": "case.json", "json_pointer": "/account"}
    observations = {}
    for number, (refs, statement) in enumerate(spec.get("observations", []), 1):
        source_id = f"OBS{number:03d}"
        ids = refs.split(",")
        if set(ids).difference(registry) or any(ref.startswith("OBS") for ref in ids):
            raise ValueError(f"{case_id}: invalid observation sources: {refs}")
        observations[source_id] = {"statement": statement, "evidence_ids": ids}
        registry[source_id] = {"file": "case.json", "json_pointer": f"/observations/{source_id}"}
    write_json(case_dir / "case.json", {
        "schema_version": "0.2" if tx_details or observations or "account" in spec else "0.1",
        "synthetic": True,
        "case_id": case_id,
        "alert": {"statement": spec["alert"], **spec.get("alert_details", {})},
        "customer": {"display_name": name, "segment": segment, "documented_activity": expected},
        "account": account,
        **({"observations": observations} if observations else {}),
        "source_registry": registry,
    })
    with (case_dir / "transactions.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, FIELDS + (BANKING_FIELDS if tx_details else []), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    write_json(output / "gold" / "dev" / f"{case_id}.json", {
        "case_id": case_id,
        "annotation_status": "draft_pending_human_review",
        "expected_aggregates": expected_totals(rows),
        "required_facts": annotations(spec["facts"], "FACT", registry, "statement"),
        "information_gaps": annotations(spec.get("gaps", []), "GAP", registry, "question"),
        "conflicts_or_corrections": annotations(spec.get("conflicts", []), "CON", registry, "description"),
        "unsupported_inferences": spec.get("exclude", []),
    })
    return {
        "case_id": case_id,
        "family_id": case_id,
        "title": spec["title"],
        "stratum": category,
        "split": "dev",
        "input": f"cases/dev/{case_id}",
        "gold": f"gold/dev/{case_id}.json",
        "transaction_rows": len(rows),
        "notes": len(spec["notes"]),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=SOURCE.parent / "dataset")
    args = parser.parse_args()
    if args.output.exists() and (not args.output.is_dir() or any(args.output.iterdir())):
        parser.error("--output must point to a new or empty directory")

    scenarios = json.loads(SOURCE.read_text(encoding="utf-8"))
    manifest = []
    case_ids = set()
    for category, cases in scenarios.items():
        for spec in cases:
            case_id = spec["id"]
            if case_id in case_ids:
                raise ValueError(f"Repeated case ID: {case_id}")
            case_ids.add(case_id)
            manifest.append(write_case(args.output, case_id, category, spec))
    write_json(args.output / "manifest.json", {
        "dataset_version": "0.2", "synthetic": True,
        "case_count": len(manifest), "cases": manifest,
    })
    print(f"Wrote {len(manifest)} development cases to {args.output}")


if __name__ == "__main__":
    main()
