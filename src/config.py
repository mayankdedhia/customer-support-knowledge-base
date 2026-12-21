from os import getenv
from pathlib import Path

from dotenv import dotenv_values, load_dotenv

ROOT = Path(__file__).resolve().parents[1]
_STAFF_OVERRIDE = getenv("STAFF_PASSWORD_HASH")
load_dotenv(ROOT / ".env", interpolate=False)
DB = ROOT / "storage/support.db"
MODEL = getenv("CHAT_MODEL", "openai/gpt-4.1-mini")
EMBED = getenv("EMBEDDING_MODEL", "openai/text-embedding-3-small")
DIM = int(getenv("EMBEDDING_DIMENSIONS", "512"))
INDEX = getenv("PINECONE_INDEX_NAME")
NS = getenv("PINECONE_NAMESPACE", "customer-support-kb-v1")
K = int(getenv("RETRIEVAL_TOP_K", "5"))
WEIGHTS = (float(getenv("BM25_WEIGHT", "0.5")), float(getenv("SEMANTIC_WEIGHT", "0.5")))
MIN_SIM = float(getenv("MIN_SIMILARITY", "0.42"))


def router():
    return dict(
        api_key=getenv("OPENROUTER_API_KEY") or "",
        base_url="https://openrouter.ai/api/v1",
        max_retries=1,
        timeout=30,
    )


def staff_hash():
    if _STAFF_OVERRIDE is not None:
        return _STAFF_OVERRIDE
    return (
        dotenv_values(ROOT / ".env", interpolate=False).get("STAFF_PASSWORD_HASH") or ""
    )
