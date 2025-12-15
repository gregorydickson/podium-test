"""Integration tests for agent with semantic caching."""

import pytest
from unittest.mock import AsyncMock, Mock, patch

from src.agent.core import SpaceXAgent
from src.config import settings


class TestAgentWithCache:
    """Test agent behavior with semantic caching enabled."""

    @pytest.fixture
    def mock_openai_response(self) -> Mock:
        """Create a mock OpenAI response."""
        mock_response = Mock()
        mock_response.choices = [Mock()]
        mock_response.choices[0].message = Mock()
        mock_response.choices[0].message.content = "This is a test response"
        mock_response.choices[0].message.tool_calls = None
        mock_response.usage = Mock()
        mock_response.usage.prompt_tokens = 100
        mock_response.usage.completion_tokens = 50
        return mock_response

    @pytest.mark.asyncio
    async def test_cache_disabled_bypasses_lookup(self, mock_openai_response: Mock) -> None:
        """Test that cache lookup is bypassed when cache is disabled."""
        with patch.object(settings, "cache_enabled", False):
            agent = SpaceXAgent()
            agent.openai.chat.completions.create = AsyncMock(return_value=mock_openai_response)

            # First call - should hit LLM
            response1 = await agent.chat("What is SpaceX?")
            assert response1 == "This is a test response"
            assert agent.openai.chat.completions.create.call_count == 1

            # Second call with same query - should still hit LLM (no cache)
            response2 = await agent.chat("What is SpaceX?")
            assert response2 == "This is a test response"
            assert agent.openai.chat.completions.create.call_count == 2

    @pytest.mark.asyncio
    async def test_cache_hit_returns_without_llm_call(self, mock_openai_response: Mock) -> None:
        """Test that cache hit returns response without calling LLM."""
        with patch.object(settings, "cache_enabled", True):
            agent = SpaceXAgent()
            agent.openai.chat.completions.create = AsyncMock(return_value=mock_openai_response)

            # Mock the embedding service to return consistent embeddings
            assert agent.cache is not None
            embedding = [0.5] * 1536
            agent.cache._embedding_service.embed = AsyncMock(return_value=embedding)

            # First call - should hit LLM and cache result
            response1 = await agent.chat("What is SpaceX?")
            assert response1 == "This is a test response"
            assert agent.openai.chat.completions.create.call_count == 1

            # Second call with same query - should hit cache
            response2 = await agent.chat("What is SpaceX?")
            assert response2 == "This is a test response"
            # LLM should not be called again
            assert agent.openai.chat.completions.create.call_count == 1

            # Verify cache stats
            # First call: miss (nothing cached yet)
            # Second call: hit (found in cache)
            stats = agent.cache.stats
            assert stats["hits"] == 1
            assert stats["misses"] == 1  # First call was a miss

    @pytest.mark.asyncio
    async def test_cache_tracks_usage_correctly(self, mock_openai_response: Mock) -> None:
        """Test that usage tracker handles cached responses."""
        with patch.object(settings, "cache_enabled", True):
            agent = SpaceXAgent()
            agent.openai.chat.completions.create = AsyncMock(return_value=mock_openai_response)

            # Mock the embedding service to return consistent embeddings
            assert agent.cache is not None
            embedding = [0.5] * 1536
            agent.cache._embedding_service.embed = AsyncMock(return_value=embedding)

            # First call - LLM usage
            await agent.chat("What is SpaceX?")

            # Second call - cached (zero tokens)
            await agent.chat("What is SpaceX?")

            # Check usage stats
            summary = agent.get_usage_summary()
            assert "Total Queries: 2" in summary
            assert "Cache Hit Rate: 50.0%" in summary

    @pytest.mark.asyncio
    async def test_different_query_misses_cache(self, mock_openai_response: Mock) -> None:
        """Test that different query results in cache miss."""
        with patch.object(settings, "cache_enabled", True):
            agent = SpaceXAgent()
            agent.openai.chat.completions.create = AsyncMock(return_value=mock_openai_response)

            # Mock the embedding service to return different embeddings for different queries
            assert agent.cache is not None
            embeddings = {
                "What is SpaceX?": [1.0, 0.0] + [0.0] * 1534,
                "Tell me about rockets": [0.0, 1.0] + [0.0] * 1534,
            }

            async def mock_embed(text: str) -> list[float]:
                return embeddings.get(text, [0.0] * 1536)

            agent.cache._embedding_service.embed = mock_embed

            # First call
            await agent.chat("What is SpaceX?")
            assert agent.openai.chat.completions.create.call_count == 1

            # Different query - should miss cache and hit LLM
            await agent.chat("Tell me about rockets")
            assert agent.openai.chat.completions.create.call_count == 2

            # Verify cache stats
            # First call: miss (nothing cached yet)
            # Second call: miss (different query)
            stats = agent.cache.stats
            assert stats["misses"] == 2  # Both calls missed
