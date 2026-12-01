import uuid

import pytest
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


@pytest.mark.asyncio
async def test_get_idea_versions(async_client: AsyncClient):
    from src.models.idea import Idea, IdeaVersion
    from src.models.user import User
    from tests.conftest import TestingSessionLocal

    idea_id = uuid.uuid4()
    user_id = uuid.uuid4()

    async with TestingSessionLocal() as session:
        user = User(id=user_id, email="versions_test@example.com", hash="pwdhash")
        idea = Idea(
            id=idea_id,
            user_id=user_id,
            title="Versioned Idea",
            source=IdeaSourceEnum.generated,
        )
        v1 = IdeaVersion(
            id=uuid.uuid4(), idea_id=idea_id, version=1, text="Initial draft of idea"
        )
        v2 = IdeaVersion(
            id=uuid.uuid4(),
            idea_id=idea_id,
            version=2,
            text="Refined problem statement",
        )
        session.add_all([user, idea, v1, v2])
        await session.commit()

    res = await async_client.get(f"/ideas/{idea_id}/versions")
    assert res.status_code == 200
    versions = res.json()
    assert len(versions) == 2
    assert versions[0]["version"] == 1
    assert versions[0]["text"] == "Initial draft of idea"
    assert versions[1]["version"] == 2


@pytest.mark.asyncio
async def test_get_idea_versions_not_found(async_client: AsyncClient):
    random_id = uuid.uuid4()
    res = await async_client.get(f"/ideas/{random_id}/versions")
    assert res.status_code == 404
    assert f"Idea with id {random_id} not found" in res.json()["detail"]


# ==============================================================================
# 4. Runs Endpoints: POST /runs/{id}/answer
# ==============================================================================
@pytest.mark.asyncio
async def test_submit_clarifying_answer(async_client: AsyncClient):
    payload = {
        "answer": "Our target audience is early-stage B2B SaaS founders.",
        "question": "What is the primary customer profile?",
        "metadata": {"stage": "pre-seed"},
    }
    res = await async_client.post("/runs/run_test_123/answer", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "recorded"
    assert data["run_id"] == "run_test_123"
    assert data["answer"] == payload["answer"]
    assert data["question"] == payload["question"]
    assert "recorded_at" in data


@pytest.mark.asyncio
async def test_submit_clarifying_answer_with_idea_conversation(
    async_client: AsyncClient,
):
    from src.models.idea import Idea
    from src.models.user import User
    from tests.conftest import TestingSessionLocal

    user_id = uuid.uuid4()
    idea_id = uuid.uuid4()

    async with TestingSessionLocal() as session:
        user = User(id=user_id, email="conv_test@example.com", hash="pwd")
        idea = Idea(
            id=idea_id,
            user_id=user_id,
            title="Conversation Idea",
            source=IdeaSourceEnum.own,
        )
        session.add_all([user, idea])
        await session.commit()

    payload = {
        "answer": "We will charge $49/month per seat.",
        "question": "What is the monetization model?",
    }
    res = await async_client.post(f"/runs/{idea_id}/answer", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "recorded"
    assert data["run_id"] == str(idea_id)


@pytest.mark.asyncio
async def test_submit_clarifying_answer_validation_error(async_client: AsyncClient):
    # Empty answer should be rejected
    res = await async_client.post("/runs/run_empty/answer", json={"answer": ""})
    assert res.status_code == 422


# ==============================================================================
# 5. Approvals Endpoints: POST /approve
# ==============================================================================
@pytest.mark.asyncio
async def test_store_approval_approved(async_client: AsyncClient):
    payload = {
        "run_id": "run_987654",
        "action": "execute_external_reddit_scraping",
        "decision": "APPROVED",
    }
    res = await async_client.post("/approve", json=payload)
    assert res.status_code == 201
    data = res.json()
    assert "id" in data
    assert data["run_id"] == "run_987654"
    assert data["action"] == "execute_external_reddit_scraping"
    assert data["decision"] == "APPROVED"


@pytest.mark.asyncio
async def test_store_approval_declined(async_client: AsyncClient):
    payload = {
        "run_id": "run_112233",
        "action": "launch_paid_ad_campaign_survey",
        "decision": "REJECTED",
    }
    res = await async_client.post("/approve", json=payload)
    assert res.status_code == 201
    data = res.json()
    assert data["decision"] == "REJECTED"


@pytest.mark.asyncio
async def test_store_approval_validation_error(async_client: AsyncClient):
    # Missing required 'action' and 'decision'
    res = await async_client.post("/approve", json={"run_id": "incomplete_run"})
    assert res.status_code == 422
