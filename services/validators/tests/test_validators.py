from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient

from src.kb_client import KBError, kb_client
from src.schemas import IdeaInput, ProfileInput
from src.scorers.competition import competition_scorer
from src.scorers.demand_pain import demand_pain_scorer
from src.scorers.feasibility import estimate_effort_hours, feasibility_scorer
from src.scorers.risk import risk_scorer
from src.scoring_client import RULES_MODEL, scoring_client
from src.tracer import tracer

DIMENSIONS = {
    "demand_pain",
    "competition",
    "differentiation",
    "feasibility",
    "learning",
    "risk",
}


def item(n: int, source: str, quote: str, title: str = "") -> dict:
    return {
        "evidence_id": f"card_{n}#c0",
        "card_id": f"card_{n}",
        "title": title,
        "quote": quote,
        "source": source,
        "url": f"https://example.com/{n}",
    }


EVIDENCE = [
    item(1, "hackernews", "Slow queries are a painful problem for developers"),
    item(2, "github", "A tool for index analysis. It lacks CI support", "IndexTool"),
    item(3, "reddit", "I wish there was an easier way, manual tuning is broken"),
]

IDEA = IdeaInput(title="Query Guard", description="Python checker for missing indexes in CI")
PROFILE = ProfileInput(skills=["python"], hours_per_week=20)


@pytest.fixture(autouse=True)
def offline_model():
    """The scorer service is not running in unit tests."""
    with patch.object(scoring_client, "scorer_url", "http://127.0.0.1:9"), patch.object(
        scoring_client, "_record_fallback", new=AsyncMock()
    ), patch.object(tracer, "agentops_url", "http://127.0.0.1:9"):
        yield


def search_returns(items):
    return patch.object(kb_client, "search", new=AsyncMock(return_value=items))


async def test_health_and_ready(async_client: AsyncClient):
    assert (await async_client.get("/health")).json()["service"] == "validators"
    data = (await async_client.get("/ready")).json()
    assert set(data["rubrics_available"]) == DIMENSIONS
    assert data["rubric_versions"]["risk"] == "risk@1.1.0"


async def test_score_idea_gives_six_dimensions_with_evidence(async_client: AsyncClient):
    payload = {"idea": IDEA.model_dump(), "profile": PROFILE.model_dump(), "run_id": "run_7"}
    with search_returns(EVIDENCE):
        data = (await async_client.post("/score-idea", json=payload)).json()

    assert data["run_id"] == "run_7"
    assert {s["dimension"] for s in data["scores"]} == DIMENSIONS
    assert {e["evidence_id"] for e in data["evidence"]} == {
        "card_1#c0",
        "card_2#c0",
        "card_3#c0",
    }
    for score in data["scores"]:
        assert 0 <= score["score"] <= 5
        assert score["evidence_ids"]
        assert score["model"] == RULES_MODEL  # honest label when M10 is down
    assert data["fallbacks"] == 6

    agents = {t["agent"] for t in tracer.in_memory_traces if t["run_id"] == "run_7"}
    assert len(agents) == 4


async def test_request_without_niche_is_valid(async_client: AsyncClient):
    payload = {"idea": {"title": "X", "description": "Y", "niche": None}, "profile": {}}
    with search_returns([]):
        response = await async_client.post("/score-idea", json=payload)
    assert response.status_code == 200
    assert all(s["score"] is None for s in response.json()["scores"])


async def test_abstains_without_evidence():
    with search_returns([]):
        scores, evidence, cost, _ = await demand_pain_scorer.run(IDEA, PROFILE, "r")
    assert scores[0].score is None
    assert scores[0].confidence == 0.0
    assert "Abstaining" in scores[0].reason
    assert evidence == [] and cost == 0.0


async def test_kb_outage_is_an_error_not_missing_evidence(async_client: AsyncClient):
    failing = patch.object(kb_client, "search", new=AsyncMock(side_effect=KBError("down")))
    payload = {"idea": IDEA.model_dump(), "profile": PROFILE.model_dump()}
    with failing:
        response = await async_client.post("/score-idea", json=payload)
    assert response.status_code == 503


async def test_demand_pain_counts_complaints_only():
    quiet = item(4, "github", "A library for charts")
    features = demand_pain_scorer.features(IDEA, PROFILE, [*EVIDENCE, quiet])
    assert features["demand_pain"]["complaint_count"] == 3  # not the quiet item
    assert features["demand_pain"]["n_platforms"] == 3


async def test_competition_names_a_duplicate_product():
    idea = IdeaInput(title="Index Checker", description="checker finds missing database indexes")
    clone = item(5, "github", "Checker that finds missing database indexes", "Index Checker Pro")
    features = competition_scorer.features(idea, PROFILE, [clone])
    assert features["competition"]["duplicate_product"] == "Index Checker Pro"
    assert features["differentiation"]["max_overlap"] >= 0.7


async def test_feasibility_compares_hours_with_effort():
    features = feasibility_scorer.features(IDEA, PROFILE, EVIDENCE)["feasibility"]
    assert features["hours_available_total"] == 240
    assert features["estimated_effort_hours"] == 80
    assert features["skills_match_ratio"] == 1.0
    assert estimate_effort_hours("a mobile marketplace with payments") == 240


async def test_risk_finds_a_blocker_in_the_idea():
    idea = IdeaInput(title="Watcher", description="Record staff screens without their consent")
    features = risk_scorer.features(idea, PROFILE, EVIDENCE)["risk"]
    assert features["blocker"] == "without their consent"
    with search_returns(EVIDENCE):
        scores, *_ = await risk_scorer.run(idea, PROFILE, "r")
    assert scores[0].score == 0.0


async def test_model_answer_with_invented_ids_is_rejected():
    class Reply:
        status_code = 200

        def json(self):
            return {"score": 5, "confidence": 1, "evidence_ids": ["card_999#c0"]}

    with patch("httpx.AsyncClient.post", new=AsyncMock(return_value=Reply())):
        result = await scoring_client.call_scorer("risk", "idea", EVIDENCE, {})
    assert result["fallback"] is True
    assert result["model"] == RULES_MODEL
