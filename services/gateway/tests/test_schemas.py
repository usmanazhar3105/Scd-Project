import uuid
from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from src.schemas import (
    ApprovalCreate,
    ApprovalResponse,
    ComputeEnum,
    ConversationCreate,
    ConversationResponse,
    DimensionScoreCreate,
    GoalEnum,
    IdeaCreate,
    IdeaSourceEnum,
    IdeaVersionCreate,
    IdeaVersionResponse,
    ProfileCreate,
    ProfileUpdate,
    TraceIndexCreate,
    TraceIndexResponse,
    UserCreate,
    UserResponse,
    VerdictCreate,
    VerdictEnum,
)


# ==============================================================================
# User Schemas Tests
# ==============================================================================
def test_user_create_valid():
    user = UserCreate(email="founder@example.com", password="secure_password_123")
    assert user.email == "founder@example.com"
    assert user.password == "secure_password_123"


def test_user_create_invalid_email():
    with pytest.raises(ValidationError) as exc_info:
        UserCreate(email="not-an-email", password="secure_password_123")
    assert "value is not a valid email address" in str(exc_info.value)


def test_user_response():
    uid = uuid.uuid4()
    now = datetime.now(UTC)
    user_res = UserResponse(
        id=uid,
        email="test@startup.io",
        hash="$2b$12$eXamp1eHashValue",
        created_at=now,
    )
    assert user_res.id == uid
    assert user_res.email == "test@startup.io"
    assert user_res.hash == "$2b$12$eXamp1eHashValue"
    assert user_res.created_at == now


# ==============================================================================
# Profile Schemas Tests
# ==============================================================================
def test_profile_create_valid():
    uid = uuid.uuid4()
    profile = ProfileCreate(
        user_id=uid,
        skills=["Python", "FastAPI", "React", "Docker"],
        hours_per_week=20,
        weeks_available=12,
        team_size=2,
        compute=ComputeEnum.free_gpu,
        goal=GoalEnum.startup,
        interests=["AI Agents", "Developer Tools", "EdTech"],
    )
    assert profile.user_id == uid
    assert len(profile.skills) == 4
    assert profile.compute == ComputeEnum.free_gpu
    assert profile.goal == GoalEnum.startup
    assert profile.team_size == 2


def test_profile_invalid_compute():
    uid = uuid.uuid4()
    with pytest.raises(ValidationError):
        ProfileCreate(
            user_id=uid,
            skills=["Rust"],
            compute="quantum_cluster",  # type: ignore[arg-type]
        )


def test_profile_invalid_goal():
    uid = uuid.uuid4()
    with pytest.raises(ValidationError):
        ProfileCreate(
            user_id=uid,
            skills=["Python"],
            goal="world_domination",  # type: ignore[arg-type]
        )


def test_profile_invalid_hours():
    uid = uuid.uuid4()
    with pytest.raises(ValidationError):
        ProfileCreate(
            user_id=uid,
            hours_per_week=200,  # Max is 168
        )


def test_profile_update_partial():
    update = ProfileUpdate(hours_per_week=30, compute=ComputeEnum.paid)
    assert update.hours_per_week == 30
    assert update.compute == ComputeEnum.paid
    assert update.skills is None


# ==============================================================================
# Idea & IdeaVersion Schemas Tests
# ==============================================================================
def test_idea_create_valid():
    uid = uuid.uuid4()
    idea = IdeaCreate(
        user_id=uid,
        title="AI-Powered Due Diligence Engine",
        source=IdeaSourceEnum.own,
    )
    assert idea.user_id == uid
    assert idea.title == "AI-Powered Due Diligence Engine"
    assert idea.source == IdeaSourceEnum.own


def test_idea_create_generated_source():
    uid = uuid.uuid4()
    idea = IdeaCreate(
        user_id=uid,
        title="Micro-SaaS for Podcast Summaries",
        source=IdeaSourceEnum.generated,
    )
    assert idea.source == IdeaSourceEnum.generated


def test_idea_invalid_source():
    uid = uuid.uuid4()
    with pytest.raises(ValidationError):
        IdeaCreate(
            user_id=uid,
            title="Invalid Idea",
            source="external_feed",  # type: ignore[arg-type]
        )


def test_idea_version_create_and_response():
    idea_id = uuid.uuid4()
    version_id = uuid.uuid4()
    now = datetime.now(UTC)

    create = IdeaVersionCreate(
        idea_id=idea_id,
        version=1,
        text="A platform helping founders validate startup ideas against real demand signals.",
    )
    assert create.idea_id == idea_id
    assert create.version == 1

    response = IdeaVersionResponse(
        id=version_id,
        idea_id=idea_id,
        version=1,
        text=create.text,
        created_at=now,
    )
    assert response.id == version_id
    assert response.text == create.text


# ==============================================================================
# Verdict & DimensionScore Schemas Tests
# ==============================================================================
@pytest.mark.parametrize(
    "verdict_val",
    [
        VerdictEnum.GO,
        VerdictEnum.PIVOT,
        VerdictEnum.NO_GO,
        VerdictEnum.INSUFFICIENT_EVIDENCE,
    ],
)
def test_verdict_create_all_enums(verdict_val):
    vid = uuid.uuid4()
    verdict = VerdictCreate(
        version_id=vid,
        verdict=verdict_val,
        score=82.5,
        confidence=0.88,
    )
    assert verdict.verdict == verdict_val
    assert verdict.score == 82.5
    assert verdict.confidence == 0.88


def test_verdict_invalid_enum():
    vid = uuid.uuid4()
    with pytest.raises(ValidationError):
        VerdictCreate(
            version_id=vid,
            verdict="MAYBE",  # type: ignore[arg-type]
            score=50.0,
            confidence=0.5,
        )


def test_verdict_confidence_range():
    vid = uuid.uuid4()
    with pytest.raises(ValidationError):
        VerdictCreate(
            version_id=vid,
            verdict=VerdictEnum.GO,
            score=90.0,
            confidence=1.5,  # Exceeds max 1.0
        )


def test_dimension_score_create():
    verdict_id = uuid.uuid4()
    dim_score = DimensionScoreCreate(
        verdict_id=verdict_id,
        dimension="demand_pain",
        score=85.0,
        conf=0.90,
        evidence={
            "pain_severity": 4,
            "market_demand": 5,
            "willingness_to_pay": 4,
            "quotes": ["This problem costs me 4 hours daily."],
        },
    )
    assert dim_score.dimension == "demand_pain"
    assert dim_score.score == 85.0
    assert dim_score.conf == 0.90
    assert isinstance(dim_score.evidence, dict)
    assert dim_score.evidence["pain_severity"] == 4


# ==============================================================================
# Approval Schemas Tests
# ==============================================================================
def test_approval_create_and_response():
    aid = uuid.uuid4()
    approval = ApprovalCreate(
        run_id="run_abc_12345",
        action="execute_market_survey_scout",
        decision="APPROVED",
    )
    assert approval.run_id == "run_abc_12345"
    assert approval.decision == "APPROVED"

    res = ApprovalResponse(
        id=aid,
        run_id=approval.run_id,
        action=approval.action,
        decision=approval.decision,
    )
    assert res.id == aid


# ==============================================================================
# TraceIndex Schemas Tests
# ==============================================================================
def test_trace_index_create_and_response():
    trace = TraceIndexCreate(
        run_id="trace_xyz_9876",
        cost=0.0425,
        latency=3.85,
        status="completed",
    )
    assert trace.run_id == "trace_xyz_9876"
    assert trace.cost == 0.0425
    assert trace.latency == 3.85
    assert trace.status == "completed"

    res = TraceIndexResponse.model_validate(trace)
    assert res.run_id == trace.run_id


# ==============================================================================
# Conversation Schemas Tests
# ==============================================================================
def test_conversation_create_and_response():
    idea_id = uuid.uuid4()
    turns = [
        {
            "role": "user",
            "content": "I want to validate a devtool for Postgres query tuning.",
        },
        {"role": "assistant", "content": "What is the primary customer profile?"},
    ]
    conv = ConversationCreate(
        idea_id=idea_id,
        turns=turns,
    )
    assert conv.idea_id == idea_id
    assert len(conv.turns) == 2
    assert conv.turns[0]["role"] == "user"

    res = ConversationResponse(idea_id=idea_id, turns=turns)
    assert res.idea_id == idea_id
    assert len(res.turns) == 2
