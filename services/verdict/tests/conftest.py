import sys
from pathlib import Path

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

SERVICE_DIR = str(Path(__file__).resolve().parent.parent)
if not sys.path or sys.path[0] != SERVICE_DIR:
    sys.path.insert(0, SERVICE_DIR)

for key in list(sys.modules.keys()):
    if key == "src" or key.startswith("src."):
        del sys.modules[key]

from src.main import app  # noqa: E402

DIMS = [
    "demand_pain",
    "competition",
    "differentiation",
    "feasibility",
    "risk",
    "learning",
]

# Three independent sources on three platforms.
EVIDENCE = [
    {"evidence_id": "card_a#c0", "source": "hackernews", "url": "https://a"},
    {"evidence_id": "card_b#c0", "source": "github", "url": "https://b"},
    {"evidence_id": "card_c#c0", "source": "reddit", "url": "https://c"},
]


@pytest_asyncio.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


@pytest.fixture
def make_request():
    """Build a request body that passes all hard gates unless you override it."""

    def _make(
        scores: dict | None = None,
        goal: str = "startup",
        confidence: float = 0.85,
        features: dict | None = None,
        evidence: list | None = None,
        **extra,
    ) -> dict:
        values = dict.fromkeys(DIMS, 3.5) | (scores or {})
        evidence = EVIDENCE if evidence is None else evidence
        return {
            "idea_id": "idea-1",
            "version": 1,
            "evidence": evidence,
            "scores": [
                {
                    "dimension": dim,
                    "score": values[dim],
                    "confidence": confidence,
                    "evidence_ids": [e["evidence_id"] for e in evidence],
                    "features": (features or {}).get(dim, {}),
                }
                for dim in DIMS
            ],
            "profile": {"goal": goal, "hours_per_week": 20, "weeks_available": 12},
            **extra,
        }

    return _make
