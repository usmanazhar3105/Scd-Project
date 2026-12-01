import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.config import settings
from src.database import get_db
from src.limiter import limiter
from src.models.idea import Idea, IdeaVersion
from src.models.user import User
from src.schemas.idea import IdeaResponse, IdeaVersionResponse
from src.security import get_current_user

router = APIRouter(prefix="/ideas", tags=["Ideas"])


@router.get(
    "",
    response_model=list[IdeaResponse],
    status_code=status.HTTP_200_OK,
    summary="List ideas for authenticated user",
)
@limiter.limit(settings.RATE_LIMIT_DEFAULT)
async def list_user_ideas(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[IdeaResponse]:
    result = await db.execute(
        select(Idea).where(Idea.user_id == current_user.id).order_by(Idea.title.asc())
    )
    ideas = result.scalars().all()
    return [IdeaResponse.model_validate(i) for i in ideas]


@router.get(
    "/{id}/versions",
    response_model=list[IdeaVersionResponse],
    status_code=status.HTTP_200_OK,
    summary="Get all versions of a specific idea",
)
@limiter.limit(settings.RATE_LIMIT_DEFAULT)
async def get_idea_versions(
    request: Request,
    id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> list[IdeaVersionResponse]:
    # 1. Verify idea exists
    idea_result = await db.execute(select(Idea).where(Idea.id == id))
    idea = idea_result.scalar_one_or_none()
    if not idea:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Idea with id {id} not found",
        )

    # 2. Retrieve all versions
    versions_result = await db.execute(
        select(IdeaVersion)
        .where(IdeaVersion.idea_id == id)
        .order_by(IdeaVersion.version.asc())
    )
    versions = versions_result.scalars().all()
    return [IdeaVersionResponse.model_validate(v) for v in versions]
