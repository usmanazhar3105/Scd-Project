import asyncio
from unittest.mock import AsyncMock, patch

import pytest

from src import clients
from src.config import settings
from src.replay import replay_run
from src.schemas import Idea, Profile, RunState
from src.state_machine import (
    BudgetExceeded,
    InvalidTransition,
    execute_step,
    set_status,
)
from src.workflows import (
    challenge,
    run_discover_workflow,
    run_validate_workflow,
)

LONG = " ".join(["Developers write database joins without indexes."] * 6)
SCORE = {
    "dimension": "demand_pain",
    "score": 4.0,
    "confidence": 0.8,
    "evidence_ids": ["card_a#c0"],
    "reason": "Many complaints.",
    "model": "scorer-lora@v1",
}


def card(verdict="GO", score=75.0, **extra):
    return {
        "verdict": verdict,
        "score": score,
        "reason": f"{verdict} reason",
        "gates": {},
        "stability": "STABLE",
        "missing": [],
        **extra,
    }


class Fake:
    """Stand-in services that record what the orchestrator asked for."""

    def __init__(self, verdicts=None):
        self.verdicts = verdicts or [card()]
        self.screen_input = AsyncMock()
        self.score_idea = AsyncMock(
            return_value={"scores": [SCORE], "evidence": [], "cost_usd": 0.02}
        )
        self.verdict = AsyncMock(side_effect=self._next_verdict)
        self.check_claims = AsyncMock(return_value=[{"claim": "c", "supported": True, "reason": "r"}])
        self.challenge_claim = AsyncMock(
            return_value={"upheld": True, "objection": "Too few sources.", "evidence_ids": ["card_a#c0"]}
        )
        self.approval_required = AsyncMock(return_value=True)
        self.scout = AsyncMock(return_value=[{"url": "u"}])
        self.ingest = AsyncMock(return_value={"added": 3})
        self.gaps = AsyncMock(return_value=[{"niche": "database", "gap_description": "x"}])
        self.generate_ideas = AsyncMock(
            return_value={
                "ideas": [
                    {"title": "Low", "description": LONG},
                    {"title": "High", "description": LONG},
                    {"title": "Out", "description": LONG, "survived": False},
                ]
            }
        )
        self.send_trace = AsyncMock()
        self.read_trace = AsyncMock(return_value=[])

    def _next_verdict(self, payload, what_if=False):
        return self.verdicts.pop(0) if len(self.verdicts) > 1 else self.verdicts[0]


@pytest.fixture
def fake():
    services = Fake()
    names = [n for n in vars(services) if hasattr(clients, n)]
    patches = [patch.object(clients, n, getattr(services, n)) for n in names]
    for p in patches:
        p.start()
    with patch.object(settings, "RETRY_BASE_SECONDS", 0):
        yield services
    for p in patches:
        p.stop()


def run(description=LONG, **extra) -> RunState:
    return RunState(
        run_id="run-test",
        kind="validate",
        idea=Idea(title="Index Guard", description=description),
        profile=Profile(),
        **extra,
    )


async def test_health_and_ready(client):
    assert (await client.get("/health")).json()["status"] == "ok"
    assert (await client.get("/ready")).json()["status"] == "ready"


async def test_validate_completes_with_the_engine_verdict(fake):
    state = await run_validate_workflow(run())
    assert state.status == "completed"
    assert state.verdict["verdict"] == "GO"
    assert state.claim_checks[0]["supported"] is True
    assert state.current_cost_usd == pytest.approx(0.02)
    assert fake.send_trace.await_count >= 4


async def test_unreachable_services_fail_the_run_without_a_verdict(fake):
    fake.score_idea.side_effect = clients.ServiceError("validators unreachable")
    state = await run_validate_workflow(run())
    assert state.status == "failed"
    assert state.verdict is None
    assert "validators unreachable" in state.error
    assert fake.score_idea.await_count == settings.MAX_RETRIES + 1


async def test_client_error_is_not_retried(fake):
    fake.screen_input.side_effect = clients.ServiceError("HTTP 400 injection_attempt", False)
    state = await run_validate_workflow(run())
    assert state.status == "failed"
    assert fake.screen_input.await_count == 1
    fake.score_idea.assert_not_awaited()


async def test_good_short_idea_gets_no_question(fake):
    state = await run_validate_workflow(run(description="A short idea"))
    assert state.status == "completed"
    assert state.question is None


async def test_question_asked_only_when_evidence_is_thin(fake):
    fake.verdicts = [card("INSUFFICIENT_EVIDENCE", 0)]
    state = await run_validate_workflow(run(description="A short idea"))
    assert state.status == "waiting_clarification"
    assert "target user" in state.question


async def test_approval_stops_the_run_and_states_the_cost(fake):
    fake.verdicts = [card("INSUFFICIENT_EVIDENCE", 0)]
    state = await run_validate_workflow(run())
    assert state.status == "waiting_approval"
    assert state.approval["estimated_cost_usd"] > settings.APPROVAL_THRESHOLD_USD
    fake.scout.assert_not_awaited()


async def test_approved_deep_search_scores_again(fake):
    fake.verdicts = [card("INSUFFICIENT_EVIDENCE", 0), card("PIVOT", 60)]
    state = await run_validate_workflow(run())
    state.deep_search = "approved"
    fake.score_idea.return_value = {"scores": [SCORE], "evidence": [{"x": 1}], "cost_usd": 0.02}
    state = await run_validate_workflow(state)
    assert state.status == "completed"
    assert fake.scout.await_count == 3
    assert fake.score_idea.await_count == 2
    assert state.verdict["verdict"] == "PIVOT"


async def test_declined_search_keeps_insufficient_and_reuses_steps(fake):
    fake.verdicts = [card("INSUFFICIENT_EVIDENCE", 0)]
    state = await run_validate_workflow(run())
    state.deep_search = "declined"
    state = await run_validate_workflow(state)
    assert state.status == "completed"
    assert state.verdict["verdict"] == "INSUFFICIENT_EVIDENCE"
    assert fake.score_idea.await_count == 1  # nothing changed, so not run again
    assert any(step.cache_hit for step in state.history)
    fake.scout.assert_not_awaited()


async def test_upheld_challenge_makes_a_new_version(fake):
    fake.verdicts = [card("GO", 75), card("PIVOT", 65)]
    state = await run_validate_workflow(run())
    outcome = await challenge(state, "demand_pain")
    assert outcome["upheld"] is True
    assert state.version == 2
    assert state.verdict["verdict"] == "PIVOT"
    assert state.objections[0]["dimension"] == "demand_pain"


async def test_defended_claim_keeps_the_version(fake):
    fake.challenge_claim.return_value = {"upheld": False, "objection": "no", "evidence_ids": []}
    state = await run_validate_workflow(run())
    await challenge(state, "demand_pain")
    assert state.version == 1 and state.objections == []


async def test_discover_ranks_surviving_ideas(fake):
    fake.verdicts = [card("PIVOT", 55), card("GO", 80)]
    state = RunState(run_id="disc-test", kind="discover", niche_wish="database")
    state = await run_discover_workflow(state)
    assert state.status == "completed"
    assert [c["verdict"] for c in state.ranked_ideas] == ["GO", "PIVOT"]
    assert all(c["reason"] for c in state.ranked_ideas)


async def test_discover_without_gaps_fails_honestly(fake):
    fake.gaps.return_value = []
    state = await run_discover_workflow(RunState(run_id="d", kind="discover"))
    assert state.status == "failed"
    assert "no market gaps" in state.error


async def test_step_retries_then_succeeds(fake):
    calls = []

    async def flaky():
        calls.append(1)
        if len(calls) < 2:
            raise ConnectionError("temporary")
        return {"data": "ok"}

    state = run()
    assert await execute_step(state, "s", "a", "t", 1, flaky) == {"data": "ok"}
    assert state.history[0].retries == 1


async def test_slow_step_times_out(fake):
    async def slow():
        await asyncio.sleep(1)

    with pytest.raises(RuntimeError, match="Step s failed"):
        await execute_step(run(), "s", "a", "t", 1, slow, timeout=0.01)


async def test_budget_cap_stops_a_step(fake):
    state = run(current_cost_usd=0.49)
    never = AsyncMock()
    with pytest.raises(BudgetExceeded):
        await execute_step(state, "s", "a", "t", 1, never, estimated_cost=0.05)
    never.assert_not_awaited()


async def test_a_completed_run_cannot_restart():
    state = run(status="completed")
    with pytest.raises(InvalidTransition):
        await set_status(state, "running")


async def test_api_rejects_actions_in_the_wrong_state(client, fake):
    run_id = (await client.post("/validate", json={"idea": {"title": "T", "description": LONG}})).json()["run_id"]
    assert (await client.get(f"/runs/{run_id}")).json()["status"] == "completed"
    assert (await client.post(f"/runs/{run_id}/answer", json={"answer": "x"})).status_code == 409
    assert (await client.post(f"/runs/{run_id}/approve", json={"approved": True})).status_code == 409
    assert (await client.get("/runs/unknown")).status_code == 404

    revised = (await client.post(f"/runs/{run_id}/whatif", json={"revision": "Only for students"})).json()
    assert revised["version"] == 2 and revised["run_id"] != run_id

    stream = await client.get(f"/runs/{run_id}/events")
    assert "workflow_completed" in stream.text


async def test_replay_uses_recorded_results_and_gets_the_same_verdict(fake):
    original = RunState(run_id="val-orig", kind="validate", idea=Idea(title="T", description=LONG))
    await run_validate_workflow(original)
    assert original.status == "completed"
    scored, screened = fake.score_idea.await_count, fake.screen_input.await_count
    fake.verdicts = [card()]

    report = await replay_run(original)

    assert report["same"], report
    assert fake.score_idea.await_count == scored
    assert fake.screen_input.await_count == screened
