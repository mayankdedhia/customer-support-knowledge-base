import re
from functools import cached_property
from time import perf_counter

from rank_bm25 import BM25Okapi

from src import config as c
from src.vector_store import semantic

MODES = ("keyword", "semantic", "hybrid")


def document_id(query):
    """Recognize a whole KB reference, never a fragment of a longer question."""
    key = query.strip().casefold()
    return (
        key
        if re.fullmatch(r"(?:faq|manual|ticket)-[a-z0-9]+(?:-[a-z0-9]+)*", key)
        else None
    )


def tokens(s):
    return re.findall(r"[\w]+(?:[.-]\w+)*", s.casefold())


def fuse(bm, vec, mode):
    if mode not in MODES:
        raise ValueError(mode)
    ranks = [{k: i for i, k in enumerate(group, 1)} for group in (bm, vec)]
    rows = []
    for key in sorted(set(bm) | set(vec)):
        score = sum(
            w / (60 + r[key])
            for w, r in zip(c.WEIGHTS, ranks, strict=False)
            if key in r
        )
        rows.append(
            dict(
                id=key,
                bm25_rank=ranks[0].get(key),
                vector_rank=ranks[1].get(key),
                bm25=bm.get(key),
                similarity=vec.get(key),
                rrf=score,
            )
        )
    return sorted(rows, key=lambda r: -r["rrf"])[: c.K]


class Retriever:
    def __init__(self, docs):
        self.docs = docs

    @cached_property
    def bm(self):
        return BM25Okapi([tokens(d.page_content) for d in self.docs.values()])

    def run(self, q, mode="hybrid"):
        start = perf_counter()
        key = document_id(q)
        if key:
            hits = [{"id": key, "match": "exact"}] if key in self.docs else []
            return hits, round((perf_counter() - start) * 1000)
        bm = {}
        if mode != "semantic":
            scores = self.bm.get_scores(tokens(q))
            bm = dict(
                sorted(
                    (
                        (k, float(v))
                        for k, v in zip(self.docs, scores, strict=False)
                        if v > 0
                    ),
                    key=lambda p: -p[1],
                )[: c.K]
            )
        vec = semantic(q, self.docs) if mode != "keyword" else {}
        return fuse(bm, vec, mode), round((perf_counter() - start) * 1000)
