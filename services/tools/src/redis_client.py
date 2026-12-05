import time
from typing import cast

import redis.asyncio as aioredis

from src.config import settings

# In-memory cache fallback when Redis is offline
_in_memory_cache: dict[str, tuple[str, float]] = {}


class RedisManager:
    def __init__(self) -> None:
        self.client: aioredis.Redis | None = None
        self._connected: bool = False

    async def get_client(self) -> aioredis.Redis | None:
        if self.client is None:
            try:
                self.client = aioredis.from_url(
                    settings.REDIS_URL,
                    decode_responses=True,
                    socket_connect_timeout=1.0,
                    socket_timeout=1.0,
                )
                await self.client.ping()
                self._connected = True
            except Exception:
                self._connected = False
                self.client = None
        return self.client

    async def is_connected(self) -> bool:
        try:
            client = await self.get_client()
            if client:
                await client.ping()
                return True
        except Exception:
            self._connected = False
        return False

    async def get(self, key: str) -> str | None:
        """Get value from Redis, fallback to in-memory cache if disconnected."""
        try:
            client = await self.get_client()
            if client:
                return cast("str | None", await client.get(key))
        except Exception:
            self._connected = False

        # In-memory fallback
        if key in _in_memory_cache:
            val, expiry = _in_memory_cache[key]
            if time.time() < expiry:
                return val
            del _in_memory_cache[key]
        return None

    async def set(self, key: str, value: str, ex: int | None = None) -> None:
        """Set value in Redis with TTL, fallback to in-memory cache."""
        try:
            client = await self.get_client()
            if client:
                await client.set(key, value, ex=ex)
                return
        except Exception:
            self._connected = False

        # In-memory fallback
        ttl = ex if ex is not None else settings.CACHE_TTL_SECONDS
        _in_memory_cache[key] = (value, time.time() + ttl)

    async def close(self) -> None:
        if self.client:
            await self.client.close()
            self.client = None
            self._connected = False


redis_manager = RedisManager()
