"""Build the reviewer-visible paragraphs from independently checked claims."""

from itertools import groupby

from .template import SECTIONS, SECTION_TITLES


def is_review_question(claim):
    return claim.section == "unresolved_information" or (
        claim.claim_type in ("gap", "flag") and claim.text.rstrip(". ").endswith("?")
    )


def narrative_paragraphs(claims):
    narrative = [claim for claim in claims
                 if claim.review != "rejected" and not is_review_question(claim)]
    order = {section: index for index, (section, _) in enumerate(SECTIONS)}
    narrative.sort(key=lambda claim: order.get(claim.section, len(order)))
    paragraphs = []
    for section, group in groupby(narrative, key=lambda claim: claim.section):
        claims_in_section = list(group)
        size = 5 if section == "chronological_activity" else len(claims_in_section)
        for offset in range(0, len(claims_in_section), size):
            paragraphs.append({
                "heading": SECTION_TITLES.get(section, "") if offset == 0 else "",
                "claim_ids": [claim.claim_id for claim in claims_in_section[offset:offset + size]],
            })
    return paragraphs
