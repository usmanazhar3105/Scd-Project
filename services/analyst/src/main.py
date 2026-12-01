import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import UTC, datetime

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from src.clusterer import cluster_cards_by_niche
from src.database import get_db, init_db
from src.gaps_analyzer import detect_market_gaps
from src.scheduler import scheduler, start_scheduler, stop_scheduler
from src.schemas import (
    ClusterResponse,
    GapsResponse,
    HealthResponse,
    ReadyResponse,
    TrendsResponse,
)
from src.trends_engine import compute_niche_trends

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("analyst_api")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    logger.info("Initializing Analyst Service...")
    try:
        await init_db()
    except Exception as exc:
        logger.warning(f"Could not auto-initialize DB: {exc}")

    # Start weekly background scheduler
    start_scheduler()
    yield
    stop_scheduler()
    logger.info("Analyst Service stopped.")


app = FastAPI(
    title="IdeaValidator Analyst Service",
    version="1.0.0",
    description="Clusters cards into niches, evaluates monthly launch trends, and spots market gaps.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", response_model=HealthResponse, tags=["Probes"])
async def health() -> HealthResponse:
    """Liveness probe."""
    return HealthResponse(
        status="ok",
        service="analyst",
    )


@app.get("/ready", response_model=ReadyResponse, tags=["Probes"])
async def ready(db: AsyncSession = Depends(get_db)) -> ReadyResponse:
    """Readiness probe checking database and scheduler connectivity."""
    db_status = "connected"
    try:
        await db.execute(text("SELECT 1"))
    except Exception as exc:
        logger.error(f"Readiness check failed on DB: {exc}")
        db_status = f"unhealthy: {exc}"
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Database unavailable: {exc}",
        ) from exc

    sched_status = "running" if scheduler.running else "stopped"

    return ReadyResponse(
        status="ready",
        database=db_status,
        scheduler=sched_status,
        timestamp=datetime.now(UTC),
    )


@app.post("/cluster", response_model=ClusterResponse, tags=["Analysis"])
async def cluster_cards(db: AsyncSession = Depends(get_db)) -> ClusterResponse:
    """
    Cluster all cards from KB by niche using k-means on embeddings (k=20),
    name each cluster with the most common niche_tags, and store to niches table.
    """
    return await cluster_cards_by_niche(db)


@app.post("/trends", response_model=TrendsResponse, tags=["Analysis"])
async def compute_trends(db: AsyncSession = Depends(get_db)) -> TrendsResponse:
    """
    For each niche, compute monthly launch counts from card published_at,
    fit a linear slope, and label as rising/flat/saturated.
    """
    return await compute_niche_trends(db)


@app.get("/gaps", response_model=GapsResponse, tags=["Analysis"])
async def get_gaps(db: AsyncSession = Depends(get_db)) -> GapsResponse:
    """
    Returns niches where:
    - High complaint volume (cards mentioning 'problem', 'pain', 'slow', 'broken')
    - Low recent launches (trend_slope < 0.1)
    Returns: list of { niche, gap_description, supporting_card_ids }
    """
    return await detect_market_gaps(db)
