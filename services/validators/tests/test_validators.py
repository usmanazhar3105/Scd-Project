import sys
import uuid
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient

# Ensure path isolation
validators_dir = str(Path(__file__).resolve().parent.parent)
tests_dir = str(Path(__file__).resolve().parent)
if sys.path[0] != validators_dir:
    sys.path.insert(0, validators_dir)
if tests_dir not in sys.path:
    sys.path.insert(0, tests_dir)

for mod in list(sys.modules.keys()):
    if mod == "src" or mod.startswith("src."):
        mod_file = getattr(sys.modules[mod], "__file__", "") or ""
        if not mod_file.startswith(validators_dir):
            del sys.modules[mod]

from src.kb_client import kb_client
from src.schemas import IdeaInput, ProfileInput
from src.scorers.competition import competition_scorer
from src.scorers.demand_pain import demand_pain_scorer
from src.scorers.feasibility import feasibility_scorer
from src.scorers.risk import risk_scorer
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
    assert data_h["service"] == "validators"

    # GET /ready
    res_r = await async_client.get("/ready")
    assert res_r.status_code == 200
    data_r = res_r.json()
    assert data_r["status"] == "ready"
    assert "kb_service" in data_r
    assert "scorer_service" in data_r
    assert "agentops_service" in data_r
    assert "demand_pain" in data_r["rubrics_available"]


# ==============================================================================
# 2. Demand Pain Scorer
# ==============================================================================
@pytest.mark.asyncio
async def test_demand_pain_scorer():
    run_id = f"test_run_{uuid.uuid4().hex[:8]}"
    idea = IdeaInput(
        title="Postgres Index Sentinel",
        description="Automated detector of missing composite indexes.",
        niche="database",
    )
    profile = ProfileInput(skills=["python", "postgres"])

    mock_evidence = [
        {
            "evidence_id": "ev-01",
            "card_id": "card-db-01",
            "quote": "Our queries are slow and developers struggle with broken composite indexes.",
            "source": "hackernews",
            "url": "https://news.ycombinator.com/item?id=1",
        },
        {
            "evidence_id": "ev-02",
            "card_id": "card-db-02",
            "quote": "Major pain point with unindexed table joins causing production lag.",
            "source": "reddit",
            "url": "https://reddit.com/r/startups/1",
        },
    ]

    with patch.object(kb_client, "search", new_callable=AsyncMock) as mock_search:
        mock_search.return_value = mock_evidence
        res = await demand_pain_scorer.score(idea, profile, run_id)

    assert res.dimension == "demand_pain"
    assert res.score is not None
    assert 0.0 <= res.score <= 5.0
    assert 0.0 <= res.confidence <= 1.0
    assert len(res.evidence_ids) == 2
    assert "complaint_count" in res.features
    assert res.features["sources_count"] == 2
    assert res.features["diversity_score"] > 0.0

    # Verify trace
    traces = [t for t in tracer.in_memory_traces if t["run_id"] == run_id and t["agent_name"] == "scorer_demand_pain"]
    assert len(traces) == 1
    assert traces[0]["status"] == "completed"


# ==============================================================================
# 3. Competition Scorer
# ==============================================================================
@pytest.mark.asyncio
async def test_competition_scorer():
    run_id = f"test_run_{uuid.uuid4().hex[:8]}"
    idea = IdeaInput(
        title="AgentTrace",
        description="Deterministic replay engine for LLM agents.",
        niche="ai-agents",
    )
    profile = ProfileInput(skills=["python", "ai"])

    mock_evidence = [
        {
            "evidence_id": "ev-comp-01",
            "card_id": "card-ai-01",
            "quote": "Alternative agent debugger platform launched last month.",
            "source": "github",
            "url": "https://github.com/test/repo",
        }
    ]

    with patch.object(kb_client, "search", new_callable=AsyncMock) as mock_search:
        mock_search.return_value = mock_evidence
        res = await competition_scorer.score(idea, profile, run_id)

    assert res.dimension == "competition"
    assert res.score is not None
    assert 0.0 <= res.score <= 5.0
    assert len(res.evidence_ids) == 1
    assert "competitor_count" in res.features
    assert res.features["competitor_count"] == 1

    traces = [t for t in tracer.in_memory_traces if t["run_id"] == run_id and t["agent_name"] == "scorer_competition"]
    assert len(traces) == 1


# ==============================================================================
# 4. Feasibility Scorer
# ==============================================================================
@pytest.mark.asyncio
async def test_feasibility_scorer():
    run_id = f"test_run_{uuid.uuid4().hex[:8]}"
    idea = IdeaInput(
        title="DevAPI Mock",
        description="FastAPI mock server generator with Python.",
        niche="devtools",
    )
    profile = ProfileInput(
        skills=["python", "fastapi", "docker"],
        hours_per_week=20,
        weeks_available=12,
        team_size=2,
        compute="laptop",
        goal="startup",
    )

    mock_evidence = [
        {
            "evidence_id": "ev-fe-01",
            "card_id": "card-dev-01",
            "quote": "FastAPI mock generator library architecture and open-source SDK.",
            "source": "github",
            "url": "https://github.com/test/mock",
        }
    ]

    with patch.object(kb_client, "search", new_callable=AsyncMock) as mock_search:
        mock_search.return_value = mock_evidence
        res = await feasibility_scorer.score(idea, profile, run_id)

    assert res.dimension == "feasibility"
    assert res.score is not None
    assert 0.0 <= res.score <= 5.0
    assert res.features["skills_match_ratio"] >= 0.5
    assert res.features["hours_available_total"] == 20 * 12 * 2
    assert res.features["feasibility_ratio"] > 1.0


# ==============================================================================
# 5. Risk Scorer
# ==============================================================================
@pytest.mark.asyncio
async def test_risk_scorer():
    run_id = f"test_run_{uuid.uuid4().hex[:8]}"
    idea = IdeaInput(
        title="Twitter Sync",
        description="Scrapes tweets and syncs to database.",
        niche="social",
    )
    profile = ProfileInput(skills=["python"])

    mock_evidence = [
        {
            "evidence_id": "ev-risk-01",
            "card_id": "card-risk-01",
            "quote": "Platform ban and strict API rate limits enforced for scraping.",
            "source": "hackernews",
            "url": "https://news.ycombinator.com/item?id=ban",
        }
    ]

    with patch.object(kb_client, "search", new_callable=AsyncMock) as mock_search:
        mock_search.return_value = mock_evidence
        res = await risk_scorer.score(idea, profile, run_id)

    assert res.dimension == "risk"
    assert res.score is not None
    assert 0.0 <= res.score <= 5.0
    assert "platform_dependency_count" in res.features


# ==============================================================================
# 6. Abstention Rule (Evidence IDs empty -> score = null)
# ==============================================================================
@pytest.mark.asyncio
async def test_abstention_when_no_evidence_returned():
    run_id = f"test_run_{uuid.uuid4().hex[:8]}"
    idea = IdeaInput(
        title="Unknown Arcane Tech",
        description="Something without any footprint in the universe.",
        niche="quantum",
    )
    profile = ProfileInput(skills=["python"])

    with patch.object(kb_client, "search", new_callable=AsyncMock) as mock_search:
        mock_search.return_value = []  # No evidence found

        res_demand = await demand_pain_scorer.score(idea, profile, run_id)
        assert res_demand.score is None
        assert res_demand.confidence == 0.0
        assert res_demand.evidence_ids == []
        assert "Abstaining" in res_demand.reason

        res_comp = await competition_scorer.score(idea, profile, run_id)
        assert res_comp.score is None
        assert "Abstaining" in res_comp.reason


# ==============================================================================
# 7. POST /score-idea Parallel Execution
# ==============================================================================
@pytest.mark.asyncio
async def test_score_idea_endpoint_parallel_execution(async_client: AsyncClient):
    payload = {
        "idea": {
            "title": "Postgres QueryShield",
            "description": "Continuous monitoring and auto-synthesis of missing Postgres indexes.",
            "niche": "database",
        },
        "profile": {
            "skills": ["python", "postgres", "sql", "fastapi"],
            "hours_per_week": 25,
            "weeks_available": 10,
            "team_size": 2,
            "compute": "laptop",
            "goal": "startup",
            "interests": ["database"],
        },
    }

    mock_evidence = [
        {
            "evidence_id": f"ev-{i}",
            "card_id": f"card-ref-{i}",
            "quote": f"Documented database performance bottleneck and query index pain point {i}.",
            "source": "hackernews" if i % 2 == 0 else "github",
            "url": f"https://github.com/repo-{i}",
        }
        for i in range(1, 4)
    ]

    with patch.object(kb_client, "search", new_callable=AsyncMock) as mock_search:
        mock_search.return_value = mock_evidence

        res = await async_client.post("/score-idea", json=payload)
        assert res.status_code == 200
        data = res.json()

        assert "run_id" in data
        assert data["run_id"].startswith("run_val_")
        assert len(data["scores"]) == 4

        dimensions = {s["dimension"]: s for s in data["scores"]}
        assert "demand_pain" in dimensions
        assert "competition" in dimensions
        assert "feasibility" in dimensions
        assert "risk" in dimensions

        for _dim_name, score_obj in dimensions.items():
            assert score_obj["score"] is not None
            assert 0.0 <= score_obj["score"] <= 5.0
            assert 0.0 <= score_obj["confidence"] <= 1.0
            assert len(score_obj["evidence_ids"]) >= 1
            assert "features" in score_obj
            assert score_obj["rubric_version"] == "1.0.0"
            assert score_obj["model"] == "scoring-model-v1"

        # Verify all 4 scorers were traced to M13 AgentOps
        run_traces = [t for t in tracer.in_memory_traces if t["run_id"] == data["run_id"]]
        assert len(run_traces) == 4
        agent_names = {t["agent_name"] for t in run_traces}
        assert agent_names == {
            "scorer_demand_pain",
            "scorer_competition",
            "scorer_feasibility",
            "scorer_risk",
        }
