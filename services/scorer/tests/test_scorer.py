import json
from unittest.mock import patch

import pytest

from src import backends
from src.backends import Backend, Reply

DIMENSIONS = [
    "demand_pain",
    "competition",
    "differentiation",
    "feasibility",
    "risk",
    "learning",
]
EVIDENCE = [{"evidence_id": "card_1#c0", "quote": "Pain is real", "source": "hackernews"}]


def reply(**changes) -> str:
    body = {"score": 3.5, "confidence": 0.7, "evidence_ids": ["card_1#c0"], "reason": "ok"}
    return json.dumps(body | changes)


def fake_backend(name: str, *texts: str) -> Backend:
    queue = list(texts)

    async def call(system: str, user: str) -> Reply:
        return Reply(queue.pop(0), 100, 10)

    return Backend(name, call, usd_per_mtok_in=3.0, usd_per_mtok_out=15.0)


def use_backends(*items: Backend):
    return patch("src.backends.configured_backends", return_value=list(items)), patch(
        "src.main.configured_backends", return_value=list(items)
    )


async def post(client, items: list[Backend], **body):
    first, second = use_backends(*items)
    payload = {"dimension": "demand_pain", "idea_text": "An idea", "evidence_items": EVIDENCE}
    with first, second:
        return await client.post("/score", json=payload | body)


async def test_health_and_ready(client):
    assert (await client.get("/health")).json()["service"] == "scorer"
    data = (await client.get("/ready")).json()
    assert set(DIMENSIONS) <= set(data["rubrics_available"])


@pytest.mark.parametrize("dimension", DIMENSIONS)
async def test_valid_reply_is_returned_with_versions_and_cost(client, dimension):
    response = await post(client, [fake_backend("scorer-lora@v1", reply())], dimension=dimension)
    data = response.json()
    assert data["score"] == 3.5
    assert data["model"] == "scorer-lora@v1"
    assert data["rubric_version"].startswith(f"{dimension}@")
    assert data["cost_usd"] == pytest.approx(0.00045)


async def test_invalid_json_is_retried_once(client):
    data = (await post(client, [fake_backend("m", "not json", reply())])).json()
    assert data["score"] == 3.5
    assert data["used_fallback"] is False


async def test_falls_back_to_the_second_model(client):
    first = fake_backend("local", "bad", "bad again")
    second = fake_backend("hosted", reply(score=2.0))
    data = (await post(client, [first, second])).json()
    assert data["model"] == "hosted"
    assert data["used_fallback"] is True


async def test_invented_evidence_id_is_invalid(client):
    invented = reply(evidence_ids=["card_999#c0"])
    data = (await post(client, [fake_backend("m", invented, invented)])).json()
    assert data["score"] is None
    assert data["error"] == "invalid_output"


async def test_no_model_gives_an_error_not_a_made_up_score(client):
    data = (await post(client, [])).json()
    assert data["score"] is None
    assert data["error"] == "model_unavailable"


async def test_no_evidence_gives_no_score(client):
    data = (await post(client, [fake_backend("m", reply())], evidence_items=[])).json()
    assert data["error"] == "no_evidence"


async def test_unknown_dimension_is_404(client):
    response = await post(client, [], dimension="nonexistent_dimension_xyz")
    assert response.status_code == 404


def test_json_in_a_markdown_fence_is_read():
    assert backends.extract_json('```json\n{"a": 1}\n```') == {"a": 1}
