from fastapi import FastAPI

from src.engine import compute_verdict, load_weights_file
from src.schemas import (
    DimensionScore,
    HealthResponse,
    ReadyResponse,
    VerdictRequest,
    VerdictResponse,
    WhatIfRequest,
)

app = FastAPI(title="idea-validator-verdict", version="2.0.0")


@app.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(status="ok", service="verdict")


@app.get("/ready", response_model=ReadyResponse)
async def ready() -> ReadyResponse:
    # A missing weights file raises, so the probe fails.
    data = load_weights_file()
    return ReadyResponse(
        status="ready",
        presets_available=list(data.get("presets", {})),
        weights_version=str(data.get("version", "0")),
    )


def _compute(request: VerdictRequest, scores: list[DimensionScore]) -> VerdictResponse:
    return compute_verdict(
        idea_id=request.idea_id,
        version=request.version,
        scores=scores,
        profile=request.profile,
        verdict_config=request.config,
        evidence=request.evidence,
        objections=request.objections,
        run_id=request.run_id,
    )


@app.post("/verdict", response_model=VerdictResponse)
async def verdict(request: VerdictRequest) -> VerdictResponse:
    return _compute(request, request.scores)


@app.post("/whatif", response_model=VerdictResponse)
async def whatif(request: WhatIfRequest) -> VerdictResponse:
    current = {s.dimension: s for s in request.scores}
    for dimension, new_score in request.changes.items():
        base = current.get(dimension) or DimensionScore(
            dimension=dimension, confidence=0.5
        )
        current[dimension] = DimensionScore.model_validate(
            base.model_dump() | {"score": new_score}
        )
    return _compute(request, list(current.values()))
