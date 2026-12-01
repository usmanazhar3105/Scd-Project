import hashlib
import math

import httpx

from src.config import settings


def _generate_deterministic_vector(text: str, dimensions: int = 1536) -> list[float]:
    """
    Generate a deterministic normalized unit vector based on SHA-256 hash
    for offline execution, CI/CD, and testing when OPENAI_API_KEY is not configured.
    """
    # Seed pseudo-random values from SHA-256 hashes of string offsets
    vector: list[float] = []
    text_bytes = text.encode("utf-8")

    for i in range(dimensions):
        h = hashlib.sha256(text_bytes + str(i).encode("utf-8")).digest()
        val = (int.from_bytes(h[:4], "little") / 0xFFFFFFFF) * 2.0 - 1.0
        vector.append(val)

    # Normalize vector to unit length
    norm = math.sqrt(sum(x * x for x in vector)) or 1.0
    return [round(x / norm, 6) for x in vector]


def embed_texts(texts: list[str]) -> list[list[float]]:
    """
    Generate embeddings using OpenAI text-embedding-3-small (1536 dims).
    Falls back to deterministic normalized embeddings if API key is not present.
    """
    if not texts:
        return []

    api_key = settings.OPENAI_API_KEY

    # If API key is available and looks real, call OpenAI Embeddings API
    if api_key and api_key.startswith("sk-") and len(api_key) > 20:
        try:
            with httpx.Client(timeout=30.0) as client:
                res = client.post(
                    "https://api.openai.com/v1/embeddings",
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": settings.EMBEDDING_MODEL,
                        "input": texts,
                        "dimensions": settings.EMBEDDING_DIMENSIONS,
                    },
                )
                if res.status_code == 200:
                    data = res.json().get("data", [])
                    return [item["embedding"] for item in data]
        except Exception:
            pass  # Fallback to deterministic vectors on any API failure

    # Deterministic fallback
    return [
        _generate_deterministic_vector(t, settings.EMBEDDING_DIMENSIONS) for t in texts
    ]


def embed_single_text(text: str) -> list[float]:
    """Embed a single text string."""
    return embed_texts([text])[0]
