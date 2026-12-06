import json
import sys
from collections.abc import AsyncGenerator
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

# Ensure services/ideation is first in sys.path and unload colliding 'src'
ideation_dir = str(Path(__file__).resolve().parent.parent)
if sys.path[0] != ideation_dir:
    sys.path.insert(0, ideation_dir)

for mod in list(sys.modules.keys()):
    if mod == "src" or mod.startswith("src."):
        mod_file = getattr(sys.modules[mod], "__file__", "") or ""
        if not mod_file.startswith(ideation_dir):
            del sys.modules[mod]

from src.claude_client import claude_client
from src.kb_client import kb_client
from src.main import app
from src.schemas import GapInput


async def fake_model(system_prompt: str, user_message: str) -> tuple[str, float, float]:
    data = json.loads(user_message)
    if "ideator" in system_prompt:
        ids = data["market_gaps"][0]["available_card_ids"][:2]
        ideas = [
            {"title": f"Idea {n}", "description": "Fills the gap.", "gap_evidence_ids": ids, "niche": "database"}
            for n in range(5)
        ]
        return json.dumps(ideas), 0.01, 0.001
    shown = [e["evidence_id"] for e in data["counter_evidence"]]
    count = 2 if "SyncPulse" in data["idea_title"] else 1
    objections = [{"objection": f"Objection {n}", "evidence_ids": [shown[n]]} for n in range(count)]
    return json.dumps({"objections": objections}), 0.01, 0.001


async def fake_search(*_args, **_kwargs) -> list[dict]:
    return [{"card_id": f"card-{n}", "evidence_id": f"card-{n}#c0", "quote": "A complaint."} for n in (1, 2)]


async def fake_gaps() -> list[GapInput]:
    return [GapInput(niche="devtools", gap_description="Slow tests.", supporting_card_ids=["g1", "g2"])]


@pytest.fixture(autouse=True)
def fake_upstreams(monkeypatch):
    monkeypatch.setattr(claude_client, "call_claude", fake_model)
    monkeypatch.setattr(kb_client, "search_complaints", fake_search)
    monkeypatch.setattr(kb_client, "search_counter_evidence", fake_search)
    monkeypatch.setattr(kb_client, "fetch_market_gaps", fake_gaps)


@pytest.fixture
async def async_client() -> AsyncGenerator[AsyncClient, None]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
