import time
from functools import lru_cache

from src import config as c
from src.data_loader import fingerprint, load_docs


@lru_cache
def encoder():
    from langchain_openai import OpenAIEmbeddings

    return OpenAIEmbeddings(
        model=c.EMBED, dimensions=c.DIM, check_embedding_ctx_length=False, **c.router()
    )


@lru_cache
def index():
    from pinecone import Pinecone

    if not c.INDEX or not c.NS.startswith("customer-support-kb-"):
        raise ValueError("Check index and dedicated namespace")
    pc = Pinecone()
    info = pc.describe_index(c.INDEX)
    if info.dimension != c.DIM or info.metric != "cosine" or not info.status.ready:
        raise ValueError("Need ready cosine index matching EMBEDDING_DIMENSIONS")
    return pc.Index(host=info.host)


def version(docs):
    return f"{fingerprint(docs)}:{c.EMBED}:{c.DIM}"


def ingest():
    docs = load_docs()
    db = index()
    existing = {key for page in db.list(namespace=c.NS) for key in page}
    if existing - set(docs):
        raise ValueError("Unexpected records. Choose a fresh versioned namespace.")
    vectors = encoder().embed_documents([d.page_content for d in docs.values()])
    rows = [
        dict(id=d.id, values=v, metadata={**d.metadata, "version": version(docs)})
        for d, v in zip(docs.values(), vectors, strict=True)
    ]
    if any(len(r["values"]) != c.DIM for r in rows):
        raise ValueError("Unexpected embedding dimensions")
    db.upsert(vectors=rows, namespace=c.NS)
    for _ in range(15):
        found = db.fetch(ids=list(docs), namespace=c.NS).vectors
        if set(found) == set(docs) and all(
            v.metadata.get("version") == version(docs) for v in found.values()
        ):
            return len(found)
        time.sleep(2)
    raise RuntimeError("Unable to verify all records")


def semantic(q, docs):
    db = index()
    res = db.query(
        namespace=c.NS,
        vector=encoder().embed_query(q),
        top_k=c.K,
        filter={"version": {"$eq": version(docs)}},
    )
    return {m.id: float(m.score) for m in res.matches if m.id in docs}


if __name__ == "__main__":
    print("Verified records:", ingest())
