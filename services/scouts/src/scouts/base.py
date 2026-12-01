from abc import ABC, abstractmethod

from src.schemas import RawItem


class BaseScout(ABC):
    @abstractmethod
    async def run(self, limit: int = 10) -> list[RawItem]:
        """Execute scout extraction and return standardized raw items."""
        pass
