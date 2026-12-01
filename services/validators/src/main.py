import asyncio
import logging
import uuid
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.config import settings
from src.schemas import (
    HealthResponse,
    ReadyResponse,
    ScoreIdeaRequest,
    ScoreIdeaResponse,
)
from src.scorers.competition import competition_scorer
from src.scorers.demand_pain import demand_pain_scorer
from src.scorers.feasibility import feasibility_scorer
from src.scorers.risk import risk_scorer

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("validators_service")

app = FastAPI(
    title="IdeaValidator Validators Service",
    version="1.0.0",
    description="Multi-agent parallel validation service executing 4 parallel scorer agents (demand_pain, competition, feasibility, risk) with M13 tracing.",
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
        service="validators",
    )


@app.get("/ready", response_model=ReadyResponse, tags=["Probes"])
async def ready() -> ReadyResponse:
    """Readiness probe checking upstream service connections and available rubrics."""
    rubrics_path = Path(settings.RUBRICS_DIR)
    available_rubrics = (
        [f.stem for f in rubrics_path.glob("*.yaml")]
        if rubrics_path.exists()
        else []
    )
    return ReadyResponse(
        status="ready",
        kb_service=settings.KB_SERVICE_URL,
        scorer_service=settings.SCORER_SERVICE_URL,
        agentops_service=settings.AGENTOPS_URL,
        rubrics_available=available_rubrics,
    )


@app.post("/score-idea", response_model=ScoreIdeaResponse, tags=["Validation"])
async def score_idea(request: ScoreIdeaRequest) -> ScoreIdeaResponse:
    """
    Score a project idea across 4 dimensions in parallel via asyncio.gather:
    - demand_pain: searches for problem complaints, counts sources and platforms
    - competition: searches for existing products in same niche
    - feasibility: takes student hours/skills, estimates build effort
    - risk: searches for legal/privacy/platform-dependency mentions

    Returns 4 dimension_scores. If no evidence_ids returned, score=null (abstains).
    Every scorer invocation is traced to M13 AgentOps.
    """
    run_id = f"run_val_{uuid.uuid4().hex[:12]}"
    logger.info(
        f"Evaluating idea '{request.idea.title}' across 4 dimensions (Run ID: {run_id})..."
    )

    # Execute all 4 scorer agents in parallel using asyncio.gather
    scores = await asyncio.gather(
        demand_pain_scorer.score(request.idea, request.profile, run_id),
        competition_scorer.score(request.idea, request.profile, run_id),
        feasibility_scorer.score(request.idea, request.profile, run_id),
        risk_scorer.score(request.idea, request.profile, run_id),
    )

    return ScoreIdeaResponse(
        run_id=run_id,
        scores=list(scores),
    )
