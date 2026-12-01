import hashlib
import math

import httpx

from src.config import settings


def _generate_deterministic_vector(text: str, dimensions: int = 1536) -> list[float]:
    """Generate normalized unit vector from SHA-256 hash for tests and offline usage."""
    vector: list[float] = []
    text_bytes = text.encode("utf-8")
    for i in range(dimensions):
        h = hashlib.sha256(text_bytes + str(i).encode("utf-8")).digest()
        val = (int.from_bytes(h[:4], "little") / 0xFFFFFFFF) * 2.0 - 1.0
        vector.append(val)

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
