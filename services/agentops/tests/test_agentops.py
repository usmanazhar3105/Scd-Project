import json
from unittest.mock import AsyncMock, patch

import pytest


@pytest.mark.asyncio
async def test_health(client):
    r = await client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    assert r.json()["service"] == "agentops"


@pytest.mark.asyncio
async def test_ready(client):
    r = await client.get("/ready")
    assert r.status_code == 200
    assert r.json()["status"] == "ready"


@pytest.mark.asyncio
async def test_post_trace_and_get_run_trace(client, tmp_path):
    # Set TRACES_DIR to tmp_path
    with patch("src.config.settings.TRACES_DIR", str(tmp_path)):
        trace_data = {
            "run_id": "run-test-123",
            "step_id": "step-01",
            "parent_step": None,
            "agent": "ideator",
            "kind": "llm",
            "tool": None,
            "input": {"prompt": "generate ideas"},
            "output": {"ideas": ["idea1", "idea2"]},
            "tokens_in": 150,
            "tokens_out": 250,
            "cost_usd": 0.0012,
            "latency_ms": 420.5,
            "retries": 0,
            "model": "claude-sonnet-4-6",
            "cache_hit": False,
            "error": None,
        }
        res = await client.post("/trace", json=trace_data)
        assert res.status_code == 200
        assert res.json()["status"] == "recorded"
        assert res.json()["run_id"] == "run-test-123"

        # Check JSONL file was written
        jsonl_file = tmp_path / "run-test-123.jsonl"
        assert jsonl_file.exists()
        line = jsonl_file.read_text(encoding="utf-8").strip()
        data = json.loads(line)
        assert data["run_id"] == "run-test-123"
        assert data["agent"] == "ideator"

        # Check GET /runs/{id}/trace returns it
        get_res = await client.get("/runs/run-test-123/trace")
        assert get_res.status_code == 200
        run_trace = get_res.json()
        assert run_trace["run_id"] == "run-test-123"
        assert len(run_trace["traces"]) == 1
        assert run_trace["total_cost_usd"] == 0.0012
        assert run_trace["total_tokens"] == 400


@pytest.mark.asyncio
async def test_prometheus_metrics_endpoint(client):
    res = await client.get("/metrics")
    assert res.status_code == 200
    text = res.text
    # Should contain key metric names
    assert "cost_per_verdict" in text
    assert "latency_per_agent" in text
    assert "cache_hit_rate" in text
    assert "fallback_count" in text
    assert "injection_blocked_count" in text


@pytest.mark.asyncio
async def test_drift_report(client):
    res = await client.post("/drift", json={"weeks_back": 1})
    assert res.status_code == 200
    data = res.json()
    assert "cards_added_this_week" in data
    assert "cards_added_last_week" in data
    assert "source_growth_rate" in data
    assert "niche_coverage_change" in data
    assert "verdict_distribution_shift" in data


@pytest.mark.asyncio
async def test_budget_enforcer_under_and_over_cap(client):
    with (
        patch("src.main.budget_enforcer.record_usage", new=AsyncMock(return_value=(1000, 0.05))),
        patch("src.main.budget_enforcer.check_budget", new=AsyncMock(return_value=(1000, 0.05, False))),
    ):
        res = await client.post("/budget/check", json={"run_id": "run-ok", "tokens": 1000, "cost_usd": 0.05})
        assert res.status_code == 200
        assert res.json()["budget_exceeded"] is False

    with (
        patch("src.main.budget_enforcer.record_usage", new=AsyncMock(return_value=(60000, 1.50))),
        patch("src.main.budget_enforcer.check_budget", new=AsyncMock(return_value=(60000, 1.50, True))),
    ):
        res = await client.post("/budget/check", json={"run_id": "run-over", "tokens": 60000, "cost_usd": 1.50})
        assert res.status_code == 429
        assert "Budget exceeded" in res.json()["detail"]


@pytest.mark.asyncio
async def test_fallback_and_injection_counters(client):
    r1 = await client.post("/events/fallback")
    assert r1.status_code == 200

    r2 = await client.post("/events/injection-blocked")
    assert r2.status_code == 200

    # Ensure metrics update
    metrics = await client.get("/metrics")
    assert "fallback_count_total" in metrics.text or "fallback_count" in metrics.text
    assert "injection_blocked_count" in metrics.text
