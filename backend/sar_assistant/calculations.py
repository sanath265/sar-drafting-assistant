"""Deterministic transaction totals. The LLM never computes amounts.

Policy `settled_activity_after_full_reversals_v1` (matches the dataset README):
count completed rows by currency and direction; exclude attempted, cancelled
and duplicate rows; exclude both a reversal row and the completed row it
reverses. No currency conversion. Empty buckets are omitted.
"""

from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal
from typing import List

from .cases import Case

POLICY = "settled_activity_after_full_reversals_v1"


@dataclass
class Calculation:
    calculation_id: str
    policy: str
    currency: str
    direction: str
    count: int
    amount: Decimal
    transaction_ids: List[str]

    def describe(self) -> str:
        label = "incoming" if self.direction == "in" else "outgoing"
        return (f"{self.calculation_id}: total completed {label} activity = "
                f"{self.currency} {self.amount:,.2f} across {self.count} transaction(s) "
                f"[{', '.join(self.transaction_ids)}], computed with policy {self.policy} "
                f"(excludes attempted, cancelled, duplicate and fully reversed rows).")

    def as_dict(self) -> dict:
        return {
            "calculation_id": self.calculation_id, "policy": self.policy,
            "currency": self.currency, "direction": self.direction,
            "count": self.count, "amount": f"{self.amount:.2f}",
            "transaction_ids": self.transaction_ids,
        }


def compute_totals(case: Case) -> List[Calculation]:
    reversed_ids = {t.related_transaction_id for t in case.transactions
                    if t.status == "reversal" and t.related_transaction_id}
    buckets = defaultdict(list)
    for tx in case.transactions:
        if tx.status == "completed" and tx.transaction_id not in reversed_ids:
            buckets[(tx.currency, tx.direction)].append(tx)

    order = {"in": 0, "out": 1}
    results = []
    for number, key in enumerate(sorted(buckets, key=lambda k: (k[0], order.get(k[1], 9))), 1):
        rows = buckets[key]
        results.append(Calculation(
            calculation_id=f"CALC{number:03d}", policy=POLICY,
            currency=key[0], direction=key[1], count=len(rows),
            amount=sum((t.amount for t in rows), Decimal("0")),
            transaction_ids=[t.transaction_id for t in rows]))
    return results
