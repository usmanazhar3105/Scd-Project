import sys
from collections.abc import AsyncGenerator
from pathlib import Path

import pytest

# Ensure services/scouts is at the front of sys.path and unload any colliding 'src'
scouts_dir = str(Path(__file__).resolve().parent.parent)
if sys.path[0] != scouts_dir:
    sys.path.insert(0, scouts_dir)

for mod in list(sys.modules.keys()):
    if mod == "src" or mod.startswith("src."):
        del sys.modules[mod]

from httpx import ASGITransport, AsyncClient

from src.main import app


@pytest.fixture
async def async_client() -> AsyncGenerator[AsyncClient, None]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
