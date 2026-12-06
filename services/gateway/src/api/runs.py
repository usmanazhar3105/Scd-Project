from collections.abc import AsyncGenerator
from datetime import UTC, datetime

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from src.config import settings
from src.database import get_db
from src.limiter import limiter
from src.models.approval import Approval
from src.models.conversation import Conversation
from src.models.user import User
from src.repositories import ideas as repo
from src.schemas.run import (
    ApproveBody,
    ClarifyingAnswerRequest,
    ClarifyingAnswerResponse,
    DiscoverBody,
    ValidateBody,
)
from src.security import get_current_user
from src.services import orchestrator, runs

router = APIRouter(tags=["Runs"])


@router.post("/validate", status_code=status.HTTP_202_ACCEPTED, summary="Validate an idea")
@limiter.limit(settings.RATE_LIMIT_RUNS)
async def validate(
    request: Request,
    payload: ValidateBody,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    idea, title, description = None, payload.title, payload.description
    if payload.idea_id:
        idea = await repo.owned_idea(db, payload.idea_id, current_user)
        versions = await repo.versions_of(db, idea.id)
        if not versions:
            raise HTTPException(status.HTTP_409_CONFLICT, "This idea has no text.")
        title, description = idea.title, versions[-1].text
    assert title and description  # ValidateBody or the stored idea gives both
    return await runs.start_validate(
        db, current_user, idea, title, description, payload.niche, payload.refresh
    )


@router.post("/discover", status_code=status.HTTP_202_ACCEPTED, summary="Discover and validate ideas")
@limiter.limit(settings.RATE_LIMIT_RUNS)
async def discover(
    request: Request,
    payload: DiscoverBody,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    return await runs.start_discover(db, current_user, payload.niche_wish)


@router.get("/runs/{id}", summary="Status and result of a run")
@limiter.limit("240/minute")
async def get_run(
    request: Request,
    id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    run = await repo.owned_run(db, id, current_user)
    kind, idea_id = run.kind, run.idea_id
    state = await runs.sync(db, run)
    return state | {"run_id": id, "kind": kind, "idea_id": str(idea_id) if idea_id else None}


@router.get("/runs/{id}/events", summary="Live progress stream (SSE)")
@limiter.limit(settings.RATE_LIMIT_DEFAULT)
async def run_events(
    request: Request,
    id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    await repo.owned_run(db, id, current_user)
    await db.close()  # Do not hold a connection while the stream is open.

    async def relay() -> AsyncGenerator[bytes, None]:
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(10.0, read=60.0)) as client:
                url = f"{settings.ORCHESTRATOR_URL}/runs/{id}/events"
                async with client.stream("GET", url) as response:
                    if response.status_code != 200:
                        yield b'data: {"type": "stream_unavailable"}\n\n'
                        return
                    async for chunk in response.aiter_bytes():
                        yield chunk
        except httpx.HTTPError:
            yield b'data: {"type": "stream_unavailable"}\n\n'

    return StreamingResponse(
        relay(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post(
    "/runs/{id}/answer",
    response_model=ClarifyingAnswerResponse,
    summary="Answer a clarifying question",
)
@limiter.limit(settings.RATE_LIMIT_DEFAULT)
async def submit_clarifying_answer(
    request: Request,
    id: str,
    payload: ClarifyingAnswerRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ClarifyingAnswerResponse:
    run = await repo.owned_run(db, id, current_user)
    await orchestrator.call("POST", f"/runs/{id}/answer", {"answer": payload.answer})

    recorded_at = datetime.now(UTC)
    if run.idea_id:
        turn = {
            "role": "user",
            "type": "clarifying_answer",
            "run_id": id,
            "question": payload.question,
            "content": payload.answer,
            "metadata": payload.metadata,
            "timestamp": recorded_at.isoformat(),
        }
        conversation = await db.get(Conversation, run.idea_id)
        if conversation:
            conversation.turns = [*conversation.turns, turn]
        else:
            db.add(Conversation(idea_id=run.idea_id, turns=[turn]))
    run.status = "running"
    await db.commit()
    return ClarifyingAnswerResponse(
        run_id=id, answer=payload.answer, question=payload.question, recorded_at=recorded_at
    )


@router.post("/runs/{id}/approve", summary="Approve or decline an expensive step")
@limiter.limit(settings.RATE_LIMIT_DEFAULT)
async def approve(
    request: Request,
    id: str,
    payload: ApproveBody,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    run = await repo.owned_run(db, id, current_user)
    # The orchestrator refuses a run that is not waiting, so record only after it agrees.
    state = await orchestrator.call("GET", f"/runs/{id}")
    action = (state.get("approval") or {}).get("action", "expensive_step")
    answer = await orchestrator.call("POST", f"/runs/{id}/approve", {"approved": payload.approved})
    db.add(Approval(run_id=id, action=action, decision="APPROVED" if payload.approved else "REJECTED"))
    run.status = "running"
    await db.commit()
    return answer
