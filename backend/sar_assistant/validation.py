"""Claim-level checks. Statuses are operational labels, not truth probabilities.

supported           all hard checks pass and wording overlaps the cited evidence
partially_supported some cited IDs are valid, others are not
unsupported         no valid citation, or a prohibited determination
contradicted        an amount or date conflicts with the cited evidence
needs_review        checks pass mechanically but a reviewer must look
"""

import re
from dataclasses import dataclass, field, asdict
from decimal import Decimal, InvalidOperation
from typing import Dict, List, Optional, Set

from .cases import Case

SUPPORTED = "supported"
PARTIAL = "partially_supported"
UNSUPPORTED = "unsupported"
CONTRADICTED = "contradicted"
NEEDS_REVIEW = "needs_review"
STATUSES = [SUPPORTED, PARTIAL, UNSUPPORTED, CONTRADICTED, NEEDS_REVIEW]

# Claim types that do not need a citation of their own.
NON_MATERIAL = {"label", "heading"}

AMOUNT_RE = re.compile(r"\b(USD|EUR|GBP|INR|CAD|AUD)\s?([\d,]+(?:\.\d{1,2})?)\b|\$([\d,]+(?:\.\d{1,2})?)")
MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august",
          "september", "october", "november", "december"]
DATE_RE = re.compile(
    r"\b(?:(\d{1,2})\s+(" + "|".join(MONTHS) + r")|(" + "|".join(MONTHS) + r")\s+(\d{1,2}))\b"
    r"|\b(\d{4})-(\d{2})-(\d{2})\b", re.IGNORECASE)
REPORTING_RE = re.compile(
    r"\b(noted|notes|recorded|records|reported|stated|states|said|says|described|describes|"
    r"according to|wrote|writes|indicated|attributed|flagged|lists|labels|the note)\b",
    re.IGNORECASE)
ROLE_RE = re.compile(
    r"\b(investigator|specialist|analyst|customer|owner|signatory|bookkeeper|purchaser|"
    r"account holder|contact|processor|alert|note|team)\b", re.IGNORECASE)
QUOTED_RE = re.compile(r"\"[^\"]*\"|\u201c[^\u201d]*\u201d")
FIRST_PERSON_RE = re.compile(r"\b(I|my|me|we|our)\b")
FLAG_TYPES = {"gap", "contradiction", "flag"}  # reviewer prompts, not factual assertions


def attributed(text: str) -> bool:
    """True if a note-derived statement names its source and is not raw first-person text."""
    outside = QUOTED_RE.sub(" ", text)
    if FIRST_PERSON_RE.search(outside):
        return False
    lead = " ".join(outside.split()[:8])
    return bool(REPORTING_RE.search(outside) or ROLE_RE.search(lead))


PROHIBITED_RE = re.compile(
    r"\b(launder(?:ed|ing)?|money laundering|fraud(?:ulent)?|criminal|crime|guilty|illegal|"
    r"terroris[mt]|structuring|smurfing|embezzle\w*|committed an offen[cs]e|"
    r"should (?:be )?file|recommend(?:s|ed)? filing|must file|file an? (?:SAR|STR))\b",
    re.IGNORECASE)
STOP = set("the a an of to and or in on for by with was were is are be been as at from that this "
           "it its which who into than then has have had not no".split())


@dataclass
class Claim:
    claim_id: str
    section: str
    text: str
    claim_type: str = "fact"
    evidence_ids: List[str] = field(default_factory=list)
    status: str = NEEDS_REVIEW
    issues: List[str] = field(default_factory=list)
    review: str = "pending"  # pending | accepted | rejected | edited
    review_comment: str = ""

    def as_dict(self) -> dict:
        return asdict(self)


def _amounts(text: str) -> List[tuple]:
    out = []
    for m in AMOUNT_RE.finditer(text):
        cur = m.group(1) or "USD"
        raw = (m.group(2) or m.group(3)).replace(",", "")
        try:
            out.append((cur.upper(), Decimal(raw).quantize(Decimal("0.01"))))
        except InvalidOperation:
            continue
    return out


def _dates(text: str) -> Set[tuple]:
    out = set()
    for m in DATE_RE.finditer(text):
        if m.group(5):
            out.add((int(m.group(6)), int(m.group(7))))
        else:
            day = m.group(1) or m.group(4)
            month = m.group(2) or m.group(3)
            out.add((MONTHS.index(month.lower()) + 1, int(day)))
    return out


def _words(text: str) -> Set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP and len(w) > 2}


class Validator:
    """Validates claims against one case and the packet the model was shown."""

    def __init__(self, case: Case, allowed_ids: Set[str], evidence_text: Dict[str, str],
                 calculations: Optional[List] = None):
        self.case = case
        self.case_ids = set(case.registry) | {c.calculation_id for c in (calculations or [])}
        self.allowed = allowed_ids
        self.text = evidence_text
        self.tx = {t.transaction_id: t for t in case.transactions}
        self.calcs = {c.calculation_id: c for c in (calculations or [])}

    def _evidence_amounts(self, ids: List[str]) -> Set[tuple]:
        out = set()
        for i in ids:
            if i in self.tx:
                out.add((self.tx[i].currency, self.tx[i].amount.quantize(Decimal("0.01"))))
            elif i in self.calcs:
                out.add((self.calcs[i].currency, self.calcs[i].amount.quantize(Decimal("0.01"))))
            if i in self.text:
                out.update(_amounts(self.text[i]))
        return out

    def _evidence_dates(self, ids: List[str]) -> Set[tuple]:
        out = set()
        for i in ids:
            out.update(_dates(self.text.get(i, "")))
            if i in self.calcs:
                for tx_id in self.calcs[i].transaction_ids:
                    out.update(_dates(self.text.get(tx_id, "")))
        return out

    def validate(self, claim: Claim) -> Claim:
        issues: List[str] = []
        ids = list(dict.fromkeys(claim.evidence_ids))
        claim.evidence_ids = ids
        if claim.claim_type in NON_MATERIAL:
            claim.status, claim.issues = SUPPORTED, []
            return claim

        if PROHIBITED_RE.search(claim.text):
            issues.append("Contains a crime determination or filing recommendation, which the "
                          "assistant must not make.")
        foreign = [i for i in ids if i not in self.case_ids]
        outside = [i for i in ids if i in self.case_ids and i not in self.allowed]
        valid = [i for i in ids if i in self.allowed]
        if foreign:
            issues.append(f"Evidence IDs not in this case: {', '.join(foreign)}.")
        if outside:
            issues.append(f"Evidence IDs not in the supplied packet: {', '.join(outside)}.")
        if not ids:
            issues.append("No evidence cited.")

        contradicted = False
        if valid:
            ev_amounts = self._evidence_amounts(valid)
            for amount in _amounts(claim.text):
                if amount not in ev_amounts:
                    contradicted = True
                    issues.append(f"Amount {amount[0]} {amount[1]:,} is not in the cited evidence.")
            ev_dates = self._evidence_dates(valid)
            for month, day in _dates(claim.text):
                if (month, day) not in ev_dates:
                    contradicted = True
                    issues.append(f"Date {MONTHS[month - 1].title()} {day} is not in the cited "
                                  "evidence.")
            investigator_sources_only = all(i.startswith(("NOTE", "OBS")) for i in valid)
            flag = claim.claim_type in FLAG_TYPES
            if investigator_sources_only and not flag and not attributed(claim.text):
                issues.append("Attribute this note or investigator observation to its source.")
            overlap = _words(claim.text) & set().union(*(_words(self.text.get(i, "")) for i in valid))
            claim_words = _words(claim.text)
            if not flag and claim_words and len(overlap) / len(claim_words) < 0.25:
                issues.append("Little wording overlap with the cited evidence; check support.")

        if PROHIBITED_RE.search(claim.text) or not valid:
            status = UNSUPPORTED
        elif contradicted:
            status = CONTRADICTED
        elif foreign or outside:
            status = PARTIAL
        elif issues:
            status = NEEDS_REVIEW
        else:
            status = SUPPORTED
        if claim.claim_type in FLAG_TYPES and not ids:
            status, issues = NEEDS_REVIEW, ["Open question without linked evidence."]
        claim.status, claim.issues = status, issues
        return claim

    def validate_all(self, claims: List[Claim]) -> List[Claim]:
        return [self.validate(c) for c in claims]


def summarize(claims: List[Claim]) -> Dict[str, int]:
    counts = {s: 0 for s in STATUSES}
    for c in claims:
        if c.claim_type not in NON_MATERIAL and c.review != "rejected":
            counts[c.status] = counts.get(c.status, 0) + 1
    return counts
