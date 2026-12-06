import sys
import uuid
from pathlib import Path

import pytest
from httpx import AsyncClient

# Ensure path isolation
ideation_dir = str(Path(__file__).resolve().parent.parent)
tests_dir = str(Path(__file__).resolve().parent)
if sys.path[0] != ideation_dir:
    sys.path.insert(0, ideation_dir)
if tests_dir not in sys.path:
    sys.path.insert(0, tests_dir)

for mod in list(sys.modules.keys()):
    if mod == "src" or mod.startswith("src."):
        mod_file = getattr(sys.modules[mod], "__file__", "") or ""
        if not mod_file.startswith(ideation_dir):
            del sys.modules[mod]

from src.agents.gap_analyst import gap_analyst_agent
from src.agents.ideator import ideator_agent
from src.agents.skeptic import skeptic_agent
from src.schemas import GapInput, IdeaItem, ProfileInput
from src.tracer import tracer


# ==============================================================================
# 1. Probes
# ==============================================================================
@pytest.mark.asyncio
async def test_health_and_ready(async_client: AsyncClient):
    # GET /health
    res_h = await async_client.get("/health")
    assert res_h.status_code == 200
    data_h = res_h.json()
    assert data_h["status"] == "ok"
    assert data_h["service"] == "ideation"

    # GET /ready
    res_r = await async_client.get("/ready")
    assert res_r.status_code == 200
    data_r = res_r.json()
    assert data_r["status"] == "ready"
    assert "kb_service" in data_r
    assert "agentops_service" in data_r
    assert data_r["claude_model"] == "claude-sonnet-4-6"


# ==============================================================================
# 2. Ideator Agent Tests
# ==============================================================================
@pytest.mark.asyncio
async def test_ideator_agent():
    run_id = f"test_run_{uuid.uuid4().hex[:8]}"
    gaps = [
        GapInput(
            niche="database",
            gap_description="High complaint volume about unindexed Postgres queries.",
            supporting_card_ids=[
                "c1111111-aaaa-bbbb-cccc-111111111111",
                "c2222222-aaaa-bbbb-cccc-222222222222",
            ],
        )
    ]
    profile = ProfileInput(
        skills=["python", "postgres", "fastapi"],
        hours_per_week=20,
        weeks_available=10,
        team_size=1,
        compute="laptop",
        goal="startup",
        interests=["database", "devtools"],
    )

    ideas = await ideator_agent.propose_ideas(
        run_id=run_id,
        gaps=gaps,
        profile=profile,
        count=5,
        round_number=1,
    )

    assert len(ideas) >= 1
    # Verify every idea cites at least 2 card ids
    for idea in ideas:
        assert len(idea.gap_evidence_ids) >= 2, f"Idea '{idea.title}' cited < 2 card ids"
        assert idea.title
        assert idea.description
        assert idea.niche

    # Verify trace was emitted to M13
    matching_traces = [t for t in tracer.in_memory_traces if t.run_id == run_id and t.agent_name == "ideator"]
    assert len(matching_traces) >= 1
    assert matching_traces[0].status == "completed"
    assert matching_traces[0].cost > 0.0


# ==============================================================================
# 3. Gap Analyst Agent Tests
# ==============================================================================
@pytest.mark.asyncio
async def test_gap_analyst_agent():
    run_id = f"test_run_{uuid.uuid4().hex[:8]}"
    ideas = [
        IdeaItem(
            id=str(uuid.uuid4()),
            title="IndexOptimizer",
            description="Autonomous database index analyzer.",
            niche="database",
            gap_evidence_ids=["c-gap-01", "c-gap-02"],
        )
    ]

    enriched = await gap_analyst_agent.enrich_ideas(
        run_id=run_id,
        ideas=ideas,
        round_number=1,
    )

    assert len(enriched) == 1
    # Verify evidence_ids were added
    assert len(enriched[0].evidence_ids) >= 1

    # Verify trace was emitted to M13
    matching_traces = [t for t in tracer.in_memory_traces if t.run_id == run_id and t.agent_name == "gap_analyst"]
    assert len(matching_traces) >= 1
    assert matching_traces[0].status == "completed"


# ==============================================================================
# 4. Skeptic Agent Tests (Removal Rule)
# ==============================================================================
@pytest.mark.asyncio
async def test_skeptic_agent_removal_rule():
    run_id = f"test_run_{uuid.uuid4().hex[:8]}"

    # Idea A will trigger 2 objections (due to keyword 'SyncPulse' in mock fallback)
    idea_a = IdeaItem(
        id=str(uuid.uuid4()),
        title="SyncPulse CDC Pipeline",
        description="CDC pipeline tool",
        niche="data-engineering",
        gap_evidence_ids=["c-01", "c-02"],
        evidence_ids=["ev-01"],
    )

    # Idea B will trigger 1 objection (should survive)
    idea_b = IdeaItem(
        id=str(uuid.uuid4()),
        title="IndexLens Visualizer",
        description="Visual query plan viewer",
        niche="database",
        gap_evidence_ids=["c-03", "c-04"],
        evidence_ids=["ev-02"],
    )

    evaluated = await skeptic_agent.evaluate_ideas(
        run_id=run_id,
        ideas=[idea_a, idea_b],
        round_number=1,
    )

    assert len(evaluated) == 2

    # Idea A has 2 objections with evidence -> marked for removal
    assert len(evaluated[0].objections) >= 2
    assert evaluated[0].survived is False
    assert "Marked for removal" in (evaluated[0].elimination_reason or "")

    # Idea B has 1 objection -> survived
    assert len(evaluated[1].objections) < 2
    assert evaluated[1].survived is True

    # Verify trace was emitted to M13
    matching_traces = [t for t in tracer.in_memory_traces if t.run_id == run_id and t.agent_name == "skeptic"]
    assert len(matching_traces) >= 1


# ==============================================================================
# 5. POST /generate Debate Loop Tests
# ==============================================================================
@pytest.mark.asyncio
async def test_generate_endpoint_debate_loop(async_client: AsyncClient):
    payload = {
        "profile": {
            "skills": ["python", "react", "fastapi"],
            "hours_per_week": 25,
            "weeks_available": 12,
            "team_size": 2,
            "compute": "free_gpu",
            "goal": "startup",
            "interests": ["database", "ai-agents"],
        },
        "gaps": [
            {
                "niche": "database",
                "gap_description": "Slow query join degradation in production.",
                "supporting_card_ids": [
                    "card-db-001",
                    "card-db-002",
                ],
            }
        ],
        "max_rounds": 2,
    }

    res = await async_client.post("/generate", json=payload)
    assert res.status_code == 200
    data = res.json()

    assert data["status"] == "completed"
    assert data["run_id"].startswith("run_ideation_")
    assert data["rounds_completed"] >= 1
    assert data["total_surviving"] >= 1
    assert len(data["ideas"]) == data["total_surviving"]

    # Verify returned ideas survived and have all evidence cited
    for idea in data["ideas"]:
        assert idea["survived"] is True
        assert len(idea["gap_evidence_ids"]) >= 2
        assert len(idea["evidence_ids"]) >= 1
        assert "title" in idea
        assert "niche" in idea

    # Verify every agent call was traced to M13
    assert len(data["traces"]) >= 3  # At least ideator, gap_analyst, skeptic
    agent_names = [t["agent_name"] for t in data["traces"]]
    assert "ideator" in agent_names
    assert "gap_analyst" in agent_names
    assert "skeptic" in agent_names


@pytest.mark.asyncio
async def test_generate_with_auto_gap_fetch(async_client: AsyncClient):
    # Request without explicit gaps: service fetches from KB/Analyst fallback
    payload = {
        "profile": {
            "skills": ["typescript", "python"],
            "hours_per_week": 15,
            "weeks_available": 8,
            "team_size": 1,
            "compute": "laptop",
            "goal": "portfolio",
            "interests": ["devtools"],
        },
        "max_rounds": 1,
    }

    res = await async_client.post("/generate", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "completed"
    assert len(data["ideas"]) >= 1
    assert len(data["traces"]) >= 3


# ==============================================================================
# 6. Nothing is invented
# ==============================================================================
@pytest.mark.asyncio
async def test_unknown_citations_drop_the_idea(monkeypatch):
    async def cites_unknown(*_args, **_kwargs):
        return '[{"title": "T", "description": "D", "gap_evidence_ids": ["made-up-1", "made-up-2"]}]', 0.0, 0.0

    monkeypatch.setattr("src.claude_client.claude_client.call_claude", cites_unknown)
    gaps = [GapInput(niche="x", gap_description="y", supporting_card_ids=["a", "b"])]
    profile = ProfileInput(skills=["python"])

    assert await ideator_agent.propose_ideas("r", gaps, profile) == []


@pytest.mark.asyncio
async def test_no_model_is_an_error_not_a_stock_answer(async_client: AsyncClient, monkeypatch):
    from src.claude_client import ClaudeClient, claude_client

    monkeypatch.setattr(claude_client, "call_claude", ClaudeClient.call_claude.__get__(claude_client))
    monkeypatch.setattr(claude_client, "_client", None)

    res = await async_client.post("/generate", json={"profile": {"skills": []}})

    assert res.status_code == 503
    assert "ANTHROPIC_API_KEY" in res.json()["detail"]
