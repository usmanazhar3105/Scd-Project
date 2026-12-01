import sys
from pathlib import Path

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

# Path isolation – scorer must win over any sibling 'src' package
SERVICE_DIR = str(Path(__file__).resolve().parent.parent)
if sys.path and sys.path[0] != SERVICE_DIR:
    sys.path.insert(0, SERVICE_DIR)

# Purge stale src.* imports from other services
for key in list(sys.modules.keys()):
    if key == "src" or key.startswith("src."):
        del sys.modules[key]

from src.main import app  # noqa: E402


@pytest_asyncio.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
