from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.config import settings
from src.database import get_db
from src.limiter import limiter
from src.models.profile import Profile
from src.models.user import User
from src.schemas.profile import ProfileResponse, ProfileUpdate
from src.security import get_current_user

router = APIRouter(prefix="/profile", tags=["Profile"])


@router.get(
    "",
    response_model=ProfileResponse,
    status_code=status.HTTP_200_OK,
    summary="Get current user profile",
)
@limiter.limit(settings.RATE_LIMIT_DEFAULT)
async def get_profile(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ProfileResponse:
    result = await db.execute(select(Profile).where(Profile.user_id == current_user.id))
    profile = result.scalar_one_or_none()

    if not profile:
        # Create default profile if not present
        profile = Profile(
            user_id=current_user.id,
            skills=[],
            interests=[],
            hours_per_week=0,
            weeks_available=0,
            team_size=1,
        )
        db.add(profile)
        await db.commit()
        await db.refresh(profile)

    return ProfileResponse.model_validate(profile)


@router.put(
    "",
    response_model=ProfileResponse,
    status_code=status.HTTP_200_OK,
    summary="Update current user profile",
)
@limiter.limit(settings.RATE_LIMIT_DEFAULT)
async def update_profile(
    request: Request,
    payload: ProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ProfileResponse:
    result = await db.execute(select(Profile).where(Profile.user_id == current_user.id))
    profile = result.scalar_one_or_none()

    if not profile:
        profile = Profile(
            user_id=current_user.id,
            skills=payload.skills if payload.skills is not None else [],
            interests=payload.interests if payload.interests is not None else [],
            hours_per_week=payload.hours_per_week
            if payload.hours_per_week is not None
            else 0,
            weeks_available=payload.weeks_available
            if payload.weeks_available is not None
            else 0,
            team_size=payload.team_size if payload.team_size is not None else 1,
            compute=payload.compute if payload.compute is not None else profile.compute,
            goal=payload.goal if payload.goal is not None else profile.goal,
        )
        db.add(profile)
    else:
        update_data = payload.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(profile, field, value)

    await db.commit()
    await db.refresh(profile)

    return ProfileResponse.model_validate(profile)
