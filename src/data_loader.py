import hashlib
import json

from langchain_core.documents import Document

from src.config import ROOT

FILES = {"faqs.json": "FAQ", "manuals.json": "Manual", "tickets.json": "Ticket"}


def load_docs(path=ROOT / "data"):
    docs = {}
    for file, source in FILES.items():
        try:
            rows = json.loads((path / file).read_text(encoding="utf8"))
            if not isinstance(rows, list) or not rows:
                raise ValueError("expected nonempty list")
            for r in rows:
                if (
                    not isinstance(r, dict)
                    or any(
                        not isinstance(r.get(k), str) or not r[k].strip()
                        for k in ("id", "source", "title", "content")
                    )
                    or r["source"] != source
                ):
                    raise ValueError("invalid record")
                key = r["id"]
                if key in docs:
                    raise ValueError(f"duplicate ID {key}")
                docs[key] = Document(
                    id=key,
                    page_content=r["title"] + "\n\n" + r["content"],
                    metadata={k: r[k] for k in ("id", "source", "title")},
                )
        except (OSError, ValueError) as e:
            raise ValueError(f"{file} — {e}") from e
    return docs


def fingerprint(docs):
    return hashlib.sha256(
        json.dumps(
            [(k, d.metadata, d.page_content) for k, d in sorted(docs.items())],
            sort_keys=True,
        ).encode()
    ).hexdigest()


def search(docs, q, sources):
    q = q.strip().casefold()
    return sorted(
        [
            d
            for d in docs.values()
            if d.metadata["source"] in sources
            and (q in d.page_content.casefold() or q in d.id.casefold())
        ],
        key=lambda d: (
            q != d.id.casefold(),
            q not in d.metadata["title"].casefold(),
            d.metadata["title"].casefold(),
        ),
    )
