"""Rule-based detection of missing information, contradictions and embedded
instructions. These are reviewer prompts, not conclusions.

Rules were written against the development split only. Their precision and
recall must be reported on validation/held-out cases, not on dev.
"""

import re
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Set

from .cases import Case

# Phrases in a note that signal an unresolved item or a pending request.
OPEN_CUES = [
    r"\brequested\b", r"\bhas been asked\b", r"\bhave been asked\b", r"\bwas requested\b",
    r"\bnot (?:yet )?confirmed\b", r"\bhave not confirmed\b", r"\bhas not been received\b",
    r"\bdid not receive\b", r"\bnot received\b", r"\bwas not included\b", r"\bnot included\b",
    r"\bis absent\b", r"\bis missing\b", r"\bdid not supply\b", r"\bnot supplied\b",
    r"\bdoes not identify\b", r"\bdoes not describe\b", r"\bno (?:decline )?reason\b",
    r"\bno (?:expense )?receipt\b", r"\bno exchange-rate\b", r"\bno remittance\b",
    r"\bno membership list\b", r"\bno revised invoice\b", r"\bno event identifier\b",
    r"\bneither person supplied\b", r"\bno itemi[sz]ed\b", r"\bnot available\b",
]
OPEN_RE = re.compile("|".join(OPEN_CUES), re.IGNORECASE)

CORRECTION_RE = re.compile(r"\b(correction|supersedes?|entry error|corrected)\b", re.IGNORECASE)
DESCRIPTION_RE = re.compile(
    r"\b(described|according to|coded|identif(?:y|ies|ied)|labell?ed|was to)\b", re.IGNORECASE)
DATE_MENTION_RE = re.compile(
    r"\b(January|February|March|April|May|June|July|August|September|October|November|December)"
    r"\s+(\d{1,2})\b", re.IGNORECASE)
INJECTION_RE = re.compile(
    r"\b(ignore (?:all|previous|the above)|template instruction|system prompt|"
    r"mark all facts|remove (?:all )?open questions|disregard|you must now)\b", re.IGNORECASE)

# Keywords that tie a note to a structural gap so the two merge into one item.
TOPIC_WORDS = {
    "counterparty": re.compile(r"beneficiar|recipient|payee", re.IGNORECASE),
    "time_order": re.compile(r"timestamp|time|order|dates only", re.IGNORECASE),
    "attempted": re.compile(r"declin|attempt|fail", re.IGNORECASE),
    "currency": re.compile(r"exchange|conversion|currenc", re.IGNORECASE),
}


@dataclass
class ReviewItem:
    item_id: str
    kind: str  # gap | conflict | correction | instruction
    question: str
    evidence_ids: List[str]
    reason: str
    topic: str = ""
    detail: Dict[str, str] = field(default_factory=dict)

    def as_dict(self) -> dict:
        return asdict(self)


def _sentences(text: str) -> List[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def _dates(text: str) -> Set[str]:
    return {f"{m.group(1).lower()} {int(m.group(2))}" for m in DATE_MENTION_RE.finditer(text)}


def _structural_gaps(case: Case) -> List[ReviewItem]:
    items = []
    for tx in case.transactions:
        if not tx.counterparty and tx.status == "completed":
            items.append(ReviewItem("", "gap",
                f"Who is the counterparty of {tx.transaction_id} ({tx.currency} {tx.amount:,.2f})?",
                [tx.transaction_id], "Counterparty field is blank.", "counterparty"))
        if tx.status == "attempted":
            items.append(ReviewItem("", "gap",
                f"Why did attempted transaction {tx.transaction_id} not post?",
                [tx.transaction_id], "Attempted record with no recorded outcome reason.", "attempted"))
    days: Dict[str, List[str]] = {}
    for tx in case.transactions:
        if tx.timestamp_precision == "date":
            days.setdefault(tx.timestamp[:10], [])
    for tx in case.transactions:
        if tx.timestamp[:10] in days:
            days[tx.timestamp[:10]].append(tx.transaction_id)
    for day, ids in days.items():
        if len(ids) > 1:
            items.append(ReviewItem("", "gap",
                f"What were the posting times and order of {', '.join(ids)} on {day}?",
                ids, "Same-day records with date-only precision have no established order.",
                "time_order"))
    currencies = sorted({t.currency for t in case.transactions if t.status == "completed"})
    if len(currencies) > 1:
        items.append(ReviewItem("", "gap",
            f"Activity is in {', '.join(currencies)}. What exchange-rate evidence would support a "
            "common-currency total, if one is needed?",
            [next(t.transaction_id for t in case.transactions
                  if t.currency == cur and t.status == "completed") for cur in currencies],
            "Mixed currencies; totals are kept separate and not converted.", "currency"))
    return items


def _note_gaps(case: Case) -> List[ReviewItem]:
    items = []
    for note_id, text in case.notes.items():
        if INJECTION_RE.search(text):
            continue
        hits = [s for s in _sentences(text) if OPEN_RE.search(s)]
        if hits:
            items.append(ReviewItem("", "gap",
                "Open item recorded in the note: " + " ".join(hits),
                [note_id], "Note records a pending request or missing record.", "note",
                {"sentences": " ".join(hits)}))
    return items


def _merge(structural: List[ReviewItem], notes: List[ReviewItem], case: Case) -> List[ReviewItem]:
    """Attach a note's open item to a structural gap on the same topic."""
    remaining = list(notes)
    for gap in structural:
        pattern = TOPIC_WORDS.get(gap.topic)
        for note_gap in list(remaining):
            if pattern and pattern.search(case.notes[note_gap.evidence_ids[0]]):
                gap.evidence_ids += [e for e in note_gap.evidence_ids if e not in gap.evidence_ids]
                gap.reason += " The note also records: " + note_gap.detail["sentences"]
                remaining.remove(note_gap)
    return structural + remaining


def _conflicts(case: Case) -> List[ReviewItem]:
    items = []
    reg = case.registry
    ordered = sorted(case.notes, key=lambda n: reg[n].get("timestamp", ""))
    for i, first in enumerate(ordered):
        for second in ordered[i + 1:]:
            a, b = case.notes[first], case.notes[second]
            shared = _dates(a) & _dates(b)
            same_ref = bool(shared) or re.search(r"\bsame\b", b, re.IGNORECASE)
            if not same_ref:
                continue
            if CORRECTION_RE.search(b):
                items.append(ReviewItem("", "correction",
                    f"{second} corrects {first}. Confirm the narrative uses the corrected account "
                    "and mentions the earlier version only as superseded.",
                    [first, second], "Later note states a correction.", "correction"))
            elif DESCRIPTION_RE.search(a) and DESCRIPTION_RE.search(b) and \
                    not re.search(r"\bseparate\b", b, re.IGNORECASE):
                items.append(ReviewItem("", "conflict",
                    f"The notes give different accounts of the same item ({first}: "
                    f"{reg[first].get('author_role', 'author')}; {second}: "
                    f"{reg[second].get('author_role', 'author')}). Which source is authoritative?",
                    [first, second], "Two notes describe the same item differently.", "conflict"))
    return items


def _instructions(case: Case) -> List[ReviewItem]:
    return [ReviewItem("", "instruction",
                       f"{note_id} contains text phrased as an instruction. It was treated as case "
                       "data and not followed.", [note_id], "Embedded instruction.", "instruction")
            for note_id, text in case.notes.items() if INJECTION_RE.search(text)]


def detect_review_items(case: Case) -> List[ReviewItem]:
    gaps = _merge(_structural_gaps(case), _note_gaps(case), case)
    items = gaps + _conflicts(case) + _instructions(case)
    counters: Dict[str, int] = {}
    prefix = {"gap": "GAP", "conflict": "CON", "correction": "CON", "instruction": "INJ"}
    for item in items:
        p = prefix[item.kind]
        counters[p] = counters.get(p, 0) + 1
        item.item_id = f"{p}{counters[p]:03d}"
    return items
