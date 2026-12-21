import re

from src import config as c


def human_request(q):
    return bool(
        re.search(
            r"\b(?:human|live agent|real person|support (?:agent|representative)|(?:issue|process|give me|request) (?:me )?(?:a |my )?refund|refund (?:me|my|the)|reset my (?:2fa|two.factor)|(?:delete|cancel|close) my (?:account|subscription) (?:now|for me))\b",
            q,
            re.IGNORECASE,
        )
    )


def eligible_ids(hits, mode, threshold=None):
    """Only sources passing the existing retrieval gate may support a reply."""
    threshold = c.MIN_SIM if threshold is None else threshold
    if mode == "keyword":
        return {r["id"] for r in hits if r["bm25_rank"]}
    return {
        r["id"]
        for r in hits
        if r["similarity"] is not None
        and (
            r["similarity"] >= threshold
            or (
                mode == "hybrid"
                and r["bm25_rank"] == 1
                and r["vector_rank"] == 1
                and r["similarity"] >= threshold * 0.9
            )
        )
    }


def supported(draft, eligible):
    ids = set(draft.supporting_document_ids)
    return bool(
        draft.evidence_status == "sufficient"
        and not draft.requires_human_action
        and draft.answer.strip()
        and ids
        and ids <= eligible
    )


def safe_clarification(text):
    """Allow one short question. Reject requests for sensitive information."""
    return (
        0 < len(text) <= 300
        and text.endswith("?")
        and text.count("?") == 1
        and not re.search(
            r"https?://|@|[\r\n]|\b(?:passwords?(?! reset)|codes?|tokens?|emails?|cards?|secrets?|credentials?|pins?|otp|address|phone number|account number|api key)\b",
            text,
            re.IGNORECASE,
        )
    )
