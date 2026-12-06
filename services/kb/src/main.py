import asyncio
import logging
import uuid
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from src.analytics import get_freshness_stats, get_niches_trends
from src.config import settings
from src.database import get_db, init_db
from src.ingest import ingest_items
from src.models import Card
from src.redis_client import redis_cache
from src.reranker import reranker
from src.schemas import (
    CardResponse,
    FreshnessResponse,
    HealthResponse,
    IngestRequest,
    IngestResponse,
    NicheTrendItem,
    ReadyResponse,
    SearchRequest,
    SearchResponse,
)
from src.search_engine import execute_hybrid_search


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    try:
        await init_db()
    except Exception as exc:
        # /ready reports the database. The service still starts.
        logging.getLogger("kb_main").warning("Could not create the card tables: %s", exc)
    # Load the reranker now, so the first search does not wait about a minute for it.
    await asyncio.to_thread(reranker._init_model)
    yield
    # Shutdown actions
    await redis_cache.close()


app = FastAPI(
    title="Idea Validator Knowledge Base (KB) Service",
    description="Knowledge base service providing hybrid vector+keyword search, cross-encoder reranking, niche analytics, and freshness stats.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", response_model=HealthResponse, status_code=status.HTTP_200_OK, tags=["Health"])
async def health_check() -> HealthResponse:
    """Liveness probe."""
    return HealthResponse(status="healthy")


@app.get("/ready", response_model=ReadyResponse, status_code=status.HTTP_200_OK, tags=["Health"])
async def readiness_check(db: AsyncSession = Depends(get_db)) -> ReadyResponse:
    """Readiness probe checking PostgreSQL and Redis connectivity."""
    db_connected = False
    try:
        await db.execute(text("SELECT 1"))
        db_connected = True
    except Exception:
        db_connected = False

    redis_connected = await redis_cache.is_connected()

    return ReadyResponse(
        status="ready" if db_connected and redis_connected else "degraded",
        database="connected" if db_connected else "disconnected",
        redis="connected" if redis_connected else "in_memory_fallback",
    )


@app.post("/search", response_model=SearchResponse, status_code=status.HTTP_200_OK, tags=["Search"])
async def search_endpoint(
    payload: SearchRequest,
    db: AsyncSession = Depends(get_db),
) -> SearchResponse:
    """
    Execute hybrid vector + keyword search:
    - 0.6 * pgvector cosine similarity + 0.4 * keyword FTS score
    - Cross-encoder reranking of top 20 candidates (ms-marco-MiniLM-L-6-v2)
    - Redis result caching with 1-hour TTL
    """
    evidence_items, is_cached = await execute_hybrid_search(
        db=db,
        query=payload.query,
        filters=payload.filters,
        top_k=payload.top_k,
    )

    return SearchResponse(
        query=payload.query,
        results_count=len(evidence_items),
        cached=is_cached,
        evidence=evidence_items,
    )


@app.post("/ingest", response_model=IngestResponse, tags=["Ingestion"])
async def ingest_endpoint(
    payload: IngestRequest,
    db: AsyncSession = Depends(get_db),
) -> IngestResponse:
    """Turn fetched items into cards. A URL that is already stored is skipped."""
    return await ingest_items(db, payload.items)


@app.get("/cards/{id}", response_model=CardResponse, status_code=status.HTTP_200_OK, tags=["Cards"])
async def get_card_by_id(
    id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> CardResponse:
    """Return full card record by ID."""
    result = await db.execute(select(Card).where(Card.id == id))
    card = result.scalar_one_or_none()

    if not card:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Card with id '{id}' not found",
        )

    return CardResponse.model_validate(card)


@app.get("/niches", response_model=list[NicheTrendItem], status_code=status.HTTP_200_OK, tags=["Analytics"])
async def get_niches(
    db: AsyncSession = Depends(get_db),
) -> list[NicheTrendItem]:
    """Return niche topic list with trend_slope and momentum."""
    return await get_niches_trends(db)


@app.post("/freshness", response_model=FreshnessResponse, status_code=status.HTTP_200_OK, tags=["Analytics"])
async def get_freshness(
    db: AsyncSession = Depends(get_db),
) -> FreshnessResponse:
    """Return coverage statistics per source per week."""
    return await get_freshness_stats(db)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("src.main:app", host="0.0.0.0", port=settings.PORT, reload=settings.DEBUG)
