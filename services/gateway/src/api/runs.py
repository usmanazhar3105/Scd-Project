import contextlib
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.config import settings
from src.database import get_db
from src.limiter import limiter
from src.models.conversation import Conversation
from src.models.idea import Idea
from src.schemas.run import ClarifyingAnswerRequest, ClarifyingAnswerResponse

router = APIRouter(prefix="/runs", tags=["Runs"])


@router.post(
    "/{id}/answer",
    response_model=ClarifyingAnswerResponse,
    status_code=status.HTTP_200_OK,
    summary="Store a clarifying answer for an idea or run",
)
@limiter.limit(settings.RATE_LIMIT_DEFAULT)
async def submit_clarifying_answer(
    request: Request,
    id: str,
    payload: ClarifyingAnswerRequest,
    db: AsyncSession = Depends(get_db),
) -> ClarifyingAnswerResponse:
    recorded_at = datetime.now(UTC)
    turn_record = {
        "role": "user",
        "type": "clarifying_answer",
        "run_id": id,
        "question": payload.question,
        "content": payload.answer,
        "metadata": payload.metadata,
        "timestamp": recorded_at.isoformat(),
    }

    # If id is a valid UUID, link to Conversation if associated Idea exists
    target_idea_id: uuid.UUID | None = None
    with contextlib.suppress(ValueError):
        target_idea_id = uuid.UUID(id)

    if target_idea_id:
        idea_res = await db.execute(select(Idea).where(Idea.id == target_idea_id))
        idea = idea_res.scalar_one_or_none()
        if idea:
            conv_res = await db.execute(
                select(Conversation).where(Conversation.idea_id == target_idea_id)
            )
            conv = conv_res.scalar_one_or_none()
            if not conv:
                conv = Conversation(idea_id=target_idea_id, turns=[turn_record])
                db.add(conv)
            else:
                existing_turns = list(conv.turns) if conv.turns else []
                existing_turns.append(turn_record)
                conv.turns = existing_turns
            await db.commit()

    return ClarifyingAnswerResponse(
        status="recorded",
        run_id=id,
        answer=payload.answer,
        question=payload.question,
        recorded_at=recorded_at,
    )
