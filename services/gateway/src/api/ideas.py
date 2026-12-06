import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.config import settings
from src.database import get_db
from src.limiter import limiter
from src.models.run import Run
from src.models.user import User
from src.repositories import ideas as repo
from src.schemas.idea import IdeaResponse, IdeaVersionResponse
from src.schemas.run import ChallengeBody, WhatIfBody
from src.security import get_current_user
from src.services import orchestrator, runs

router = APIRouter(tags=["Ideas"])


async def _latest(db: AsyncSession, idea_id: uuid.UUID) -> tuple[int, dict] | None:
    """The newest version that has a verdict, with the stored card."""
    for version in reversed(await repo.versions_of(db, idea_id)):
        verdict = await repo.latest_verdict(db, version.id)
        if verdict:
            return version.version, verdict.card
    return None


@router.get("/ideas", response_model=list[IdeaResponse], summary="History of the user's ideas")
@limiter.limit(settings.RATE_LIMIT_DEFAULT)
async def list_user_ideas(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[IdeaResponse]:
    # Store results of runs that finished while nobody was watching.
    for run_id in await repo.unfinished_run_ids(db, current_user):
        try:
            if run := await db.get(Run, run_id):
                await runs.sync(db, run)
        except HTTPException:
            break  # The orchestrator is down. Show what is stored.

    await db.refresh(current_user)
    responses = []
    for idea in await repo.ideas_of(db, current_user):
        response = IdeaResponse.model_validate(idea)
        found = await _latest(db, response.id)
        if found:
            number, card = found
            response.latest = {"version": number} | {
                k: card.get(k) for k in ("verdict", "score", "confidence", "stability")
            }
        responses.append(response)
    return responses


@router.get(
    "/ideas/{id}/versions",
    response_model=list[IdeaVersionResponse],
    summary="All versions of an idea, with their verdicts",
)
@limiter.limit(settings.RATE_LIMIT_DEFAULT)
async def get_idea_versions(
    request: Request,
    id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[IdeaVersionResponse]:
    await repo.owned_idea(db, id, current_user)
    responses = []
    for version in await repo.versions_of(db, id):
        response = IdeaVersionResponse.model_validate(version)
        verdict = await repo.latest_verdict(db, response.id)
        if verdict:
            response.run_id, response.verdict = verdict.run_id, verdict.card
        responses.append(response)
    return responses


@router.get("/compare", summary="Compare the newest verdicts of 2 to 5 ideas")
@limiter.limit(settings.RATE_LIMIT_DEFAULT)
async def compare(
    request: Request,
    ids: list[uuid.UUID] = Query(..., min_length=2, max_length=5),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rows = []
    for idea_id in ids:
        title = (await repo.owned_idea(db, idea_id, current_user)).title
        found = await _latest(db, idea_id)
        if not found:
            raise HTTPException(status.HTTP_409_CONFLICT, f"'{title}' has no verdict yet.")
        number, card = found
        rows.append(
            {"idea_id": str(idea_id), "title": title, "version": number}
            | {k: card.get(k) for k in ("verdict", "score", "confidence", "stability", "gates", "weights")}
            | {"scores": {s["dimension"]: s.get("score") for s in card.get("scores", [])}}
        )
    return {"ideas": rows}


async def _completed_run(db: AsyncSession, idea_id: uuid.UUID, user: User) -> Run:
    await repo.owned_idea(db, idea_id, user)
    for run in await repo.runs_of_idea(db, idea_id):
        if run.status == "completed":
            return run
    raise HTTPException(status.HTTP_409_CONFLICT, "Validate this idea first. It has no finished run.")


@router.post("/ideas/{id}/challenge", summary="Challenge one claim of the verdict")
@limiter.limit(settings.RATE_LIMIT_RUNS)
async def challenge(
    request: Request,
    id: uuid.UUID,
    payload: ChallengeBody,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    run = await _completed_run(db, id, current_user)
    run_id = run.id
    answer = await orchestrator.call(
        "POST", f"/runs/{run_id}/challenge", {"dimension": payload.dimension}
    )
    state = await runs.persist(db, run, answer["run"])
    return {"run_id": run_id, "outcome": answer["outcome"], "verdict": state.get("verdict")}


@router.post("/ideas/{id}/whatif", summary="Preview a change, or apply it as a new version")
@limiter.limit(settings.RATE_LIMIT_RUNS)
async def what_if(
    request: Request,
    id: uuid.UUID,
    payload: WhatIfBody,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    user_id = current_user.id
    run = await _completed_run(db, id, current_user)
    answer = await orchestrator.call("POST", f"/runs/{run.id}/whatif", payload.model_dump())
    if "preview" in answer:
        return answer
    db.add(Run(id=answer["run_id"], user_id=user_id, idea_id=id, kind="validate"))
    await db.commit()
    return {"run_id": answer["run_id"], "version": answer["version"]}
