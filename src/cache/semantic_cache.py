"""Semantic cache implementation with LRU eviction."""

from collections import OrderedDict
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from src.cache.embeddings import EmbeddingService
from src.logging_config import get_logger

logger = get_logger(__name__)


@dataclass
class CacheEntry:
    """Cache entry with query embedding and response."""

    query: str
    embedding: list[float]
    response: str
    model_used: str
    created_at: datetime
    tool_calls: list[dict[str, Any]]


class SemanticCache:
    """LRU cache with semantic similarity lookup."""

    def __init__(
        self,
        embedding_service: EmbeddingService,
        max_size: int,
        ttl_seconds: int,
        similarity_threshold: float,
    ) -> None:
        """Initialize the semantic cache.

        Args:
            embedding_service: Service for generating embeddings
            max_size: Maximum number of entries to store
            ttl_seconds: Time-to-live for entries in seconds
            similarity_threshold: Minimum cosine similarity for cache hit
        """
        self._embedding_service = embedding_service
        self._max_size = max_size
        self._ttl_seconds = ttl_seconds
        self._similarity_threshold = similarity_threshold
        self._entries: OrderedDict[str, CacheEntry] = OrderedDict()
        self._hits = 0
        self._misses = 0

    async def get(self, query: str) -> CacheEntry | None:
        """Find cached response for semantically similar query.

        Args:
            query: User query to search for

        Returns:
            Cached entry if similar query found, None otherwise
        """
        # Evict expired entries first
        self._evict_expired()

        # Generate embedding for query
        query_embedding = await self._embedding_service.embed(query)

        # Find best matching entry
        best_match: CacheEntry | None = None
        best_similarity = -1.0

        for entry in self._entries.values():
            similarity = self._embedding_service.cosine_similarity(
                query_embedding, entry.embedding
            )

            if similarity > best_similarity:
                best_similarity = similarity
                best_match = entry

        # Check if best match meets threshold
        if best_match and best_similarity >= self._similarity_threshold:
            logger.info(
                "Cache hit",
                extra={
                    "query": query,
                    "cached_query": best_match.query,
                    "similarity": round(best_similarity, 4),
                },
            )
            self._hits += 1
            return best_match

        logger.debug(
            "Cache miss",
            extra={
                "query": query,
                "best_similarity": round(best_similarity, 4) if best_match else 0.0,
            },
        )
        self._misses += 1
        return None

    async def set(
        self,
        query: str,
        response: str,
        model: str,
        tool_calls: list[dict[str, Any]],
    ) -> None:
        """Store query-response pair in cache.

        Args:
            query: User query
            response: LLM response
            model: Model used for response
            tool_calls: Tool calls made during response generation
        """
        # Generate embedding
        embedding = await self._embedding_service.embed(query)

        # Create entry
        entry = CacheEntry(
            query=query,
            embedding=embedding,
            response=response,
            model_used=model,
            created_at=datetime.now(timezone.utc),
            tool_calls=tool_calls,
        )

        # Evict oldest if at capacity
        if len(self._entries) >= self._max_size:
            oldest_key = next(iter(self._entries))
            self._entries.pop(oldest_key)
            logger.debug("Evicted oldest cache entry", extra={"query": oldest_key})

        # Store entry (using query as key for LRU behavior)
        self._entries[query] = entry
        logger.debug("Cached response", extra={"query": query, "model": model})

    def _evict_expired(self) -> None:
        """Remove entries older than TTL."""
        now = datetime.now(timezone.utc)
        expired_keys = []

        for key, entry in self._entries.items():
            age_seconds = (now - entry.created_at).total_seconds()
            if age_seconds > self._ttl_seconds:
                expired_keys.append(key)

        for key in expired_keys:
            self._entries.pop(key)
            logger.debug("Evicted expired cache entry", extra={"query": key})

    @property
    def stats(self) -> dict[str, Any]:
        """Return cache statistics.

        Returns:
            Dictionary with hits, misses, size, and hit_rate
        """
        total_requests = self._hits + self._misses
        hit_rate = self._hits / total_requests if total_requests > 0 else 0.0

        return {
            "hits": self._hits,
            "misses": self._misses,
            "size": len(self._entries),
            "hit_rate": hit_rate,
        }
