"""Shared caching functionality for tools."""

from abc import ABC, abstractmethod
from datetime import datetime, timezone


class CacheMixin(ABC):
    """Mixin providing TTL-based cache management."""

    CACHE_TTL_SECONDS = 3600  # 1 hour

    def __init__(self, *args, **kwargs) -> None:
        """Initialize cache timestamp."""
        super().__init__(*args, **kwargs)
        self._cache_timestamp: datetime | None = None

    def _is_cache_valid(self) -> bool:
        """Check if cache is still valid based on TTL.

        Returns:
            True if cache is valid, False if stale or empty
        """
        if self._cache_timestamp is None:
            return False
        age = (datetime.now(timezone.utc) - self._cache_timestamp).total_seconds()
        return age < self.CACHE_TTL_SECONDS

    async def _ensure_cache(self) -> None:
        """Ensure cache is valid, refresh if stale."""
        if not self._is_cache_valid():
            await self.warm_cache()

    @abstractmethod
    async def warm_cache(self) -> None:
        """Load data into cache. Must set self._cache_timestamp."""
        pass
