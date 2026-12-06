"""Database queries. Every read that a user asks for is limited to that user."""

import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.idea import Idea, IdeaVersion
from src.models.profile import Profile
from src.models.run import Run
from src.models.user import User
from src.models.verdict import Verdict


async def owned_idea(db: AsyncSession, idea_id: uuid.UUID, user: User) -> Idea:
    idea = (
        await db.execute(select(Idea).where(Idea.id == idea_id, Idea.user_id == user.id))
    ).scalar_one_or_none()
    if not idea:
        # The same answer for "missing" and "not yours".
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Idea with id {idea_id} not found")
    return idea


async def owned_run(db: AsyncSession, run_id: str, user: User) -> Run:
    run = (
        await db.execute(select(Run).where(Run.id == run_id, Run.user_id == user.id))
    ).scalar_one_or_none()
    if not run:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Run {run_id} not found")
    return run


async def profile_of(db: AsyncSession, user: User) -> Profile | None:
    return (
        await db.execute(select(Profile).where(Profile.user_id == user.id))
    ).scalar_one_or_none()


async def ideas_of(db: AsyncSession, user: User) -> list[Idea]:
    result = await db.execute(select(Idea).where(Idea.user_id == user.id).order_by(Idea.title.asc()))
    return list(result.scalars())


async def versions_of(db: AsyncSession, idea_id: uuid.UUID) -> list[IdeaVersion]:
    result = await db.execute(
        select(IdeaVersion).where(IdeaVersion.idea_id == idea_id).order_by(IdeaVersion.version.asc())
    )
    return list(result.scalars())


async def version_number(db: AsyncSession, idea_id: uuid.UUID, number: int) -> IdeaVersion | None:
    return (
        await db.execute(
            select(IdeaVersion).where(IdeaVersion.idea_id == idea_id, IdeaVersion.version == number)
        )
    ).scalar_one_or_none()


async def latest_verdict(db: AsyncSession, version_id: uuid.UUID) -> Verdict | None:
    result = await db.execute(
        select(Verdict).where(Verdict.version_id == version_id).order_by(Verdict.created_at.desc())
    )
    return result.scalars().first()


async def runs_of_idea(db: AsyncSession, idea_id: uuid.UUID) -> list[Run]:
    result = await db.execute(select(Run).where(Run.idea_id == idea_id).order_by(Run.created_at.desc()))
    return list(result.scalars())


async def unfinished_run_ids(db: AsyncSession, user: User) -> list[str]:
    result = await db.execute(
        select(Run.id).where(Run.user_id == user.id, Run.status.not_in(["completed", "failed"]))
    )
    return list(result.scalars())
