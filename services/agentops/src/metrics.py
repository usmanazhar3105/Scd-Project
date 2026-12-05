from prometheus_client import (
    CONTENT_TYPE_LATEST,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)

# Metrics definitions
COST_PER_VERDICT = Histogram(
    "cost_per_verdict",
    "Cost per verdict in USD",
    buckets=[0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0],
)

LATENCY_PER_AGENT = Histogram(
    "latency_per_agent",
    "Latency in milliseconds per agent",
    labelnames=["agent"],
    buckets=[50, 100, 250, 500, 1000, 2500, 5000, 10000],
)

CACHE_HIT_RATE = Gauge(
    "cache_hit_rate",
    "Current overall cache hit rate ratio (0.0 to 1.0)",
)

FALLBACK_COUNT = Counter(
    "fallback_count",
    "Total number of fallback events triggered",
)

INJECTION_BLOCKED_COUNT = Counter(
    "injection_blocked_count",
    "Total count of prompt injections blocked",
)

# In-memory tracking for cache hit rate
_cache_hits = 0
_cache_total = 0


def record_trace_metrics(record) -> None:
    global _cache_hits, _cache_total
    if record.agent:
        LATENCY_PER_AGENT.labels(agent=record.agent).observe(record.latency_ms)

    if record.kind == "verdict" or "verdict" in (record.agent or "").lower():
        COST_PER_VERDICT.observe(record.cost_usd)

    _cache_total += 1
    if record.cache_hit:
        _cache_hits += 1

    if _cache_total > 0:
        CACHE_HIT_RATE.set(_cache_hits / _cache_total)

    if record.error and "fallback" in str(record.error).lower():
        FALLBACK_COUNT.inc()


def increment_fallback() -> None:
    FALLBACK_COUNT.inc()


def increment_injection_blocked() -> None:
    INJECTION_BLOCKED_COUNT.inc()


def get_prometheus_metrics() -> tuple[bytes, str]:
    return generate_latest(), CONTENT_TYPE_LATEST
