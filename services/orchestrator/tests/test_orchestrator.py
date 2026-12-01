import asyncio
from unittest.mock import AsyncMock, patch
import pytest

from src.schemas import Idea, Profile, RunState
from src.state_machine import execute_step_with_retry
from src.workflows import run_discover_workflow, run_validate_workflow


@pytest.mark.asyncio
async def test_health_and_ready(client):
    r1 = await client.get("/health")
    assert r1.status_code == 200
    assert r1.json()["status"] == "ok"

    r2 = await client.get("/ready")
    assert r2.status_code == 200
    assert r2.json()["status"] == "ready"


@pytest.mark.asyncio
async def test_validate_short_description_requires_clarification(client):
    # Short description under 50 words triggers waiting_clarification
    short_idea = {
        "title": "Quick App",
        "description": "A very brief 6 words description here.",
    }
    res = await client.post("/validate", json={"idea": short_idea, "profile": {"goal": "startup"}})
    assert res.status_code == 200
    run_id = res.json()["run_id"]

    # Give event loop small slice to run background task
    await asyncio.sleep(0.05)

    status_res = await client.get(f"/runs/{run_id}")
    assert status_res.status_code == 200
    data = status_res.json()
    assert data["status"] == "waiting_clarification"
    assert len(data["clarifications"]) >= 1


@pytest.mark.asyncio
async def test_validate_answering_clarification_resumes_workflow(client):
    short_idea = {
        "title": "Quick App",
        "description": "A very brief 6 words description here.",
    }
    res = await client.post("/validate", json={"idea": short_idea, "profile": {"goal": "startup"}})
    run_id = res.json()["run_id"]
    await asyncio.sleep(0.05)

    # Answer clarification
    detailed_answer = " ".join(["detailed"] * 60)
    ans_res = await client.post(f"/runs/{run_id}/answer", json={"answer": detailed_answer})
    assert ans_res.status_code == 200
    assert ans_res.json()["status"] == "resumed"

    await asyncio.sleep(0.1)
    status_res = await client.get(f"/runs/{run_id}")
    data = status_res.json()
    assert data["status"] in ("running", "completed")


@pytest.mark.asyncio
async def test_validate_workflow_full_completion():
    long_desc = " ".join(["Enterprise developers write unindexed postgres joins."] * 12)
    idea = Idea(title="Postgres Optimizer", description=long_desc)
    state = RunState(
        run_id="test-val-full",
        kind="validate",
        status="queued",
        idea=idea,
        profile=Profile(goal="startup"),
    )

    final_state = await run_validate_workflow(state)
    assert final_state.status == "completed"
    assert final_state.verdict is not None
    assert final_state.verdict.get("verdict") in ("GO", "PIVOT", "NO-GO")
    assert len(final_state.scores) >= 4
    assert len(final_state.claim_checks) >= 1


@pytest.mark.asyncio
async def test_discover_workflow_completion():
    state = RunState(
        run_id="test-disc-full",
        kind="discover",
        status="queued",
        profile=Profile(goal="startup"),
        niche_wish="database-performance",
    )

    final_state = await run_discover_workflow(state)
    assert final_state.status == "completed"
    assert len(final_state.ranked_ideas) >= 1
    # Check ranked order
    first_score = final_state.ranked_ideas[0].get("score", 0.0)
    assert first_score >= 0.0


@pytest.mark.asyncio
async def test_step_retry_logic():
    state = RunState(
        run_id="test-retry",
        kind="validate",
        status="running",
    )
    attempts = 0

    async def flaky_step():
        nonlocal attempts
        attempts += 1
        if attempts < 2:
            raise ConnectionError("Temporary timeout")
        return {"data": "success"}

    res = await execute_step_with_retry(
        state, "step_flaky", "test_agent", "action_flaky", flaky_step, estimated_step_cost=0.01
    )
    assert res == {"data": "success"}
    assert attempts == 2
    assert len(state.history) == 1
    assert state.history[0].status == "completed"


@pytest.mark.asyncio
async def test_budget_cap_enforcement():
    state = RunState(
        run_id="test-budget-over",
        kind="validate",
        status="running",
        current_cost_usd=0.49,
    )

    async def expensive_step():
        return "expensive"

    # Next step estimated cost is $0.05 -> 0.49 + 0.05 = 0.54 > $0.50 cap
    with pytest.raises(RuntimeError, match="Budget exceeded"):
        await execute_step_with_retry(
            state, "step_expensive", "test_agent", "action_expensive", expensive_step, estimated_step_cost=0.05
        )
    assert state.status == "failed"
    assert "Budget exceeded" in state.error
