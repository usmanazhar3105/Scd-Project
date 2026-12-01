import asyncio
import time

from src.config import settings

# Per-domain rate limit timestamps: {domain: last_request_timestamp}
_domain_timestamps: dict[str, float] = {}
# Per-domain backoff timestamps on 429: {domain: backoff_until_timestamp}
_domain_backoffs: dict[str, float] = {}
# Async locks to serialize per-domain requests safely
_domain_locks: dict[str, asyncio.Lock] = {}


def _get_domain_lock(domain: str) -> asyncio.Lock:
    if domain not in _domain_locks:
        _domain_locks[domain] = asyncio.Lock()
    return _domain_locks[domain]


def is_in_backoff(domain: str) -> bool:
    """Check if the domain is currently in backoff mode due to a previous 429 response."""
    now = time.time()
    if domain in _domain_backoffs:
        if now < _domain_backoffs[domain]:
            return True
        del _domain_backoffs[domain]
    return False


def trigger_backoff(domain: str, duration: float | None = None) -> None:
    """Place a domain into backoff state."""
    wait_time = duration if duration is not None else settings.BACKOFF_DURATION_SECONDS
    _domain_backoffs[domain] = time.time() + wait_time


async def enforce_domain_rate_limit(domain: str) -> None:
    """
    Ensure at least RATE_LIMIT_DELAY_SECONDS (1 second) has elapsed
    since the previous request to the specified domain.
    """
    lock = _get_domain_lock(domain)
    async with lock:
        now = time.time()
        last_req = _domain_timestamps.get(domain, 0.0)
        elapsed = now - last_req
        needed_delay = settings.RATE_LIMIT_DELAY_SECONDS - elapsed

        if needed_delay > 0:
            await asyncio.sleep(needed_delay)

        _domain_timestamps[domain] = time.time()
