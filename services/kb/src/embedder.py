import hashlib
import math
import re

import httpx

from src.config import settings


def _generate_deterministic_vector(text: str, dimensions: int = 1536) -> list[float]:
    """
    Offline embedding: hash each word into one dimension. Texts that share words
    get similar vectors. jobs/ingestion/src/embedder.py must do the same.
    """
    vector = [0.0] * dimensions
    for word in re.findall(r"\w+", text.lower()) or [text]:
        digest = hashlib.sha256(word.encode("utf-8")).digest()
        vector[int.from_bytes(digest[:4], "little") % dimensions] += 1.0 if digest[4] % 2 else -1.0

    norm = math.sqrt(sum(x * x for x in vector)) or 1.0
    return [round(x / norm, 6) for x in vector]


def embed_query(query: str) -> list[float]:
    """Embed query using OpenAI text-embedding-3-small with fallback."""
    api_key = settings.OPENAI_API_KEY
    if api_key and api_key.startswith("sk-") and len(api_key) > 20:
        try:
            with httpx.Client(timeout=10.0) as client:
                res = client.post(
                    "https://api.openai.com/v1/embeddings",
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": settings.EMBEDDING_MODEL,
                        "input": query,
                        "dimensions": settings.EMBEDDING_DIMENSIONS,
                    },
                )
                if res.status_code == 200:
                    return res.json()["data"][0]["embedding"]
        except Exception:
            pass

    return _generate_deterministic_vector(query, settings.EMBEDDING_DIMENSIONS)
