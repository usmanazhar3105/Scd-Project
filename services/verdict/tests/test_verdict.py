import pytest


async def post(client, body, path="/verdict"):
    response = await client.post(path, json=body)
    assert response.status_code == 200, response.text
    return response.json()


async def test_health_and_ready(client):
    assert (await client.get("/health")).json()["service"] == "verdict"
    data = (await client.get("/ready")).json()
    assert "startup" in data["presets_available"]
    assert data["weights_version"] == "2.0.0"


# --- Worked example from section 5.4 of the manual ---

WORKED_EXAMPLE = {
    "demand_pain": 3.5,
    "competition": 2.0,
    "differentiation": 3.0,
    "feasibility": 4.0,
    "risk": 3.5,
    "learning": 4.5,
}


async def test_worked_example_is_borderline_go(client, make_request):
    data = await post(client, make_request(WORKED_EXAMPLE, goal="portfolio"))
    assert data["verdict"] == "GO"
    assert data["score"] == 70.5
    assert data["stability"] == "BORDERLINE"
    assert any("weight of feasibility x0.8 gives PIVOT" in f for f in data["sensitivity"]["flips"])
    assert data["sensitivity"]["runs"] == 14


async def test_worked_example_suggests_a_stable_go(client, make_request):
    data = await post(client, make_request(WORKED_EXAMPLE, goal="portfolio"))
    competition = [s for s in data["what_would_make_go"] if s["dimension"] == "competition"]
    assert competition[0]["target_score"] == 3.0
    assert competition[0]["new_score"] == 73.5
    assert competition[0]["new_verdict"] == "GO"


async def test_response_carries_gates_weights_thresholds_versions(client, make_request):
    data = await post(client, make_request(goal="course_project", run_id="run_9"))
    assert data["run_id"] == "run_9"
    assert data["gates"] == {
        "evidence": "pass",
        "feasibility": "not_checked",
        "risk": "pass",
        "duplicate": "pass",
    }
    assert data["weights"]["feasibility"] == 35
    assert sum(data["weights"].values()) == pytest.approx(100)
    assert data["thresholds"] == {"T_go": 70, "T_no": 50, "floor": 1.5}
    assert data["versions"]["engine"] == "m11@v2"
    assert len(data["scores"]) == 6


async def test_same_input_gives_same_output(client, make_request):
    body = make_request(WORKED_EXAMPLE, goal="portfolio")
    first = await post(client, body)
    second = await post(client, body)
    assert first == second


# --- Evidence gate ---


async def test_evidence_gate_counts_sources_not_id_prefixes(client, make_request):
    same_page = [
        {"evidence_id": f"{prefix}-1", "source": "hackernews", "url": "https://one"}
        for prefix in ("hn", "gh", "re")
    ]
    data = await post(client, make_request(evidence=same_page))
    assert data["verdict"] == "INSUFFICIENT_EVIDENCE"
    assert data["gates"]["evidence"] == "fail"
    assert "1 independent source" in data["missing"][0]


async def test_evidence_gate_needs_two_platforms(client, make_request):
    one_platform = [
        {"evidence_id": f"card_{i}#c0", "source": "hackernews", "url": f"https://{i}"}
        for i in range(4)
    ]
    data = await post(client, make_request(evidence=one_platform))
    assert data["verdict"] == "INSUFFICIENT_EVIDENCE"


async def test_evidence_gate_ignores_uncited_items(client, make_request):
    body = make_request()
    for score in body["scores"]:
        score["evidence_ids"] = ["card_a#c0"]
    assert (await post(client, body))["verdict"] == "INSUFFICIENT_EVIDENCE"


async def test_unscored_dimension_gives_insufficient_evidence(client, make_request):
    data = await post(client, make_request({"competition": None}))
    assert data["verdict"] == "INSUFFICIENT_EVIDENCE"
    assert "No evidence to score competition." in data["missing"]


# --- Other gates ---


async def test_feasibility_gate_states_the_hours_gap(client, make_request):
    body = make_request(features={"feasibility": {"estimated_effort_hours": 120}})
    body["profile"] = {"goal": "startup", "hours_per_week": 1, "weeks_available": 12}
    data = await post(client, body)
    assert data["verdict"] == "NO-GO"
    assert data["gate_failed"] == "NO-GO:hours_gap"
    assert "gap is 108 hours" in data["reason"]


async def test_feasibility_gate_counts_the_whole_team(client, make_request):
    body = make_request(features={"feasibility": {"estimated_effort_hours": 400}})
    body["profile"] = {"goal": "startup", "hours_per_week": 20, "weeks_available": 12, "team_size": 2}
    assert (await post(client, body))["gates"]["feasibility"] == "pass"


async def test_risk_gate_names_the_blocker(client, make_request):
    data = await post(
        client, make_request(features={"risk": {"blocker": "scrapes private data"}})
    )
    assert data["verdict"] == "NO-GO"
    assert data["gate_failed"] == "NO-GO:blocker"
    assert "scrapes private data" in data["reason"]


async def test_risk_gate_on_zero_score(client, make_request):
    data = await post(client, make_request({"risk": 0.0}))
    assert data["gate_failed"] == "NO-GO:blocker"


async def test_duplicate_gate_names_the_product(client, make_request):
    body = make_request(
        {"differentiation": 2.5},
        features={"competition": {"duplicate_product": "ExampleApp"}},
    )
    data = await post(client, body)
    assert data["gate_failed"] == "NO-GO:duplicate"
    assert "ExampleApp" in data["reason"]


async def test_duplicate_allowed_with_differentiation_three(client, make_request):
    body = make_request(
        {"differentiation": 3.0},
        features={"competition": {"duplicate_product": "ExampleApp"}},
    )
    assert (await post(client, body))["gates"]["duplicate"] == "pass"


async def test_low_confidence_gives_insufficient_evidence(client, make_request):
    data = await post(client, make_request(confidence=0.1))
    assert data["verdict"] == "INSUFFICIENT_EVIDENCE"
    assert data["gate_failed"] == "LOW_CONFIDENCE"


# --- Thresholds and floor ---


@pytest.mark.parametrize(
    ("score", "expected"),
    [(3.5, "GO"), (3.4, "PIVOT"), (2.5, "PIVOT"), (2.4, "NO-GO")],
)
async def test_threshold_edges(client, make_request, score, expected):
    scores = dict.fromkeys(WORKED_EXAMPLE, score)
    assert (await post(client, make_request(scores)))["verdict"] == expected


async def test_floor_breach_gives_pivot_and_names_dimension(client, make_request):
    scores = dict.fromkeys(WORKED_EXAMPLE, 5.0) | {"competition": 1.0}
    data = await post(client, make_request(scores))
    assert data["verdict"] == "PIVOT"
    assert data["weakest_dimension"] == "competition"


async def test_floor_does_not_apply_to_learning(client, make_request):
    scores = dict.fromkeys(WORKED_EXAMPLE, 5.0) | {"learning": 0.5}
    assert (await post(client, make_request(scores)))["verdict"] == "GO"


async def test_stable_go_needs_no_suggestion(client, make_request):
    data = await post(client, make_request(dict.fromkeys(WORKED_EXAMPLE, 5.0)))
    assert data["stability"] == "STABLE"
    assert data["what_would_make_go"] == []


# --- Challenge penalty ---


async def test_accepted_objections_lower_score_and_confidence(client, make_request):
    objection = {"dimension": "competition", "accepted": True}
    body = make_request(objections=[objection] * 3)
    data = await post(client, body)
    competition = next(s for s in data["scores"] if s["dimension"] == "competition")
    assert competition["score"] == 2.5  # at most 1.0 off
    assert competition["confidence"] == pytest.approx(0.55)


async def test_rejected_objection_changes_nothing(client, make_request):
    body = make_request(objections=[{"dimension": "competition", "accepted": False}])
    assert await post(client, body) == await post(client, make_request())


# --- What-if ---


async def test_whatif_applies_changes(client, make_request):
    body = make_request(dict.fromkeys(WORKED_EXAMPLE, 3.0), changes={"demand_pain": 5.0})
    body["version"] = 2
    data = await post(client, body, "/whatif")
    assert data["version"] == 2
    assert data["score"] == 70.0
    assert data["verdict"] == "GO"


async def test_whatif_rejects_out_of_range_score(client, make_request):
    body = make_request(changes={"risk": 9})
    assert (await client.post("/whatif", json=body)).status_code == 422
