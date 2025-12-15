"""Unit tests for semantic caching."""

import pytest
from datetime import datetime, timezone, timedelta
from unittest.mock import AsyncMock, Mock

from src.cache.semantic_cache import CacheEntry, SemanticCache
from src.cache.embeddings import EmbeddingService


class TestCacheEntry:
    """Test CacheEntry dataclass."""

    def test_create_cache_entry(self) -> None:
        """Test creating a CacheEntry instance."""
        now = datetime.now(timezone.utc)
        entry = CacheEntry(
            query="What was the latest SpaceX launch?",
            embedding=[0.1, 0.2, 0.3],
            response="The latest launch was Starlink...",
            model_used="gpt-4o-mini",
            created_at=now,
            tool_calls=[],
        )

        assert entry.query == "What was the latest SpaceX launch?"
        assert entry.embedding == [0.1, 0.2, 0.3]
        assert entry.response == "The latest launch was Starlink..."
        assert entry.model_used == "gpt-4o-mini"
        assert entry.created_at == now
        assert entry.tool_calls == []


class TestEmbeddingService:
    """Test EmbeddingService class."""

    @pytest.mark.asyncio
    async def test_embed_returns_vector(self) -> None:
        """Test embedding generation returns a vector."""
        service = EmbeddingService()

        # Mock the OpenAI client
        service.client = AsyncMock()
        mock_response = Mock()
        mock_response.data = [Mock(embedding=[0.1] * 1536)]
        service.client.embeddings.create = AsyncMock(return_value=mock_response)

        embedding = await service.embed("test query")

        assert isinstance(embedding, list)
        assert len(embedding) == 1536
        assert all(isinstance(x, float) for x in embedding)

    def test_cosine_similarity_identical_vectors(self) -> None:
        """Test cosine similarity of identical vectors is 1.0."""
        service = EmbeddingService()
        vec = [1.0, 2.0, 3.0]

        similarity = service.cosine_similarity(vec, vec)

        assert abs(similarity - 1.0) < 0.0001

    def test_cosine_similarity_orthogonal_vectors(self) -> None:
        """Test cosine similarity of orthogonal vectors is 0.0."""
        service = EmbeddingService()
        vec_a = [1.0, 0.0, 0.0]
        vec_b = [0.0, 1.0, 0.0]

        similarity = service.cosine_similarity(vec_a, vec_b)

        assert abs(similarity - 0.0) < 0.0001

    def test_cosine_similarity_opposite_vectors(self) -> None:
        """Test cosine similarity of opposite vectors is -1.0."""
        service = EmbeddingService()
        vec_a = [1.0, 2.0, 3.0]
        vec_b = [-1.0, -2.0, -3.0]

        similarity = service.cosine_similarity(vec_a, vec_b)

        assert abs(similarity - (-1.0)) < 0.0001


class TestSemanticCache:
    """Test SemanticCache class."""

    @pytest.fixture
    def mock_embedding_service(self) -> EmbeddingService:
        """Create a mock embedding service."""
        service = EmbeddingService()
        service.client = AsyncMock()
        return service

    @pytest.mark.asyncio
    async def test_exact_match_hits_cache(self, mock_embedding_service: EmbeddingService) -> None:
        """Test that exact same query hits cache."""
        cache = SemanticCache(
            embedding_service=mock_embedding_service,
            max_size=100,
            ttl_seconds=3600,
            similarity_threshold=0.92,
        )

        # Mock embedding to return same vector
        query_embedding = [0.5] * 1536
        mock_embedding_service.embed = AsyncMock(return_value=query_embedding)

        # Store entry
        await cache.set(
            query="What was the latest launch?",
            response="Starlink mission",
            model="gpt-4o-mini",
            tool_calls=[],
        )

        # Retrieve with same query
        result = await cache.get("What was the latest launch?")

        assert result is not None
        assert result.response == "Starlink mission"
        assert result.model_used == "gpt-4o-mini"
        assert cache.stats["hits"] == 1
        assert cache.stats["misses"] == 0

    @pytest.mark.asyncio
    async def test_similar_query_hits_cache(self, mock_embedding_service: EmbeddingService) -> None:
        """Test that semantically similar query hits cache."""
        cache = SemanticCache(
            embedding_service=mock_embedding_service,
            max_size=100,
            ttl_seconds=3600,
            similarity_threshold=0.92,
        )

        # Mock embeddings to be similar (>0.92)
        embedding_1 = [0.5] * 1536
        embedding_2 = [0.51] * 1536  # Very similar

        call_count = 0
        async def mock_embed(text: str) -> list[float]:
            nonlocal call_count
            call_count += 1
            return embedding_1 if call_count == 1 else embedding_2

        mock_embedding_service.embed = mock_embed

        # Store entry
        await cache.set(
            query="latest launch",
            response="Starlink mission",
            model="gpt-4o-mini",
            tool_calls=[],
        )

        # Retrieve with similar query
        result = await cache.get("most recent launch")

        assert result is not None
        assert result.response == "Starlink mission"
        assert cache.stats["hits"] == 1

    @pytest.mark.asyncio
    async def test_different_query_misses_cache(self, mock_embedding_service: EmbeddingService) -> None:
        """Test that different query misses cache."""
        cache = SemanticCache(
            embedding_service=mock_embedding_service,
            max_size=100,
            ttl_seconds=3600,
            similarity_threshold=0.92,
        )

        # Mock embeddings to be dissimilar (<0.92)
        embedding_1 = [1.0, 0.0] + [0.0] * 1534
        embedding_2 = [0.0, 1.0] + [0.0] * 1534  # Orthogonal

        call_count = 0
        async def mock_embed(text: str) -> list[float]:
            nonlocal call_count
            call_count += 1
            return embedding_1 if call_count == 1 else embedding_2

        mock_embedding_service.embed = mock_embed

        # Store entry
        await cache.set(
            query="latest launch",
            response="Starlink mission",
            model="gpt-4o-mini",
            tool_calls=[],
        )

        # Retrieve with different query
        result = await cache.get("rocket specifications")

        assert result is None
        assert cache.stats["misses"] == 1
        assert cache.stats["hits"] == 0

    @pytest.mark.asyncio
    async def test_expired_entry_misses_cache(self, mock_embedding_service: EmbeddingService) -> None:
        """Test that expired entry is not returned."""
        cache = SemanticCache(
            embedding_service=mock_embedding_service,
            max_size=100,
            ttl_seconds=1,  # 1 second TTL
            similarity_threshold=0.92,
        )

        # Mock embedding
        embedding = [0.5] * 1536
        mock_embedding_service.embed = AsyncMock(return_value=embedding)

        # Store entry
        await cache.set(
            query="test query",
            response="test response",
            model="gpt-4o-mini",
            tool_calls=[],
        )

        # Wait for expiry
        import asyncio
        await asyncio.sleep(1.1)

        # Try to retrieve
        result = await cache.get("test query")

        assert result is None
        assert cache.stats["misses"] == 1

    @pytest.mark.asyncio
    async def test_cache_eviction_at_capacity(self, mock_embedding_service: EmbeddingService) -> None:
        """Test that oldest entry is evicted when cache is full."""
        cache = SemanticCache(
            embedding_service=mock_embedding_service,
            max_size=3,  # Small cache
            ttl_seconds=3600,
            similarity_threshold=0.92,
        )

        # Use orthogonal embeddings to ensure no accidental matches
        embeddings = {
            "query1": [1.0, 0.0, 0.0] + [0.0] * 1533,
            "query2": [0.0, 1.0, 0.0] + [0.0] * 1533,
            "query3": [0.0, 0.0, 1.0] + [0.0] * 1533,
            "query4": [0.0, 0.0, 0.0, 1.0] + [0.0] * 1532,
        }

        async def mock_embed(text: str) -> list[float]:
            return embeddings.get(text, [0.0] * 1536)

        mock_embedding_service.embed = mock_embed

        # Fill cache to capacity
        await cache.set("query1", "response1", "gpt-4o-mini", [])
        await cache.set("query2", "response2", "gpt-4o-mini", [])
        await cache.set("query3", "response3", "gpt-4o-mini", [])

        assert cache.stats["size"] == 3

        # Add one more to trigger eviction
        await cache.set("query4", "response4", "gpt-4o-mini", [])

        # Cache should still be at max size
        assert cache.stats["size"] == 3

        # Oldest entry (query1) should be gone
        result = await cache.get("query1")
        assert result is None

    @pytest.mark.asyncio
    async def test_cache_stats_tracking(self, mock_embedding_service: EmbeddingService) -> None:
        """Test that cache statistics are tracked correctly."""
        cache = SemanticCache(
            embedding_service=mock_embedding_service,
            max_size=100,
            ttl_seconds=3600,
            similarity_threshold=0.92,
        )

        # Initial stats
        stats = cache.stats
        assert stats["hits"] == 0
        assert stats["misses"] == 0
        assert stats["size"] == 0
        assert stats["hit_rate"] == 0.0

        # Mock embeddings
        embedding = [0.5] * 1536
        mock_embedding_service.embed = AsyncMock(return_value=embedding)

        # Add entry
        await cache.set("query", "response", "gpt-4o-mini", [])
        assert cache.stats["size"] == 1

        # Cache hit
        result = await cache.get("query")
        assert result is not None
        assert cache.stats["hits"] == 1
        assert cache.stats["hit_rate"] == 1.0

        # Cache miss (different embedding)
        mock_embedding_service.embed = AsyncMock(return_value=[0.0] * 1536)
        result = await cache.get("different query")
        assert result is None
        assert cache.stats["misses"] == 1
        assert cache.stats["hit_rate"] == 0.5  # 1 hit, 1 miss

    def test_empty_cache_stats(self, mock_embedding_service: EmbeddingService) -> None:
        """Test stats for empty cache."""
        cache = SemanticCache(
            embedding_service=mock_embedding_service,
            max_size=100,
            ttl_seconds=3600,
            similarity_threshold=0.92,
        )

        stats = cache.stats
        assert stats["hits"] == 0
        assert stats["misses"] == 0
        assert stats["size"] == 0
        assert stats["hit_rate"] == 0.0
