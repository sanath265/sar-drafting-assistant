"""Load synthetic case bundles and resolve their case-local source identifiers.

Only the case directory is read. Gold annotations live elsewhere and are never
loaded here, so they cannot leak into retrieval or prompts.
"""

import csv
import json
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Dict, List, Optional


class CaseError(ValueError):
    """Raised when a case bundle fails validation."""


@dataclass
class Transaction:
    transaction_id: str
    timestamp: str
    timestamp_precision: str
    direction: str
    amount: Decimal
    currency: str
    counterparty: Optional[str]
    status: str
    related_transaction_id: Optional[str]
    instrument: str = ""
    channel: str = ""
    location: str = ""


@dataclass
class Evidence:
    """One citable unit of case evidence."""

    source_id: str
    source_type: str  # alert | profile | account | transaction | note
    text: str
    meta: Dict[str, str] = field(default_factory=dict)


@dataclass
class Case:
    case_id: str
    raw: dict
    transactions: List[Transaction]
    notes: Dict[str, str]
    path: Path

    @property
    def registry(self) -> dict:
        return self.raw["source_registry"]


def _resolve_pointer(document: dict, pointer: str):
    node = document
    for part in pointer.lstrip("/").split("/"):
        if not part:
            continue
        node = node[part.replace("~1", "/").replace("~0", "~")]
    return node


def load_case(case_dir: Path) -> Case:
    case_dir = Path(case_dir)
    raw = json.loads((case_dir / "case.json").read_text(encoding="utf-8"))
    if not raw.get("synthetic"):
        raise CaseError(f"{case_dir}: only synthetic case bundles are accepted")
    for key in ("case_id", "alert", "customer", "source_registry"):
        if key not in raw:
            raise CaseError(f"{case_dir}: missing required field '{key}'")

    transactions: List[Transaction] = []
    seen = set()
    tx_path = case_dir / "transactions.csv"
    if tx_path.exists():
        with tx_path.open(newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                tx_id = row["transaction_id"]
                if tx_id in seen:
                    raise CaseError(f"{case_dir}: duplicate transaction_id {tx_id}")
                seen.add(tx_id)
                try:
                    amount = Decimal(row["amount"])
                except InvalidOperation as exc:
                    raise CaseError(f"{case_dir}: bad amount for {tx_id}") from exc
                transactions.append(Transaction(
                    transaction_id=tx_id,
                    timestamp=row["timestamp"],
                    timestamp_precision=row["timestamp_precision"],
                    direction=row["direction"],
                    amount=amount,
                    currency=row["currency"],
                    counterparty=row["counterparty"] or None,
                    status=row["status"],
                    related_transaction_id=row["related_transaction_id"] or None,
                    instrument=row.get("instrument") or "",
                    channel=row.get("channel") or "",
                    location=row.get("location") or "",
                ))

    notes: Dict[str, str] = {}
    for source_id, entry in raw["source_registry"].items():
        if source_id.startswith("NOTE"):
            notes[source_id] = (case_dir / entry["file"]).read_text(encoding="utf-8").strip()

    return Case(case_id=raw["case_id"], raw=raw, transactions=transactions,
                notes=notes, path=case_dir)


def list_case_dirs(dataset_dir: Path, split: str = "dev") -> List[Path]:
    return sorted(p for p in (Path(dataset_dir) / "cases" / split).iterdir()
                  if (p / "case.json").exists())


def readable_date(stamp: str) -> str:
    """'2026-03-07T12:00:00Z' -> '7 March 2026' so text queries like 'March 7' match."""
    try:
        day = date.fromisoformat(stamp[:10])
    except ValueError:
        return stamp
    return f"{day.day} {day.strftime('%B %Y')}"


def describe_transaction(tx: Transaction) -> str:
    direction = "Incoming" if tx.direction == "in" else "Outgoing"
    if tx.timestamp_precision == "date":
        when = f"{readable_date(tx.timestamp)} (date only, time unknown)"
    else:
        when = f"{readable_date(tx.timestamp)} ({tx.timestamp})"
    counterparty = tx.counterparty or "[counterparty missing]"
    text = (f"{direction} transaction {tx.transaction_id} on {when}: "
            f"{tx.currency} {tx.amount:,.2f}, counterparty {counterparty}, status {tx.status}")
    if tx.related_transaction_id:
        text += f", related to {tx.related_transaction_id}"
    for name in ("instrument", "channel", "location"):
        if value := getattr(tx, name):
            text += f", {name} {value}"
    return text + "."


def case_evidence(case: Case) -> List[Evidence]:
    """Turn a case bundle into citable evidence units keyed by registry ID."""
    items: List[Evidence] = []
    tx_by_id = {t.transaction_id: t for t in case.transactions}
    for source_id, entry in case.registry.items():
        if "json_pointer" in entry:
            value = _resolve_pointer(case.raw, entry["json_pointer"])
            kind = entry["json_pointer"].strip("/").split("/")[0]
            if kind == "customer":
                kind = "profile"
            if kind == "observations":
                items.append(Evidence(source_id, "observation",
                                      f"Investigator observation: {value['statement']}",
                                      {"evidence_ids": ", ".join(value["evidence_ids"])}))
                continue
            if isinstance(value, dict):
                body = "; ".join(f"{k.replace('_', ' ')}: {v}" for k, v in value.items())
            else:
                body = str(value)
            label = {"alert": "Alert", "profile": "Customer profile"}.get(kind, kind.title())
            items.append(Evidence(source_id, kind, f"{label}: {body}"))
        elif "transaction_id" in entry:
            tx = tx_by_id.get(entry["transaction_id"])
            if tx is None:
                raise CaseError(f"{case.case_id}: registry {source_id} has no CSV row")
            items.append(Evidence(source_id, "transaction", describe_transaction(tx),
                                  {"timestamp": tx.timestamp, "status": tx.status}))
        elif source_id in case.notes:
            role = entry.get("author_role", "Unknown author")
            stamp = entry.get("timestamp", "unknown time")
            items.append(Evidence(
                source_id, "note",
                f"Case note written by {role} on {readable_date(stamp)} ({stamp}): "
                f"{case.notes[source_id]}",
                {"author_role": role, "timestamp": stamp}))
    return items
