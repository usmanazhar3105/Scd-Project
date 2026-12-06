"""One page with the operating numbers, built from the stored traces."""

from collections import defaultdict
from html import escape

from prometheus_client import REGISTRY
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models import TraceIndex


def _counter(name: str) -> int:
    return int(REGISTRY.get_sample_value(f"{name}_total") or 0)


async def summary(db: AsyncSession) -> dict:
    t = TraceIndex
    rows: list = list((
        await db.execute(select(t.run_id, t.agent, t.tool, t.cost_usd, t.latency_ms, t.cache_hit, t.kind))
    ).all())
    cost: dict[str, float] = defaultdict(float)
    latency: dict[str, list[float]] = defaultdict(list)
    judged: set[str] = set()
    steps = hits = approvals = 0
    for run_id, agent, tool, usd, ms, cache_hit, kind in rows:
        cost[run_id] += usd or 0.0
        if tool == "verdict_computed":
            judged.add(run_id)
        if tool == "approval_required":
            approvals += 1
        if kind != "decision":
            steps += 1
            hits += bool(cache_hit)
            latency[agent].append(ms or 0.0)
    return {
        "verdict_runs": len(judged),
        "cost_per_verdict_usd": round(sum(cost[r] for r in judged) / len(judged), 4) if judged else None,
        "cache_hit_rate": round(hits / steps, 3) if steps else None,
        "approvals_requested": approvals,
        "fallbacks_since_start": _counter("fallback_count"),
        "injections_blocked_since_start": _counter("injection_blocked_count"),
        "latency_ms_per_agent": {a: round(sum(v) / len(v), 1) for a, v in sorted(latency.items())},
    }


def render(data: dict) -> str:
    def table(title: str, values: dict) -> str:
        body = "".join(
            f"<tr><th scope='row'>{escape(str(k))}</th><td>{escape('no data' if v is None else str(v))}</td></tr>"
            for k, v in values.items()
        )
        return f"<h2>{title}</h2><table>{body}</table>"

    totals = {k: v for k, v in data.items() if k != "latency_ms_per_agent"}
    return (
        "<!doctype html><meta charset='utf-8'><meta http-equiv='refresh' content='30'>"
        "<title>AgentOps dashboard</title>"
        "<style>body{font-family:system-ui;margin:2rem;max-width:40rem}"
        "table{border-collapse:collapse;width:100%}th,td{border:1px solid #ccc;padding:.4rem .6rem;text-align:left}</style>"
        "<h1>AgentOps dashboard</h1>"
        + table("Runs", totals)
        + table("Average latency per agent (ms)", data["latency_ms_per_agent"])
    )
