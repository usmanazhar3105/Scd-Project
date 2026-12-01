import logging

from fastapi import FastAPI

from src.engine import compute_verdict
from src.schemas import (
    DimensionScore,
    HealthResponse,
    ReadyResponse,
    VerdictRequest,
    VerdictResponse,
    WhatIfRequest,
)
from src.config import settings

import json
from pathlib import Path

logger = logging.getLogger("verdict_main")

app = FastAPI(title="idea-validator-verdict", version="1.0.0")


@app.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(status="ok", service="verdict")


@app.get("/ready", response_model=ReadyResponse)
async def ready() -> ReadyResponse:
    path = Path(settings.WEIGHTS_PATH)
    presets: list[str] = []
    if path.exists():
        data = json.loads(path.read_text(encoding="utf-8"))
        presets = list(data.get("presets", {}).keys())
    return ReadyResponse(status="ready", presets_available=presets)


@app.post("/verdict", response_model=VerdictResponse)
async def verdict(request: VerdictRequest) -> VerdictResponse:
    return compute_verdict(
        idea_id=request.idea_id,
        version=request.version,
        scores=request.scores,
        profile=request.profile,
        verdict_config=request.config,
    )


@app.post("/whatif", response_model=VerdictResponse)
async def whatif(request: WhatIfRequest) -> VerdictResponse:
    # Apply changes to scores
    modified_scores: list[DimensionScore] = []
    score_lookup = {s.dimension: s for s in request.scores}
    for dim, new_score in request.changes.items():
        if dim in score_lookup:
            orig = score_lookup[dim]
            modified_scores.append(orig.model_copy(update={"score": new_score}))
        else:
            modified_scores.append(
                DimensionScore(dimension=dim, score=new_score, confidence=0.5)
            )
    # Keep unchanged scores
    for s in request.scores:
        if s.dimension not in request.changes:
            modified_scores.append(s)

    return compute_verdict(
        idea_id=request.idea_id,
        version=request.version,
        scores=modified_scores,
        profile=request.profile,
        verdict_config=request.config,
    )
