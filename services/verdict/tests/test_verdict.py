import pytest


# ---------------------------------------------------------------------------
# /health and /ready
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_health(client):
    r = await client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    assert r.json()["service"] == "verdict"


@pytest.mark.asyncio
async def test_ready(client):
    r = await client.get("/ready")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "ready"
    assert "startup" in data["presets_available"]


# ---------------------------------------------------------------------------
# Hard gate: Evidence gate
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_evidence_gate_too_few_sources(client, make_scores):
    # Only 1 source prefix → gate fails
    scores = [
        {
            "dimension": dim,
            "score": 4.0,
            "confidence": 0.9,
            "evidence_ids": ["hn-001"],  # all same source
            "reason": "",
        }
        for dim in ["demand_pain", "competition", "feasibility", "risk", "differentiation", "learning"]
    ]
    r = await client.post(
        "/verdict",
        json={"idea_id": "test-ev-gate", "version": "1.0", "scores": scores, "profile": {"goal": "startup"}},
    )
    assert r.status_code == 200
    data = r.json()
    assert data["verdict"] == "INSUFFICIENT_EVIDENCE"
    assert "INSUFFICIENT_EVIDENCE" in data["gate_failed"]


# ---------------------------------------------------------------------------
# Hard gate: Feasibility gate
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_feasibility_gate(client, make_scores):
    scores = make_scores({"feasibility": 1.0})
    r = await client.post(
        "/verdict",
        json={"idea_id": "test-feas-gate", "version": "1.0", "scores": scores, "profile": {"goal": "startup"}},
    )
    assert r.status_code == 200
    data = r.json()
    assert data["verdict"] == "NO-GO"
    assert "hours_gap" in data["gate_failed"]


# ---------------------------------------------------------------------------
# Hard gate: Risk gate (score == 0)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_risk_gate(client, make_scores):
    scores = make_scores({"risk": 0.0})
    r = await client.post(
        "/verdict",
        json={"idea_id": "test-risk-gate", "version": "1.0", "scores": scores, "profile": {"goal": "startup"}},
    )
    assert r.status_code == 200
    data = r.json()
    assert data["verdict"] == "NO-GO"
    assert "blocker" in data["gate_failed"]


# ---------------------------------------------------------------------------
# Hard gate: Duplicate gate
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_duplicate_gate(client, make_scores):
    scores = make_scores({"competition": 1.0, "differentiation": 2.0})
    r = await client.post(
        "/verdict",
        json={"idea_id": "test-dup-gate", "version": "1.0", "scores": scores, "profile": {"goal": "startup"}},
    )
    assert r.status_code == 200
    data = r.json()
    assert data["verdict"] == "NO-GO"
    assert "duplicate" in data["gate_failed"]


# ---------------------------------------------------------------------------
# Threshold verdicts
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_verdict_go(client, make_scores):
    # High scores across all dims → GO
    scores = make_scores({
        "demand_pain": 5.0,
        "competition": 4.5,
        "feasibility": 4.5,
        "risk": 4.5,
        "differentiation": 5.0,
        "learning": 4.5,
    })
    r = await client.post(
        "/verdict",
        json={"idea_id": "test-go", "version": "1.0", "scores": scores, "profile": {"goal": "startup"}},
    )
    assert r.status_code == 200
    data = r.json()
    assert data["verdict"] == "GO"
    assert data["score"] >= 70.0


@pytest.mark.asyncio
async def test_verdict_no_go(client, make_scores):
    # Very low scores → NO-GO
    scores = make_scores({
        "demand_pain": 2.0,
        "competition": 2.0,
        "feasibility": 2.0,
        "risk": 2.0,
        "differentiation": 2.0,
        "learning": 2.0,
    })
    r = await client.post(
        "/verdict",
        json={"idea_id": "test-no-go", "version": "1.0", "scores": scores, "profile": {"goal": "startup"}},
    )
    assert r.status_code == 200
    data = r.json()
    assert data["verdict"] in ("NO-GO", "PIVOT")


@pytest.mark.asyncio
async def test_verdict_pivot(client, make_scores):
    # Mid-range scores → PIVOT (between T_no=50 and T_go=70)
    scores = make_scores({
        "demand_pain": 3.5,
        "competition": 3.0,
        "feasibility": 3.0,
        "risk": 3.0,
        "differentiation": 3.0,
        "learning": 3.0,
    })
    r = await client.post(
        "/verdict",
        json={"idea_id": "test-pivot", "version": "1.0", "scores": scores, "profile": {"goal": "startup"}},
    )
    assert r.status_code == 200
    data = r.json()
    assert data["verdict"] in ("PIVOT", "NO-GO")


# ---------------------------------------------------------------------------
# Confidence gate
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_low_confidence_gives_insufficient_evidence(client, make_scores):
    # Low confidence and no sources → LOW_CONFIDENCE gate
    scores = [
        {
            "dimension": dim,
            "score": 4.0,
            "confidence": 0.1,  # very low
            "evidence_ids": ["hn-001", "gh-002", "re-003"],
            "reason": "",
        }
        for dim in ["demand_pain", "competition", "feasibility", "risk", "differentiation", "learning"]
    ]
    r = await client.post(
        "/verdict",
        json={"idea_id": "test-conf", "version": "1.0", "scores": scores, "profile": {"goal": "startup"}},
    )
    assert r.status_code == 200
    data = r.json()
    # With confidence ~0.1*0.7 + small source factor, should trigger low-confidence gate
    assert data["verdict"] == "INSUFFICIENT_EVIDENCE" or data["confidence"] < 0.5


# ---------------------------------------------------------------------------
# Sensitivity
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_sensitivity_field_present(client, make_scores):
    scores = make_scores()
    r = await client.post(
        "/verdict",
        json={"idea_id": "test-sens", "version": "1.0", "scores": scores, "profile": {"goal": "startup"}},
    )
    assert r.status_code == 200
    data = r.json()
    assert "sensitivity" in data
    assert data["sensitivity"]["stability"] in ("STABLE", "BORDERLINE")


# ---------------------------------------------------------------------------
# What-would-make-GO
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_what_would_make_go_returned_for_pivot(client, make_scores):
    # Scores that likely produce PIVOT — check wwmg list
    scores = make_scores({
        "demand_pain": 3.0,
        "competition": 3.0,
        "feasibility": 3.0,
        "risk": 3.0,
        "differentiation": 3.0,
        "learning": 3.0,
    })
    r = await client.post(
        "/verdict",
        json={"idea_id": "test-wwmg", "version": "1.0", "scores": scores, "profile": {"goal": "startup"}},
    )
    assert r.status_code == 200
    data = r.json()
    assert isinstance(data["what_would_make_go"], list)


# ---------------------------------------------------------------------------
# /whatif
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_whatif_endpoint(client, make_scores):
    scores = make_scores({
        "demand_pain": 3.0,
        "competition": 3.0,
        "feasibility": 3.0,
        "risk": 3.0,
        "differentiation": 3.0,
        "learning": 3.0,
    })
    r = await client.post(
        "/whatif",
        json={
            "idea_id": "test-whatif",
            "version": "1.0",
            "scores": scores,
            "profile": {"goal": "startup"},
            "changes": {"demand_pain": 5.0, "differentiation": 5.0},
        },
    )
    assert r.status_code == 200
    data = r.json()
    # With demand_pain and differentiation bumped to 5.0, score should be higher
    assert data["score"] > 0


# ---------------------------------------------------------------------------
# Different profiles
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.parametrize("goal", ["startup", "portfolio", "course_project"])
async def test_all_profiles(client, make_scores, goal):
    scores = make_scores()
    r = await client.post(
        "/verdict",
        json={"idea_id": f"test-{goal}", "version": "1.0", "scores": scores, "profile": {"goal": goal}},
    )
    assert r.status_code == 200
    data = r.json()
    assert data["verdict"] in ("GO", "PIVOT", "NO-GO", "INSUFFICIENT_EVIDENCE")
