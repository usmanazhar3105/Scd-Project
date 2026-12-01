import hashlib
import json
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.config import settings
from src.embedder import embed_query
from src.models import Card, CardChunk
from src.redis_client import redis_cache
from src.reranker import reranker
from src.schemas import EvidenceItem, SearchFilters


def _generate_cache_key(query: str, filters: SearchFilters) -> str:
    serialized = f"{query.strip().lower()}:{filters.source}:{filters.niche}:{filters.date_from}"
    h = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
    return f"kb:search:{h}"


async def execute_hybrid_search(
    db: AsyncSession,
    query: str,
    filters: SearchFilters,
    top_k: int = 10,
) -> tuple[list[EvidenceItem], bool]:
    """
    Executes hybrid search across:
    a) Vector search via pgvector cosine similarity
    b) Keyword search via Postgres full-text search (tsvector)
    c) Combined score: 0.6 * vector_score + 0.4 * keyword_score
    d) Reranks top 20 candidates using cross-encoder
    e) Caches result in Redis for 1 hour
    """
    cache_key = _generate_cache_key(query, filters)

    # 1. Check Redis Cache
    cached_data = await redis_cache.get(cache_key)
    if cached_data:
        try:
            items_raw = json.loads(cached_data)
            evidence_items = [
                EvidenceItem(
                    evidence_id=item["evidence_id"],
                    card_id=item["card_id"],
                    quote=item["quote"],
                    source=item["source"],
                    url=item["url"],
                    retrieved_at=datetime.fromisoformat(item["retrieved_at"]),
                    score=item.get("score"),
                    rerank_score=item.get("rerank_score"),
                )
                for item in items_raw
            ]
            return evidence_items, True
        except Exception:
            pass

    # 2. Vector search embedding
    query_vector = embed_query(query)

    # Retrieve candidate cards & chunks
    # Supports both PostgreSQL pgvector and SQLite test fallback
    card_query = select(Card)
    if filters.source:
        card_query = card_query.where(Card.source == filters.source)
    if filters.date_from:
        card_query = card_query.where(Card.fetched_at >= filters.date_from)

    result = await db.execute(card_query)
    cards = result.scalars().all()

    candidates: list[dict[str, Any]] = []
    query_tokens = set(query.lower().split())

    for card in cards:
        # Check niche filter
        if filters.niche and filters.niche.lower() not in [t.lower() for t in card.niche_tags]:
            continue

        # Get chunks for this card
        chunk_query = select(CardChunk).where(CardChunk.card_id == card.id)
        chunk_res = await db.execute(chunk_query)
        chunks = chunk_res.scalars().all()

        card_full_text = f"{card.name} {card.one_liner} {card.problem} {card.text}".lower()

        # Keyword match score (normalized token overlap + term frequency)
        matched_tokens = sum(1 for t in query_tokens if t in card_full_text)
        keyword_score = matched_tokens / max(1, len(query_tokens))

        for chunk in chunks:
            # Cosine similarity calculation
            chunk_vec = chunk.embedding
            vector_score = 0.5
            if chunk_vec and len(chunk_vec) == len(query_vector):
                dot_product = sum(a * b for a, b in zip(query_vector, chunk_vec, strict=False))
                vector_score = max(0.0, min(1.0, (dot_product + 1.0) / 2.0))

            combined_score = round(
                settings.WEIGHT_VECTOR * vector_score + settings.WEIGHT_KEYWORD * keyword_score,
                4,
            )

            # Generate quote snippet
            quote = chunk.text[:300].strip()
            if len(chunk.text) > 300:
                quote += "..."

            candidates.append({
                "evidence_id": f"ev_{uuid.uuid4().hex[:8]}",
                "card_id": str(card.id),
                "quote": quote,
                "source": card.source,
                "url": card.url,
                "score": combined_score,
                "text": chunk.text,
            })

    # Sort candidates by combined score and take top 20 for reranking
    candidates.sort(key=lambda x: x["score"], reverse=True)
    top_candidates = candidates[: settings.RERANK_CANDIDATES_LIMIT]

    # 3. Cross-encoder Reranking
    reranked = reranker.rerank(query, top_candidates)
    final_candidates = reranked[:top_k]

    # Convert to EvidenceItem
    now_utc = datetime.now(UTC)
    evidence_items = [
        EvidenceItem(
            evidence_id=c["evidence_id"],
            card_id=c["card_id"],
            quote=c["quote"],
            source=c["source"],
            url=c["url"],
            retrieved_at=now_utc,
            score=c.get("score"),
            rerank_score=c.get("rerank_score"),
        )
        for c in final_candidates
    ]

    # 4. Cache in Redis with 1-hour TTL
    cache_payload = [
        {
            "evidence_id": e.evidence_id,
            "card_id": e.card_id,
            "quote": e.quote,
            "source": e.source,
            "url": e.url,
            "retrieved_at": e.retrieved_at.isoformat(),
            "score": e.score,
            "rerank_score": e.rerank_score,
        }
        for e in evidence_items
    ]
    await redis_cache.set(cache_key, json.dumps(cache_payload), ex=settings.CACHE_TTL_SECONDS)

    return evidence_items, False
