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


def supported(draft, hits, mode, threshold=None):
    threshold = c.MIN_SIM if threshold is None else threshold
    ids = set(draft.supporting_document_ids)
    selected = [r for r in hits if r["id"] in ids]
    if (
        draft.evidence_status != "sufficient"
        or draft.requires_human_action
        or not draft.answer.strip()
        or not ids
        or len(selected) != len(ids)
    ):
        return False
    if mode == "keyword":
        return all(r["bm25_rank"] for r in selected)
    return all(
        r["similarity"] is not None
        and (
            r["similarity"] >= threshold
            or (
                mode == "hybrid"
                and r["bm25_rank"] == 1
                and r["vector_rank"] == 1
                and r["similarity"] >= threshold * 0.9
            )
        )
        for r in selected
    )


def needs_plan(q):
    """Personal plan-dependent limits need a tier before we can answer."""
    return bool(
        re.search(
            r"\b(my|our|current)\s+(?:subscription|plan|tier)\b|how much storage do (?:i|we) have",
            q,
            re.I,
        )
        and re.search(r"storage|recover|retention|deleted files|device limit", q, re.I)
        and not re.search(r"\b(free|plus|business|remaining|left|used)\b", q, re.I)
    )


def needs_login_context(q):
    """Recognize broad sign-in requests without guessing a sign-in method."""
    return bool(
        re.fullmatch(
            r"(?:(?:help (?:me )?(?:with )?|i (?:can['’]?t|cannot|need to) |how (?:do|can) i ))?"
            r"(?:log|sign)[\s-]*(?:in|on)(?: (?:help|issues?|problems?|trouble))?[.!?]*",
            " ".join(q.casefold().split()),
        )
    )
