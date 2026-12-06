from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import httpx
from fastapi import BackgroundTasks, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware

from src.config import settings
from src.redis_client import redis_manager
from src.schemas import (
    HealthResponse,
    RawItem,
    ReadyResponse,
    ScoutTriggerRequest,
    ScoutTriggerResponse,
)
from src.scouts import get_scout


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    # Startup actions
    yield
    # Shutdown actions
    await redis_manager.close()


app = FastAPI(
    title="Idea Validator Scouts Service",
    description="Multi-platform market research scouts querying HackerNews, GitHub, and Reddit via M5 /fetch and enqueuing raw items into Redis.",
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


async def execute_scout_job(scout_name: str, limit: int, query: str = "") -> list[RawItem]:
    """Execute scout extraction and persist raw items into Redis queue 'raw_items'."""
    scout = get_scout(scout_name)
    items = await scout.run(limit=limit, query=query)

    for item in items:
        await redis_manager.push_raw_item(item.model_dump(mode="json"))

    return items


@app.get(
    "/health",
    response_model=HealthResponse,
    status_code=status.HTTP_200_OK,
    tags=["Health"],
)
async def health_check() -> HealthResponse:
    """Liveness probe."""
    return HealthResponse(status="healthy")


@app.get(
    "/ready",
    response_model=ReadyResponse,
    status_code=status.HTTP_200_OK,
    tags=["Health"],
)
async def readiness_check() -> ReadyResponse:
    """Readiness probe checking Redis and Tools service connectivity."""
    redis_connected = await redis_manager.is_connected()

    # Check tools service /health
    tools_connected = False
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            res = await client.get(f"{settings.TOOLS_SERVICE_URL.rstrip('/')}/health")
            tools_connected = res.status_code == 200
    except Exception:
        tools_connected = False

    return ReadyResponse(
        status="ready" if redis_connected and tools_connected else "degraded",
        redis="connected" if redis_connected else "in_memory_fallback",
        tools_service="connected" if tools_connected else "offline_or_unreachable",
    )


@app.post(
    "/fetch",
    response_model=ScoutTriggerResponse,
    status_code=status.HTTP_200_OK,
    tags=["Scouts"],
)
async def trigger_scout_fetch(
    payload: ScoutTriggerRequest,
    background_tasks: BackgroundTasks,
) -> ScoutTriggerResponse:
    """
    Trigger one scout by name ('hackernews', 'github', 'reddit').
    Calls M5 /fetch, extracts raw items matching shape:
    { source, url, title, raw_text, published_at, fetched_at },
    and enqueues output into Redis key 'raw_items'.
    """
    try:
        get_scout(payload.scout.value)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    if payload.background:
        background_tasks.add_task(execute_scout_job, payload.scout.value, payload.limit, payload.query)
        return ScoutTriggerResponse(
            status="triggered_in_background",
            scout=payload.scout.value,
            items_count=0,
            queue_key=settings.REDIS_QUEUE_KEY,
            items=[],
        )

    # Synchronous execution
    items = await execute_scout_job(payload.scout.value, payload.limit, payload.query)

    return ScoutTriggerResponse(
        status="completed",
        scout=payload.scout.value,
        items_count=len(items),
        queue_key=settings.REDIS_QUEUE_KEY,
        items=items,
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "src.main:app", host="0.0.0.0", port=settings.PORT, reload=settings.DEBUG
    )
