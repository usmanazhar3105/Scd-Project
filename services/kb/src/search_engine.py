import hashlib
import json
import re
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.config import settings
from src.embedder import embed_query
from src.models import Card, CardChunk
from src.redis_client import redis_cache
from src.reranker import reranker
from src.schemas import EvidenceItem, SearchFilters


def _candidate(card: Card, chunk: CardChunk, score: float) -> dict[str, Any]:
    quote = chunk.text[:300].strip()
    if len(chunk.text) > 300:
        quote += "..."
    return {
        # The same chunk always gets the same id, so a citation can be resolved.
        "evidence_id": f"{card.id}#c{chunk.chunk_index}",
        "card_id": str(card.id),
        "title": card.name,
        "quote": quote,
        "source": card.source,
        "url": card.url,
        "score": round(score, 4),
        "text": chunk.text,
    }


def _filtered(statement: Any, filters: SearchFilters) -> Any:
    if filters.source:
        statement = statement.where(Card.source == filters.source)
    if filters.date_from:
        statement = statement.where(Card.fetched_at >= filters.date_from)
    return statement


def postgres_search_statement(query: str, query_vector: list[float], filters: SearchFilters) -> Any:
    """pgvector cosine similarity plus Postgres full-text rank, computed in the database."""
    words = " | ".join(re.findall(r"\w+", query.lower())) or "empty"
    similarity = 1 - CardChunk.embedding.cosine_distance(query_vector) / 2
    # Flag 32 scales the rank to the range 0 to 1.
    rank = func.ts_rank_cd(
        func.to_tsvector("english", Card.name + " " + CardChunk.text),
        func.to_tsquery("english", words),
        32,
    )
    combined = (settings.WEIGHT_VECTOR * similarity + settings.WEIGHT_KEYWORD * rank).label("score")
    statement = _filtered(
        select(Card, CardChunk, combined).join(CardChunk, CardChunk.card_id == Card.id), filters
    )
    if filters.niche:
        statement = statement.where(Card.niche_tags.contains([filters.niche.lower()]))
    return statement.order_by(combined.desc()).limit(settings.RERANK_CANDIDATES_LIMIT)


async def _python_search(
    db: AsyncSession, query: str, query_vector: list[float], filters: SearchFilters
) -> list[dict[str, Any]]:
    """The same ranking without pgvector, for SQLite in tests and offline use."""
    statement = _filtered(
        select(Card, CardChunk).join(CardChunk, CardChunk.card_id == Card.id), filters
    )
    query_tokens = set(query.lower().split())
    candidates = []
    for card, chunk in (await db.execute(statement)).all():
        if filters.niche and filters.niche.lower() not in [t.lower() for t in card.niche_tags]:
            continue
        full_text = f"{card.name} {card.one_liner} {card.problem} {card.text}".lower()
        keyword_score = sum(1 for t in query_tokens if t in full_text) / max(1, len(query_tokens))
        vector_score = 0.5
        if chunk.embedding is not None and len(chunk.embedding) == len(query_vector):
            dot_product = sum(a * b for a, b in zip(query_vector, chunk.embedding, strict=False))
            vector_score = max(0.0, min(1.0, (dot_product + 1.0) / 2.0))
        score = settings.WEIGHT_VECTOR * vector_score + settings.WEIGHT_KEYWORD * keyword_score
        candidates.append(_candidate(card, chunk, score))
    candidates.sort(key=lambda x: x["score"], reverse=True)
    return candidates[: settings.RERANK_CANDIDATES_LIMIT]


def _generate_cache_key(query: str, filters: SearchFilters, top_k: int) -> str:
    serialized = f"{query.strip().lower()}:{filters.source}:{filters.niche}:{filters.date_from}:{top_k}"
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
    cache_key = _generate_cache_key(query, filters, top_k)

    # 1. Check Redis Cache
    cached_data = await redis_cache.get(cache_key)
    if cached_data:
        try:
            items_raw = json.loads(cached_data)
            evidence_items = [
                EvidenceItem(
                    evidence_id=item["evidence_id"],
                    card_id=item["card_id"],
                    title=item.get("title", ""),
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

    if db.get_bind().dialect.name == "postgresql":
        statement = postgres_search_statement(query, query_vector, filters)
        top_candidates = [
            _candidate(card, chunk, score) for card, chunk, score in (await db.execute(statement)).all()
        ]
    else:
        top_candidates = await _python_search(db, query, query_vector, filters)

    # 3. Cross-encoder Reranking
    reranked = reranker.rerank(query, top_candidates)
    final_candidates = reranked[:top_k]

    # Convert to EvidenceItem
    now_utc = datetime.now(UTC)
    evidence_items = [
        EvidenceItem(
            evidence_id=c["evidence_id"],
            card_id=c["card_id"],
            title=c["title"],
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
            "title": e.title,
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
