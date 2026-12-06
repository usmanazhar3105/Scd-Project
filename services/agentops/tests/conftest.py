import asyncio
import sys
from pathlib import Path

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

SERVICE_DIR = str(Path(__file__).resolve().parent.parent)
if not sys.path or sys.path[0] != SERVICE_DIR:
    sys.path.insert(0, SERVICE_DIR)

for key in list(sys.modules.keys()):
    if key == "src" or key.startswith("src."):
        del sys.modules[key]

from src.database import get_db  # noqa: E402
from src.main import app  # noqa: E402
from src.models import Base  # noqa: E402

TEST_DB_URL = "sqlite+aiosqlite:///file:memdb_agentops?mode=memory&cache=shared&uri=true"
test_engine = create_async_engine(
    TEST_DB_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)


@pytest.fixture(scope="session", autouse=True)
def close_engine_after_tests():
    # The StaticPool keeps one aiosqlite connection, and its thread keeps Python
    # alive after the last test. Close it, or pytest never exits (seen on CI).
    yield
    asyncio.run(test_engine.dispose())


@pytest_asyncio.fixture(autouse=True)
async def init_test_db():
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


async def override_get_db():
    async with TestingSessionLocal() as session:
        yield session


app.dependency_overrides[get_db] = override_get_db


@pytest_asyncio.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
