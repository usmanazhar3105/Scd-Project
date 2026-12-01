import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException

from src.claude_backend import claude_backend
from src.rubric_loader import rubric_loader
from src.schemas import HealthResponse, ReadyResponse, ScoreRequest, ScoreResponse

logger = logging.getLogger("scorer_main")

app = FastAPI(title="idea-validator-scorer", version="1.0.0")


@app.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(status="ok", service="scorer")


@app.get("/ready", response_model=ReadyResponse)
async def ready() -> ReadyResponse:
    rubrics_dir = Path(rubric_loader.rubrics_dir)
    available = [f.stem for f in rubrics_dir.glob("*.yaml")] if rubrics_dir.exists() else []
    return ReadyResponse(
        status="ready",
        model=claude_backend.model,
        rubrics_available=sorted(available),
    )


@app.post("/score", response_model=ScoreResponse)
async def score(request: ScoreRequest) -> ScoreResponse:
    # Load rubric + build system prompt
    try:
        system_prompt, rubric_version = rubric_loader.format_system_prompt(request.dimension)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    # Build user prompt
    evidence_block = ""
    for ev in request.evidence_items:
        ev_id = ev.get("evidence_id") or ev.get("card_id") or "unknown"
        quote = ev.get("quote", "")
        source = ev.get("source", "")
        evidence_block += f"[{ev_id}] ({source}): {quote}\n"

    user_prompt = (
        f"Idea:\n{request.idea_text}\n\n"
        f"Evidence:\n{evidence_block or '(no evidence provided)'}\n\n"
        "Reply with strictly valid JSON only."
    )

    result = await claude_backend.score_with_retry(system_prompt, user_prompt)

    if result is None:
        logger.error(
            "Fallback: could not obtain valid score output for dimension=%s", request.dimension
        )
        return ScoreResponse(
            score=None,
            confidence=0.0,
            evidence_ids=[],
            reason=None,
            model=claude_backend.model,
            rubric_version=rubric_version,
            error="invalid_output",
        )

    return ScoreResponse(
        score=result.score,
        confidence=result.confidence,
        evidence_ids=result.evidence_ids,
        reason=result.reason,
        model=claude_backend.model,
        rubric_version=rubric_version,
        error=None,
    )
