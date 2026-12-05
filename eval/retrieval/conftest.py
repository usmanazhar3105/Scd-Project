import os
import sys
from collections.abc import AsyncGenerator
from pathlib import Path

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from pgvector.sqlalchemy import Vector
from sqlalchemy import text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.pool import StaticPool


# Compile adapters for sqlite fallback
@compiles(JSONB, "sqlite")
def compile_jsonb_sqlite(type_, compiler, **kw):
    return "JSON"


@compiles(Vector, "sqlite")
def compile_vector_sqlite(type_, compiler, **kw):
    return "TEXT"


# Point to services/kb
KB_DIR = str(Path(__file__).resolve().parent.parent.parent / "services" / "kb")
if sys.path[0] != KB_DIR:
    sys.path.insert(0, KB_DIR)

for mod in list(sys.modules.keys()):
    if mod == "src" or mod.startswith("src."):
        mod_file = getattr(sys.modules[mod], "__file__", "") or ""
        if not mod_file.startswith(KB_DIR):
            del sys.modules[mod]

from src.database import Base, get_db
from src.main import app

# If DATABASE_URL is set in environment (e.g. GitHub Actions Postgres container), use it;
# otherwise fallback to shared in-memory sqlite
DB_URL = os.getenv(
    "DATABASE_URL",
    "sqlite+aiosqlite:///file:memdb_retrieval_eval?mode=memory&cache=shared&uri=true",
)

if "sqlite" in DB_URL:
    engine = create_async_engine(
        DB_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
else:
    engine = create_async_engine(DB_URL)

EvalSessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


@pytest_asyncio.fixture(autouse=True)
async def init_tables():
    async with engine.begin() as conn:
        if engine.dialect.name == "postgresql":
            await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
    async with EvalSessionLocal() as session:
        yield session


app.dependency_overrides[get_db] = override_get_db


@pytest_asyncio.fixture
async def async_client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
