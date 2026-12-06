"""Verdict cache: cache key to run id. Redis when set, else this process."""

import logging
import time
from typing import cast

from redis.asyncio import Redis

from src.config import settings

logger = logging.getLogger("gateway_cache")

_memory: dict[str, tuple[str, float]] = {}


async def get(key: str) -> str | None:
    if settings.REDIS_URL:
        try:
            async with Redis.from_url(settings.REDIS_URL, decode_responses=True) as client:
                return cast(str | None, await client.get(key))
        except Exception as exc:
            logger.warning("Redis read failed: %s", exc)
    value, expires = _memory.get(key, (None, 0.0))
    return value if time.time() < expires else None


async def put(key: str, value: str) -> None:
    ttl = settings.VERDICT_CACHE_TTL_SECONDS
    if settings.REDIS_URL:
        try:
            async with Redis.from_url(settings.REDIS_URL, decode_responses=True) as client:
                await client.set(key, value, ex=ttl)
                return
        except Exception as exc:
            logger.warning("Redis write failed: %s", exc)
    _memory[key] = (value, time.time() + ttl)
