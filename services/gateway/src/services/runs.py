"""Start runs, copy their results into the database, and serve the verdict cache."""

import hashlib
import json
import uuid

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.idea import Idea, IdeaVersion
from src.models.run import Run
from src.models.user import User
from src.models.verdict import DimensionScore, Verdict
from src.repositories import ideas as repo
from src.schemas.enums import IdeaSourceEnum, VerdictEnum
from src.services import cache, orchestrator

FINISHED = {"completed", "failed"}


async def profile_payload(db: AsyncSession, user: User) -> dict:
    profile = await repo.profile_of(db, user)
    if not profile or not profile.hours_per_week or not profile.weeks_available:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Set your hours per week and weeks available in your profile first.",
        )
    return {
        "goal": profile.goal.value,
        "hours_per_week": profile.hours_per_week,
        "weeks_available": profile.weeks_available,
        "team_size": profile.team_size,
        "compute": profile.compute.value,
        "skills": profile.skills,
        "interests": profile.interests,
    }


async def cache_key(user_id: uuid.UUID, idea: dict, profile: dict) -> str | None:
    """The key changes with the idea, the profile, the rubrics and the weights."""
    try:
        versions = await orchestrator.call("GET", "/versions", timeout=10.0)
    except HTTPException:
        return None  # Without the versions an old verdict cannot be trusted.
    material = json.dumps([idea, profile, versions], sort_keys=True)
    return f"verdict:{user_id}:{hashlib.sha256(material.encode()).hexdigest()}"


async def start_validate(
    db: AsyncSession,
    user: User,
    idea: Idea | None,
    title: str,
    description: str,
    niche: str | None,
    refresh: bool,
) -> dict:
    user_id = user.id
    idea_id = idea.id if idea else None
    profile = await profile_payload(db, user)
    content = {"title": title, "description": description, "niche": niche}
    key = await cache_key(user_id, content, profile)

    if key and not refresh:
        cached_id = await cache.get(key)
        cached = await db.get(Run, cached_id) if cached_id else None
        if cached and cached.user_id == user_id and cached.status == "completed":
            await orchestrator.record_cache_hit(cached.id)
            return {
                "run_id": cached.id,
                "idea_id": str(cached.idea_id),
                "status": cached.status,
                "cache_hit": True,
            }

    version = 1
    if idea_id:
        versions = await repo.versions_of(db, idea_id)
        version = versions[-1].version if versions else 1

    started = await orchestrator.call(
        "POST", "/validate", {"idea": content, "profile": profile, "version": version}
    )

    if not idea_id:
        idea_id = uuid.uuid4()
        db.add(Idea(id=idea_id, user_id=user_id, title=title, source=IdeaSourceEnum.own))
        db.add(IdeaVersion(idea_id=idea_id, version=version, text=description))
    db.add(Run(id=started["run_id"], user_id=user_id, idea_id=idea_id, kind="validate", cache_key=key))
    await db.commit()
    return {
        "run_id": started["run_id"],
        "idea_id": str(idea_id),
        "status": started["status"],
        "cache_hit": False,
    }


async def start_discover(db: AsyncSession, user: User, niche_wish: str | None) -> dict:
    user_id = user.id
    profile = await profile_payload(db, user)
    started = await orchestrator.call("POST", "/discover", {"profile": profile, "niche_wish": niche_wish})
    db.add(Run(id=started["run_id"], user_id=user_id, kind="discover"))
    await db.commit()
    return {"run_id": started["run_id"], "status": started["status"]}


async def _store_verdict(db: AsyncSession, run_id: str, idea_id: uuid.UUID, state: dict) -> None:
    card = state["verdict"]
    number = state["version"]
    text = state["idea"]["description"]

    version = await repo.version_number(db, idea_id, number)
    if not version:
        version = IdeaVersion(id=uuid.uuid4(), idea_id=idea_id, version=number, text=text)
        db.add(version)
        await db.flush()
    else:
        stored = await repo.latest_verdict(db, version.id)
        if stored and stored.run_id == run_id:
            return
        if not stored:
            version.text = text

    verdict = Verdict(
        version_id=version.id,
        run_id=run_id,
        verdict=VerdictEnum(card["verdict"]),
        score=card["score"],
        confidence=card["confidence"],
        card=card
        | {
            "evidence": state.get("evidence", []),
            "claim_checks": state.get("claim_checks", []),
            "objections": state.get("objections", []),
        },
    )
    for score in state.get("scores", []):
        verdict.dimension_scores.append(
            DimensionScore(
                dimension=score["dimension"],
                score=score.get("score"),
                conf=score.get("confidence") or 0.0,
                evidence={k: score.get(k) for k in ("evidence_ids", "reason", "model", "rubric_version")},
            )
        )
    db.add(verdict)


async def _adopt_discovered(db: AsyncSession, user_id: uuid.UUID, state: dict) -> None:
    """Give each discovered idea an owner, so the user can open and challenge it."""
    for ranked in state.get("ranked_ideas", []):
        existing = await db.get(Run, ranked["run_id"])
        if existing:
            ranked["idea_id"] = str(existing.idea_id)
            continue
        sub_state = await orchestrator.call("GET", f"/runs/{ranked['run_id']}")
        idea_id = uuid.uuid4()
        db.add(
            Idea(
                id=idea_id,
                user_id=user_id,
                title=ranked["idea"]["title"][:255],
                source=IdeaSourceEnum.generated,
            )
        )
        await db.flush()
        db.add(
            Run(
                id=ranked["run_id"],
                user_id=user_id,
                idea_id=idea_id,
                kind="validate",
                status=sub_state["status"],
                state=sub_state,
            )
        )
        await _store_verdict(db, ranked["run_id"], idea_id, sub_state)
        ranked["idea_id"] = str(idea_id)


async def persist(db: AsyncSession, run: Run, state: dict) -> dict:
    """Store a state read from the orchestrator. Safe to repeat."""
    run_id, idea_id, kind, key, user_id = run.id, run.idea_id, run.kind, run.cache_key, run.user_id
    try:
        if state["status"] == "completed":
            if kind == "validate" and state.get("verdict") and idea_id:
                await _store_verdict(db, run_id, idea_id, state)
            if kind == "discover":
                await _adopt_discovered(db, user_id, state)
        run.status = state["status"]
        # A new object, so the JSON column is seen as changed.
        run.state = json.loads(json.dumps(state))
        await db.commit()
    except IntegrityError:
        # Another request stored the same result first.
        await db.rollback()
        return state

    verdict = (state.get("verdict") or {}).get("verdict")
    if key and state["status"] == "completed" and verdict not in (None, "INSUFFICIENT_EVIDENCE"):
        await cache.put(key, run_id)
    return state


async def sync(db: AsyncSession, run: Run) -> dict:
    """Return the current state of a run and store what is new."""
    if run.status in FINISHED and run.state:
        return run.state
    try:
        state = await orchestrator.call("GET", f"/runs/{run.id}")
    except HTTPException as exc:
        if exc.status_code == status.HTTP_404_NOT_FOUND:
            state = (run.state or {}) | {
                "status": "failed",
                "error": "The run was lost when the orchestrator restarted. Start it again.",
            }
            run.status, run.state = "failed", state
            await db.commit()
            return state
        if run.state:
            return run.state
        raise
    return await persist(db, run, state)
