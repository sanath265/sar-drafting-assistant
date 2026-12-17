"""Offline stand-in for an LLM (LLM_PROVIDER=mock).

It reads the machine-readable packet embedded in the prompt and answers
extractively, so the full pipeline (generation -> validation -> repair ->
review -> export -> evaluation) runs without a key or network.

Mock output is for testing plumbing only. Never report it as a model result.
Set MOCK_LLM_FAULTS=1 to inject typical LLM errors (invented ID, wrong amount,
crime assertion, unattributed note) and exercise validation and repair.
"""

import json
import os
import re
from itertools import groupby

from .packet import extract_packet_json
from .template import build_claims

TASK_RE = re.compile(r"TASK:\s*(\w+)")


def _faults(claims):
    claims.append({"section": "chronological_activity",
                   "text": "The customer laundered the incoming funds through the account.",
                   "claim_type": "fact", "evidence_ids": ["TX999"]})
    for c in claims:
        if c["claim_type"] == "calculation":
            c["text"] = re.sub(r"totals (\w+) [\d,]+\.\d\d", r"totals \1 99,999.00", c["text"])
            break
    for c in claims:
        if c["section"] == "recorded_actions":
            c["text"] = c["text"].split(": ", 1)[-1].strip('"')
            break
    return claims


def respond(system: str, user: str) -> str:
    task = (TASK_RE.search(user) or TASK_RE.search(system))
    task = task.group(1) if task else "answer"
    packet = extract_packet_json(user)

    if task == "repair":
        draft = json.loads(user.split("<<<DRAFT_JSON", 1)[1].split("DRAFT_JSON>>>", 1)[0])
        allowed = set(draft["allowed_ids"])
        fixed = []
        for c in draft["claims"]:
            if not c.get("issues"):
                fixed.append(c)
                continue
            ids = [i for i in c["evidence_ids"] if i in allowed]
            text = c["text"]
            if not ids or re.search(r"launder|fraud|crime|criminal|guilty", text, re.I):
                continue  # cannot be repaired from the evidence: drop it
            if "99,999.00" in text:
                continue
            if all(i.startswith("NOTE") for i in ids) and c["claim_type"] not in ("gap", "contradiction") \
                    and not text.startswith("The "):
                text = f'The case note records: "{text}"'
            fixed.append({**c, "text": text, "evidence_ids": ids})
        return json.dumps({"claims": [{k: c[k] for k in ("section", "text", "claim_type",
                                                         "evidence_ids")} for c in fixed]})

    if packet is None:
        return "No evidence packet was supplied, so no answer can be drafted."

    claims = build_claims(packet)
    if os.getenv("MOCK_LLM_FAULTS") == "1":
        claims = _faults(claims)

    if task == "structured_draft":
        return json.dumps({"claims": claims})

    # Free-text narrative (B1/B2) or question answering.
    sentences = []
    for c in claims:
        text = c["text"]
        if c["evidence_ids"]:
            cite = f" [{', '.join(c['evidence_ids'])}]"
            text += cite
        sentences.append((c["section"], text))
    if task == "answer":
        return " ".join(text for _, text in sentences[:8])
    return "\n\n".join(" ".join(text for _, text in group)
                       for _, group in groupby(sentences, key=lambda sentence: sentence[0]))
