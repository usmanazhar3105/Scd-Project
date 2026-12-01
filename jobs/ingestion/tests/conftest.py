import sys
from pathlib import Path

import pytest
from pgvector.sqlalchemy import Vector
from sqlalchemy import create_engine
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles

# Ensure jobs/ingestion is first in sys.path and unload colliding 'src'
ingestion_dir = str(Path(__file__).resolve().parent.parent)
if sys.path[0] != ingestion_dir:
    sys.path.insert(0, ingestion_dir)

for mod in list(sys.modules.keys()):
    if mod == "src" or mod.startswith("src."):
        del sys.modules[mod]


# SQLite compilation adapters for testing
@compiles(JSONB, "sqlite")
def compile_jsonb_sqlite(type_, compiler, **kw):
    return "JSON"


@compiles(Vector, "sqlite")
def compile_vector_sqlite(type_, compiler, **kw):
    return "TEXT"


from src.database import Base, get_session


@pytest.fixture
def test_engine():
    engine = create_engine("sqlite:///:memory:", echo=False)
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def test_session(test_engine):
    with next(get_session(bind_engine=test_engine)) as session:
        yield session
