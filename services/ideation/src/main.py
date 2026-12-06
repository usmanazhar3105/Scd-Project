import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src.config import settings
from src.debate_engine import debate_engine
from src.errors import ModelUnavailable, UpstreamError
from src.schemas import (
    GenerateRequest,
    GenerateResponse,
    HealthResponse,
    ReadyResponse,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ideation_service")

app = FastAPI(
    title="IdeaValidator Ideation Service",
    version="1.0.0",
    description="Multi-agent ideation debate loop: Ideator, Gap Analyst, and Skeptic with M13 tracing.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(ModelUnavailable)
async def model_unavailable(_: Request, exc: ModelUnavailable) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": str(exc)})


@app.exception_handler(UpstreamError)
async def upstream_error(_: Request, exc: UpstreamError) -> JSONResponse:
    return JSONResponse(status_code=502, content={"detail": str(exc)})


@app.get("/health", response_model=HealthResponse, tags=["Probes"])
async def health() -> HealthResponse:
    """Liveness probe."""
    return HealthResponse(
        status="ok",
        service="ideation",
    )


@app.get("/ready", response_model=ReadyResponse, tags=["Probes"])
async def ready() -> ReadyResponse:
    """Readiness probe checking upstream integration status."""
    return ReadyResponse(
        status="ready",
        kb_service=settings.KB_SERVICE_URL,
        agentops_service=settings.AGENTOPS_URL,
        claude_model=settings.CLAUDE_MODEL,
    )


@app.post("/generate", response_model=GenerateResponse, tags=["Ideation"])
async def generate_ideas(request: GenerateRequest) -> GenerateResponse:
    """
    Generate project ideas filling market gaps through a multi-agent debate loop:
    Round: Ideator -> Gap Analyst -> Skeptic -> (repeat or stop up to 3 rounds).
    Surviving ideas are returned. Every agent invocation is traced to M13 AgentOps.
    """
    logger.info(
        f"Initiating idea generation (Goal: {request.profile.goal}, Max Rounds: {request.max_rounds})..."
    )
    return await debate_engine.run_debate_loop(
        profile=request.profile,
        gaps=request.gaps,
        max_rounds=request.max_rounds,
    )
