import asyncio
import logging
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException

from src.config import settings
from src.kb_client import KBError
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
from src.scoring_client import scoring_client

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("validators_service")

app = FastAPI(
    title="IdeaValidator Validators Service",
    version="2.0.0",
    description="Four scorer agents run in parallel and score six dimensions.",
)

AGENTS = (demand_pain_scorer, competition_scorer, feasibility_scorer, risk_scorer)


@app.get("/health", response_model=HealthResponse, tags=["Probes"])
async def health() -> HealthResponse:
    """Liveness probe."""
    return HealthResponse(status="ok", service="validators")


@app.get("/ready", response_model=ReadyResponse, tags=["Probes"])
async def ready() -> ReadyResponse:
    """Readiness probe with the rubric versions in use."""
    rubrics_path = Path(settings.RUBRICS_DIR)
    available = sorted(f.stem for f in rubrics_path.glob("*.yaml"))
    return ReadyResponse(
        status="ready" if available else "degraded",
        kb_service=settings.KB_SERVICE_URL,
        scorer_service=settings.SCORER_SERVICE_URL,
        agentops_service=settings.AGENTOPS_URL,
        rubrics_available=available,
        rubric_versions={d: scoring_client.rubric_version(d) for d in available},
    )


@app.post("/score-idea", response_model=ScoreIdeaResponse, tags=["Validation"])
async def score_idea(request: ScoreIdeaRequest) -> ScoreIdeaResponse:
    """
    Run the four agents in parallel. They score six dimensions.
    An agent with no evidence abstains (score null).
    """
    run_id = request.run_id or f"run_val_{uuid.uuid4().hex[:12]}"
    try:
        results = await asyncio.gather(
            *(agent.run(request.idea, request.profile, run_id) for agent in AGENTS)
        )
    except KBError as exc:
        # An outage must not look like "no evidence".
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    evidence = {item.evidence_id: item for _, items, _, _ in results for item in items}
    return ScoreIdeaResponse(
        run_id=run_id,
        scores=[score for scores, _, _, _ in results for score in scores],
        evidence=list(evidence.values()),
        cost_usd=round(sum(cost for _, _, cost, _ in results), 6),
        fallbacks=sum(count for _, _, _, count in results),
    )
