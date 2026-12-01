import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, AsyncGenerator

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from src.config import settings
from src.models import Base, TraceIndex
from src.schemas import TraceRecord

logger = logging.getLogger("agentops_db")

engine = create_async_engine(settings.DATABASE_URL, echo=False)
AsyncSessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def init_db() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session


def append_trace_to_file(record: TraceRecord) -> None:
    """Append trace JSON line to traces/{run_id}.jsonl"""
    traces_dir = Path(settings.TRACES_DIR)
    traces_dir.mkdir(parents=True, exist_ok=True)
    file_path = traces_dir / f"{record.run_id}.jsonl"

    data = record.model_dump(mode="json")
    with open(file_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(data) + "\n")


async def save_trace_record(db: AsyncSession, record: TraceRecord) -> TraceIndex:
    input_str = json.dumps(record.input) if record.input is not None else None
    output_str = json.dumps(record.output) if record.output is not None else None

    entry = TraceIndex(
        run_id=record.run_id,
        step_id=record.step_id,
        parent_step=record.parent_step,
        agent=record.agent,
        kind=record.kind,
        tool=record.tool,
        input_data=input_str,
        output_data=output_str,
        tokens_in=record.tokens_in,
        tokens_out=record.tokens_out,
        cost_usd=record.cost_usd,
        latency_ms=record.latency_ms,
        retries=record.retries,
        model=record.model,
        cache_hit=record.cache_hit,
        error=record.error,
        ts=record.ts or datetime.now(timezone.utc),
    )
    db.add(entry)
    await db.commit()
    await db.refresh(entry)
    return entry


async def get_run_traces(db: AsyncSession, run_id: str) -> list[TraceRecord]:
    stmt = select(TraceIndex).where(TraceIndex.run_id == run_id).order_by(TraceIndex.ts.asc())
    result = await db.execute(stmt)
    rows = result.scalars().all()

    records: list[TraceRecord] = []
    for r in rows:
        inp = json.loads(r.input_data) if r.input_data else None
        out = json.loads(r.output_data) if r.output_data else None
        records.append(
            TraceRecord(
                run_id=r.run_id,
                step_id=r.step_id,
                parent_step=r.parent_step,
                agent=r.agent,
                kind=r.kind,
                tool=r.tool,
                input=inp,
                output=out,
                tokens_in=r.tokens_in,
                tokens_out=r.tokens_out,
                cost_usd=r.cost_usd,
                latency_ms=r.latency_ms,
                retries=r.retries,
                model=r.model,
                cache_hit=r.cache_hit,
                error=r.error,
                ts=r.ts,
            )
        )
    return records
