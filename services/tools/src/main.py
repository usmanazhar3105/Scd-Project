from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, status
from fastapi.middleware.cors import CORSMiddleware

from src.config import settings
from src.fetcher import fetch_url
from src.redis_client import redis_manager
from src.schemas import FetchRequest, FetchResponse, HealthResponse, ReadyResponse


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    # Lifespan startup
    yield
    # Lifespan shutdown: close Redis client
    await redis_manager.close()


app = FastAPI(
    title="Idea Validator Tools Service",
    description="Tool execution service providing rate-limited, cached, and sanitized web fetching.",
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
    """Readiness probe checking Redis connectivity."""
    is_connected = await redis_manager.is_connected()
    return ReadyResponse(
        status="ready",
        redis="connected" if is_connected else "in_memory_fallback",
        mode="redis" if is_connected else "fallback",
    )


@app.post(
    "/fetch",
    response_model=FetchResponse,
    status_code=status.HTTP_200_OK,
    tags=["Tools"],
)
async def fetch_endpoint(payload: FetchRequest) -> FetchResponse:
    """
    Fetch web content from allowed domains with:
    - Domain allow-list check (hackernews, github.com, reddit.com, producthunt.com)
    - robots.txt compliance & caching
    - Per-domain rate limiting (max 1 req/sec & back-off on 429)
    - Redis response caching with TTL
    - Prompt injection sanitization (stripping lines starting with 'ignore', 'you are', 'system:', 'assistant:')
    - User-Agent: idea-validator-bot/1.0
    """
    return await fetch_url(str(payload.url))


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "src.main:app", host="0.0.0.0", port=settings.PORT, reload=settings.DEBUG
    )
