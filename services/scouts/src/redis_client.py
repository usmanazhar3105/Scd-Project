import json

import redis.asyncio as aioredis

from src.config import settings

# In-memory queue fallback for offline/test mode
_in_memory_queue: list[str] = []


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

    async def push_raw_item(self, item_dict: dict) -> None:
        """Push a raw item to the Redis queue key 'raw_items'."""
        serialized = json.dumps(item_dict)
        try:
            client = await self.get_client()
            if client:
                await client.rpush(settings.REDIS_QUEUE_KEY, serialized)
                return
        except Exception:
            self._connected = False

        # In-memory queue fallback
        _in_memory_queue.append(serialized)

    async def get_queue_length(self) -> int:
        """Get number of items in raw_items queue."""
        try:
            client = await self.get_client()
            if client:
                return await client.llen(settings.REDIS_QUEUE_KEY)
        except Exception:
            self._connected = False
        return len(_in_memory_queue)

    async def close(self) -> None:
        if self.client:
            await self.client.close()
            self.client = None
            self._connected = False


redis_manager = RedisManager()
