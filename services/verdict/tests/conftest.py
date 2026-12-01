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


@pytest_asyncio.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


@pytest.fixture
def make_scores():
    """Return a factory that creates dimension scores passing all hard gates."""

    def _make(overrides: dict | None = None) -> list[dict]:
        base = {
            "demand_pain": 4.0,
            "competition": 3.5,
            "feasibility": 3.0,
            "risk": 3.0,
            "differentiation": 3.5,
            "learning": 4.0,
        }
        if overrides:
            base.update(overrides)
        return [
            {
                "dimension": dim,
                "score": score,
                "confidence": 0.85,
                # 3 distinct source prefixes → sources>=3, platforms>=2
                "evidence_ids": ["hn-001", "gh-002", "re-003"],
                "reason": f"Test score for {dim}",
            }
            for dim, score in base.items()
        ]

    return _make
