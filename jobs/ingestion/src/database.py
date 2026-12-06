from collections.abc import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from src.config import settings


class Base(DeclarativeBase):
    pass


# Synchronous engine for batch pipeline jobs
# Replace asyncpg dialect with standard psycopg/psycopg2 for sync ingestion
sync_db_url = settings.DATABASE_URL.replace("postgresql+asyncpg://", "postgresql+psycopg2://").replace(
    "postgresql://", "postgresql+psycopg2://"
)
engine = create_engine(sync_db_url, echo=False, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def init_db(bind_engine=None) -> None:
    """Initialize pgvector extension and create tables."""
    eng = bind_engine or engine
    # Enable pgvector extension if PostgreSQL
    if "postgres" in str(eng.url):
        with eng.begin() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector;"))

    Base.metadata.create_all(bind=eng)


def get_session(bind_engine=None) -> Generator[Session, None, None]:
    sm = sessionmaker(bind=bind_engine or engine, autoflush=False, autocommit=False)
    session = sm()
    try:
        yield session
    finally:
        session.close()
