"""B0: deterministic template draft built from an evidence packet (no LLM).

Works on the packet's JSON form so the offline mock LLM can reuse it.
"""

from decimal import Decimal
from typing import Dict, List

SECTIONS = [
    ("reason_for_review", "Documented reason for review"),
    ("customer_profile", "Relevant customer profile"),
    ("chronological_activity", "Chronological activity"),
    ("recorded_actions", "Observations and actions recorded in notes"),
    ("unresolved_information", "Unresolved information and conflicts"),
]
SECTION_TITLES = dict(SECTIONS)


def _money(currency: str, amount: str) -> str:
    return f"{currency} {Decimal(amount):,.2f}"


def _tx_sentence(t: Dict) -> str:
    direction = "incoming" if t["direction"] == "in" else "outgoing"
    party = (f"{'from' if t['direction'] == 'in' else 'to'} {t['counterparty']}"
             if t["counterparty"] else "with no counterparty recorded")
    when = t["date"] + (" (date only; time not recorded)" if t["precision"] == "date" else "")
    money = _money(t["currency"], t["amount"])
    status = t["status"]
    if status == "completed":
        return f"On {when}, a completed {direction} transaction of {money} {party} was recorded."
    if status == "attempted":
        return f"On {when}, an attempted {direction} transaction of {money} {party} was recorded; it did not post."
    if status == "cancelled":
        return f"On {when}, a cancelled {direction} transaction of {money} {party} was recorded."
    if status == "duplicate":
        return (f"On {when}, a row for {money} {party} is marked as a duplicate of "
                f"{t['related_transaction_id']} and is excluded from totals.")
    if status == "reversal":
        return (f"On {when}, a {direction} reversal of {money} {party} is linked to "
                f"{t['related_transaction_id']}; both are excluded from totals.")
    return f"On {when}, a {status} {direction} transaction of {money} {party} was recorded."


def build_claims(packet: Dict) -> List[Dict]:
    """Return claims as dicts: section, text, claim_type, evidence_ids."""
    ev = {e["id"]: e for e in packet["evidence"]}
    injected = {i for r in packet.get("review_items", []) if r["kind"] == "instruction"
                for i in r["evidence_ids"]}
    claims: List[Dict] = []

    def add(section, text, kind, ids):
        claims.append({"section": section, "text": text, "claim_type": kind, "evidence_ids": ids})

    for eid, e in ev.items():
        if e["type"] == "alert":
            statement = e["text"].split("statement:", 1)[-1].strip().rstrip(".")
            text = (f"{statement}." if statement.lower().startswith("the alert")
                    else f"The alert records: {statement}.")
            add("reason_for_review", text, "attributed_observation", [eid])
        if e["type"] == "profile":
            add("customer_profile", f"The customer profile lists {e['text'].split(':', 1)[1].strip()}.",
                "context", [eid])

    for t in packet.get("timeline", []):
        if t["source_id"] in ev:
            add("chronological_activity", _tx_sentence(t), "fact", [t["source_id"]])
    for c in packet.get("calculations", []):
        label = "incoming" if c["direction"] == "in" else "outgoing"
        add("chronological_activity",
            f"Completed {label} activity in {c['currency']} totals {_money(c['currency'], c['amount'])} "
            f"across {c['count']} transaction(s).", "calculation",
            [c["calculation_id"]] + c["transaction_ids"])

    for eid, e in ev.items():
        if e["type"] != "note" or eid in injected:
            continue
        role = e.get("author_role", "author")
        body = e["text"].split("): ", 1)[-1].strip()
        add("recorded_actions", f'The {role.lower()} noted: "{body}"', "attributed_observation", [eid])

    for r in packet.get("review_items", []):
        kind = "gap" if r["kind"] == "gap" else ("contradiction" if r["kind"] in
                                                ("conflict", "correction") else "flag")
        text = r["question"]
        if r["kind"] == "gap" and text.startswith("Open item recorded in the note: "):
            text = "Open item: " + text.split(": ", 1)[1]
        add("unresolved_information", text, kind, r["evidence_ids"])
    return claims
