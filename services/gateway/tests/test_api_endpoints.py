import uuid
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import HTTPException
from httpx import AsyncClient

from src.schemas.enums import IdeaSourceEnum


# ==============================================================================
# 1. Authentication Endpoints: /auth/register & /auth/login
# ==============================================================================
@pytest.mark.asyncio
async def test_register_success(async_client: AsyncClient):
    payload = {
        "email": "founder@startup.io",
        "password": "strongpassword123",
    }
    response = await async_client.post("/auth/register", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["email"] == "founder@startup.io"
    assert "user_id" in data


@pytest.mark.asyncio
async def test_register_duplicate_email(async_client: AsyncClient):
    payload = {
        "email": "duplicate@startup.io",
        "password": "strongpassword123",
    }
    res1 = await async_client.post("/auth/register", json=payload)
    assert res1.status_code == 201

    res2 = await async_client.post("/auth/register", json=payload)
    assert res2.status_code == 400
    assert "Email already registered" in res2.json()["detail"]


@pytest.mark.asyncio
async def test_register_validation_errors(async_client: AsyncClient):
    # Invalid email
    res1 = await async_client.post(
        "/auth/register",
        json={"email": "not-valid-email", "password": "password123"},
    )
    assert res1.status_code == 422

    # Password too short (< 6 chars)
    res2 = await async_client.post(
        "/auth/register",
        json={"email": "valid@test.com", "password": "123"},
    )
    assert res2.status_code == 422


@pytest.mark.asyncio
async def test_login_success(async_client: AsyncClient):
    # Register first
    await async_client.post(
        "/auth/register",
        json={"email": "login_user@startup.io", "password": "mypassword123"},
    )

    # Login
    response = await async_client.post(
        "/auth/login",
        json={"email": "login_user@startup.io", "password": "mypassword123"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["email"] == "login_user@startup.io"


@pytest.mark.asyncio
async def test_login_wrong_password(async_client: AsyncClient):
    await async_client.post(
        "/auth/register",
        json={"email": "wrongpwd@startup.io", "password": "correctpassword"},
    )
    response = await async_client.post(
        "/auth/login",
        json={"email": "wrongpwd@startup.io", "password": "wrongpassword"},
    )
    assert response.status_code == 401
    assert "Invalid email or password" in response.json()["detail"]


@pytest.mark.asyncio
async def test_login_non_existent_user(async_client: AsyncClient):
    response = await async_client.post(
        "/auth/login",
        json={"email": "unknown@startup.io", "password": "somepassword"},
    )
    assert response.status_code == 401


# ==============================================================================
# 2. Profile Endpoints: GET /profile & PUT /profile
# ==============================================================================
@pytest.mark.asyncio
async def test_get_profile_requires_auth(async_client: AsyncClient):
    response = await async_client.get("/profile")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_get_and_update_profile(async_client: AsyncClient):
    # Register user
    reg = await async_client.post(
        "/auth/register",
        json={"email": "profile_user@startup.io", "password": "password123"},
    )
    token = reg.json()["access_token"]
    user_id = reg.json()["user_id"]
    headers = {"Authorization": f"Bearer {token}"}

    # GET profile
    get_res = await async_client.get("/profile", headers=headers)
    assert get_res.status_code == 200
    profile_data = get_res.json()
    assert profile_data["user_id"] == user_id
    assert profile_data["skills"] == []

    # PUT profile
    update_payload = {
        "skills": ["Python", "FastAPI", "React", "PostgreSQL"],
        "hours_per_week": 25,
        "weeks_available": 10,
        "team_size": 2,
        "compute": "free_gpu",
        "goal": "startup",
        "interests": ["Agentic AI", "Market Intelligence"],
    }
    put_res = await async_client.put("/profile", json=update_payload, headers=headers)
    assert put_res.status_code == 200
    updated_data = put_res.json()
    assert updated_data["skills"] == ["Python", "FastAPI", "React", "PostgreSQL"]
    assert updated_data["hours_per_week"] == 25
    assert updated_data["compute"] == "free_gpu"
    assert updated_data["goal"] == "startup"


@pytest.mark.asyncio
async def test_update_profile_invalid_enum(async_client: AsyncClient):
    reg = await async_client.post(
        "/auth/register",
        json={"email": "invalid_enum_user@startup.io", "password": "password123"},
    )
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    response = await async_client.put(
        "/profile",
        json={"compute": "quantum_rig"},
        headers=headers,
    )
    assert response.status_code == 422


# ==============================================================================
# 3. Ideas Endpoints: GET /ideas & GET /ideas/{id}/versions
# ==============================================================================
@pytest.mark.asyncio
async def test_list_ideas_requires_auth(async_client: AsyncClient):
    res = await async_client.get("/ideas")
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_list_ideas_authenticated(async_client: AsyncClient):
    reg = await async_client.post(
        "/auth/register",
        json={"email": "ideas_user@startup.io", "password": "password123"},
    )
    token = reg.json()["access_token"]
    user_id = uuid.UUID(reg.json()["user_id"])
    headers = {"Authorization": f"Bearer {token}"}

    # Inject ideas into DB using test session
    from src.models.idea import Idea
    from tests.conftest import TestingSessionLocal

    idea_id = uuid.uuid4()
    async with TestingSessionLocal() as session:
        idea = Idea(
            id=idea_id,
            user_id=user_id,
            title="Automated Market Validation Tool",
            source=IdeaSourceEnum.own,
        )
        session.add(idea)
        await session.commit()

    res = await async_client.get("/ideas", headers=headers)
    assert res.status_code == 200
    ideas = res.json()
    assert len(ideas) == 1
    assert ideas[0]["title"] == "Automated Market Validation Tool"
    assert ideas[0]["source"] == "own"


async def register(client: AsyncClient, email: str) -> dict:
    res = await client.post("/auth/register", json={"email": email, "password": "password123"})
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


async def with_profile(client: AsyncClient, email: str) -> dict:
    headers = await register(client, email)
    await client.put("/profile", json={"hours_per_week": 15, "weeks_available": 12}, headers=headers)
    return headers


def verdict_card(verdict="NO-GO", score=44.0):
    return {
        "verdict": verdict,
        "score": score,
        "confidence": 0.7,
        "stability": "STABLE",
        "gates": {"evidence": "pass"},
        "weights": {"demand_pain": 25},
        "scores": [{"dimension": "demand_pain", "score": 2.0}],
    }


class FakeOrchestrator:
    """Answers like the orchestrator and records what the gateway sent."""

    def __init__(self):
        self.calls = []
        self.runs = {}
        self.weights = "w1"

    def finish(self, run_id, verdict="NO-GO", version=1, score=44.0, **extra):
        self.runs[run_id] = {
            "run_id": run_id,
            "status": "completed",
            "version": version,
            "idea": {"title": "T", "description": "Text of the idea"},
            "verdict": verdict_card(verdict, score),
            "scores": [
                {"dimension": "demand_pain", "score": 2.0, "confidence": 0.5, "evidence_ids": ["c#c0"]},
                {"dimension": "risk", "score": None, "confidence": None},
            ],
            **extra,
        }

    async def call(self, method, path, payload=None, timeout=120.0):
        self.calls.append((method, path, payload))
        if path == "/versions":
            return {"rubrics": "r1", "weights": self.weights}
        if path == "/validate":
            run_id = f"val-{len(self.runs) + 1}"
            self.runs[run_id] = {"run_id": run_id, "status": "queued", "version": payload["version"]}
            return {"run_id": run_id, "status": "queued"}
        if path == "/discover":
            self.runs["disc-1"] = {"run_id": "disc-1", "status": "queued"}
            return {"run_id": "disc-1", "status": "queued"}
        if path.endswith("/approve"):
            return {"status": "resumed", "approved": payload["approved"]}
        if path.endswith("/answer"):
            return {"status": "resumed"}
        if path.endswith("/challenge"):
            run_id = path.split("/")[2]
            self.finish(run_id, "NO-GO", version=2, score=40.0)
            return {"outcome": {"upheld": True, "version": 2}, "run": self.runs[run_id]}
        if path.endswith("/whatif"):
            if payload["changes"]:
                return {"preview": verdict_card("PIVOT", 60.0)}
            self.runs["val-new"] = {"run_id": "val-new", "status": "queued"}
            return {"run_id": "val-new", "version": 2}
        run_id = path.split("/")[2]
        if run_id not in self.runs:
            raise HTTPException(404, "not found")
        return self.runs[run_id]


@pytest.fixture
def orchestrator():
    fake = FakeOrchestrator()
    with (
        patch("src.services.orchestrator.call", fake.call),
        patch("src.services.orchestrator.record_cache_hit", AsyncMock()) as hits,
    ):
        fake.hits = hits
        yield fake


IDEA = {"title": "Index guard", "description": "Find slow joins before release."}


# ==============================================================================
# 4. Runs: auth, ownership, persistence and the verdict cache
# ==============================================================================
@pytest.mark.asyncio
@pytest.mark.parametrize(
    "method,path",
    [
        ("post", "/validate"),
        ("post", "/discover"),
        ("get", "/runs/x"),
        ("get", "/runs/x/events"),
        ("post", "/runs/x/answer"),
        ("post", "/runs/x/approve"),
        ("get", f"/ideas/{uuid.uuid4()}/versions"),
        ("post", f"/ideas/{uuid.uuid4()}/challenge"),
        ("post", f"/ideas/{uuid.uuid4()}/whatif"),
        ("get", "/compare"),
        ("get", "/metrics"),
    ],
)
async def test_routes_require_a_token(async_client: AsyncClient, method, path):
    response = await async_client.request(method, path, json={"answer": "a", "approved": True})
    assert response.status_code in (401, 422)
    assert "access_token" not in response.text


@pytest.mark.asyncio
async def test_validate_needs_a_filled_profile(async_client: AsyncClient, orchestrator):
    headers = await register(async_client, "noprofile@startup.io")
    res = await async_client.post("/validate", json=IDEA, headers=headers)
    assert res.status_code == 400
    assert not [c for c in orchestrator.calls if c[1] == "/validate"]


@pytest.mark.asyncio
async def test_validate_stores_the_verdict_and_caches_it(async_client: AsyncClient, orchestrator):
    headers = await with_profile(async_client, "cache@startup.io")
    first = (await async_client.post("/validate", json=IDEA, headers=headers)).json()
    assert first["cache_hit"] is False

    orchestrator.finish(first["run_id"])
    for _ in range(2):  # reading twice must not store twice
        run = (await async_client.get(f"/runs/{first['run_id']}", headers=headers)).json()
    assert run["status"] == "completed" and run["idea_id"] == first["idea_id"]

    versions = (await async_client.get(f"/ideas/{first['idea_id']}/versions", headers=headers)).json()
    assert len(versions) == 1
    assert versions[0]["verdict"]["verdict"] == "NO-GO"
    ideas = (await async_client.get("/ideas", headers=headers)).json()
    assert ideas[0]["latest"]["verdict"] == "NO-GO"

    again = (await async_client.post("/validate", json=IDEA, headers=headers)).json()
    assert again["cache_hit"] is True and again["run_id"] == first["run_id"]
    orchestrator.hits.assert_awaited_once()

    orchestrator.weights = "w2"  # new weights: the old verdict is not reused
    changed = (await async_client.post("/validate", json=IDEA, headers=headers)).json()
    assert changed["cache_hit"] is False


@pytest.mark.asyncio
async def test_another_user_cannot_see_or_act(async_client: AsyncClient, orchestrator):
    owner = await with_profile(async_client, "owner@startup.io")
    other = await with_profile(async_client, "other@startup.io")
    started = (await async_client.post("/validate", json=IDEA, headers=owner)).json()
    run_id, idea_id = started["run_id"], started["idea_id"]
    orchestrator.finish(run_id)

    for method, path, body in [
        ("get", f"/runs/{run_id}", None),
        ("get", f"/runs/{run_id}/events", None),
        ("post", f"/runs/{run_id}/answer", {"answer": "a"}),
        ("post", f"/runs/{run_id}/approve", {"approved": True}),
        ("get", f"/ideas/{idea_id}/versions", None),
        ("post", f"/ideas/{idea_id}/challenge", {"dimension": "risk"}),
        ("post", f"/ideas/{idea_id}/whatif", {"changes": {"risk": 5}}),
        ("post", "/validate", {"idea_id": idea_id}),
    ]:
        res = await async_client.request(method, path, json=body, headers=other)
        assert res.status_code == 404, path
    assert (await async_client.get("/ideas", headers=other)).json() == []


@pytest.mark.asyncio
async def test_answer_and_approve_reach_the_orchestrator(async_client: AsyncClient, orchestrator):
    headers = await with_profile(async_client, "answer@startup.io")
    run_id = (await async_client.post("/validate", json=IDEA, headers=headers)).json()["run_id"]

    res = await async_client.post(
        f"/runs/{run_id}/answer", json={"answer": "For DBAs", "question": "Who?"}, headers=headers
    )
    assert res.status_code == 200 and res.json()["status"] == "recorded"

    orchestrator.runs[run_id] = {"status": "waiting_approval", "approval": {"action": "deep_search"}}
    res = await async_client.post(f"/runs/{run_id}/approve", json={"approved": False}, headers=headers)
    assert res.json()["approved"] is False
    assert ("POST", f"/runs/{run_id}/approve", {"approved": False}) in orchestrator.calls


@pytest.mark.asyncio
async def test_challenge_whatif_and_compare(async_client: AsyncClient, orchestrator):
    headers = await with_profile(async_client, "versions@startup.io")
    ids = []
    for title in ("One", "Two"):
        started = (
            await async_client.post("/validate", json=IDEA | {"title": title}, headers=headers)
        ).json()
        orchestrator.finish(started["run_id"])
        await async_client.get(f"/runs/{started['run_id']}", headers=headers)
        ids.append(started["idea_id"])

    challenged = await async_client.post(
        f"/ideas/{ids[0]}/challenge", json={"dimension": "demand_pain"}, headers=headers
    )
    assert challenged.json()["outcome"]["upheld"] is True
    versions = (await async_client.get(f"/ideas/{ids[0]}/versions", headers=headers)).json()
    assert [v["version"] for v in versions] == [1, 2]

    preview = await async_client.post(
        f"/ideas/{ids[0]}/whatif", json={"changes": {"risk": 5}}, headers=headers
    )
    assert preview.json()["preview"]["verdict"] == "PIVOT"
    applied = await async_client.post(
        f"/ideas/{ids[0]}/whatif", json={"revision": "Only students"}, headers=headers
    )
    assert applied.json()["run_id"] == "val-new"

    compared = await async_client.get("/compare", params={"ids": ids}, headers=headers)
    assert [row["title"] for row in compared.json()["ideas"]] == ["One", "Two"]
    assert compared.json()["ideas"][0]["score"] == 40.0


@pytest.mark.asyncio
async def test_discovered_ideas_get_an_owner(async_client: AsyncClient, orchestrator):
    headers = await with_profile(async_client, "discover@startup.io")
    run_id = (await async_client.post("/discover", json={}, headers=headers)).json()["run_id"]
    orchestrator.finish("disc-1-1", "GO", score=80.0)
    orchestrator.runs[run_id] = {
        "status": "completed",
        "ranked_ideas": [{"run_id": "disc-1-1", "idea": {"title": "Found idea"}, "verdict": "GO"}],
    }
    run = (await async_client.get(f"/runs/{run_id}", headers=headers)).json()
    idea_id = run["ranked_ideas"][0]["idea_id"]
    ideas = (await async_client.get("/ideas", headers=headers)).json()
    assert [(i["id"], i["source"], i["latest"]["verdict"]) for i in ideas] == [
        (idea_id, "generated", "GO")
    ]


def test_production_refuses_the_default_secret():
    from src.config import Settings

    with pytest.raises(ValueError):
        Settings(APP_ENV="production", SECRET_KEY="")
