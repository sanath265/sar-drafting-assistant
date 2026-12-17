"""Chronological timeline built from validated transaction rows.

Every row is kept, whatever its status. Rows sharing a calendar day where at
least one has date-only precision have no established order; they are
grouped and flagged instead of being silently ordered.
"""

from dataclasses import dataclass, asdict
from typing import List

from .cases import Case, readable_date

STATUS_LABELS = {
    "completed": "completed",
    "attempted": "attempted (did not post)",
    "cancelled": "cancelled",
    "duplicate": "duplicate source row (excluded from totals)",
    "reversal": "reversal (it and the reversed row are excluded from totals)",
}


@dataclass
class TimelineEntry:
    position: int
    source_id: str
    date: str
    timestamp: str
    precision: str
    direction: str
    amount: str
    currency: str
    counterparty: str
    status: str
    status_label: str
    related_transaction_id: str
    in_totals: bool
    order_uncertain: bool
    instrument: str = ""
    channel: str = ""
    location: str = ""

    def as_dict(self) -> dict:
        return asdict(self)


def build_timeline(case: Case) -> List[TimelineEntry]:
    reversed_ids = {t.related_transaction_id for t in case.transactions
                    if t.status == "reversal" and t.related_transaction_id}
    rows = sorted(case.transactions, key=lambda t: (t.timestamp[:10], t.timestamp, t.transaction_id))

    by_day = {}
    for tx in rows:
        by_day.setdefault(tx.timestamp[:10], []).append(tx)
    uncertain_days = {day for day, txs in by_day.items()
                      if len(txs) > 1 and any(t.timestamp_precision == "date" for t in txs)}

    entries = []
    for position, tx in enumerate(rows, 1):
        entries.append(TimelineEntry(
            position=position, source_id=tx.transaction_id,
            date=readable_date(tx.timestamp), timestamp=tx.timestamp,
            precision=tx.timestamp_precision, direction=tx.direction,
            amount=f"{tx.amount:.2f}", currency=tx.currency,
            counterparty=tx.counterparty or "",
            status=tx.status, status_label=STATUS_LABELS.get(tx.status, tx.status),
            related_transaction_id=tx.related_transaction_id or "",
            in_totals=tx.status == "completed" and tx.transaction_id not in reversed_ids,
            order_uncertain=tx.timestamp[:10] in uncertain_days,
            instrument=tx.instrument,
            channel=tx.channel,
            location=tx.location,
        ))
    return entries
