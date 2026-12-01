import logging
from typing import Optional
from redis.asyncio import Redis
from src.config import settings

logger = logging.getLogger("budget_enforcer")


class BudgetExceeded(Exception):
    """Raised when run_id exceeds token or USD spend cap."""
    def __init__(self, run_id: str, current_cost: float, cap_cost: float, current_tokens: int, cap_tokens: int):
        self.run_id = run_id
        self.current_cost = current_cost
        self.cap_cost = cap_cost
        self.current_tokens = current_tokens
        self.cap_tokens = cap_tokens
        super().__init__(
            f"Budget exceeded for run {run_id}: "
            f"cost ${current_cost:.4f}/${cap_cost:.2f}, "
            f"tokens {current_tokens}/{cap_tokens}"
        )


class BudgetEnforcer:
    def __init__(self, redis_client: Optional[Redis] = None):
        self._redis = redis_client

    async def get_redis(self) -> Redis:
        if self._redis is None:
            self._redis = Redis.from_url(settings.REDIS_URL, decode_responses=True)
        return self._redis

    async def record_usage(
        self,
        run_id: str,
        tokens_in: int,
        tokens_out: int,
        cost_usd: float,
    ) -> tuple[int, float]:
        r = await self.get_redis()
        total_tokens = tokens_in + tokens_out

        pipe = r.pipeline()
        pipe.incrby(f"budget:{run_id}:tokens", total_tokens)
        pipe.incrbyfloat(f"budget:{run_id}:cost", cost_usd)
        pipe.expire(f"budget:{run_id}:tokens", 86400)
        pipe.expire(f"budget:{run_id}:cost", 86400)
        results = await pipe.execute()

        curr_tokens = int(results[0])
        curr_cost = float(results[1])
        return curr_tokens, curr_cost

    async def check_budget(self, run_id: str) -> tuple[int, float, bool]:
        r = await self.get_redis()
        tokens = await r.get(f"budget:{run_id}:tokens")
        cost = await r.get(f"budget:{run_id}:cost")

        curr_tokens = int(tokens) if tokens else 0
        curr_cost = float(cost) if cost else 0.0

        exceeded = (
            curr_cost >= settings.BUDGET_CAP_USD or
            curr_tokens >= settings.TOKEN_CAP
        )
        return curr_tokens, curr_cost, exceeded

    async def enforce(
        self,
        run_id: str,
        tokens_in: int = 0,
        tokens_out: int = 0,
        cost_usd: float = 0.0,
    ) -> None:
        curr_tokens, curr_cost = await self.record_usage(run_id, tokens_in, tokens_out, cost_usd)
        if curr_cost > settings.BUDGET_CAP_USD or curr_tokens > settings.TOKEN_CAP:
            raise BudgetExceeded(
                run_id=run_id,
                current_cost=curr_cost,
                cap_cost=settings.BUDGET_CAP_USD,
                current_tokens=curr_tokens,
                cap_tokens=settings.TOKEN_CAP,
            )
