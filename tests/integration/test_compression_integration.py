"""Integration test for result compression in agent."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from src.agent.core import SpaceXAgent


class TestCompressionIntegration:
    """Test that compression works end-to-end in the agent."""

    @pytest.mark.asyncio
    async def test_large_result_gets_compressed(self) -> None:
        """Verify that large tool results trigger compression."""
        agent = SpaceXAgent()

        # Create a large mock result (over 2000 chars)
        large_result = "x" * 2500

        # Mock the launches tool to return large result
        agent.launches_tool.execute = AsyncMock(return_value=large_result)

        # Create a mock tool call
        mock_tool_call = MagicMock()
        mock_tool_call.function.name = "search_launches"
        mock_tool_call.function.arguments = '{"query_type": "latest"}'

        # Execute the tool
        result = await agent._execute_tool(mock_tool_call)

        # Verify compression happened
        assert len(result) < len(large_result)
        assert "[truncated for brevity]" in result

    @pytest.mark.asyncio
    async def test_small_result_not_compressed(self) -> None:
        """Verify that small tool results pass through unchanged."""
        agent = SpaceXAgent()

        # Create a small mock result
        small_result = "Mission: Test\nDate: 2024-01-01\nStatus: Success"

        # Mock the launches tool
        agent.launches_tool.execute = AsyncMock(return_value=small_result)

        # Create a mock tool call
        mock_tool_call = MagicMock()
        mock_tool_call.function.name = "search_launches"
        mock_tool_call.function.arguments = '{"query_type": "latest"}'

        # Execute the tool
        result = await agent._execute_tool(mock_tool_call)

        # Verify no compression
        assert result == small_result
        assert "[truncated" not in result

    @pytest.mark.asyncio
    async def test_compression_logging(self) -> None:
        """Verify that compression stats are logged."""
        agent = SpaceXAgent()

        # Create a large mock result
        large_result = "x" * 2500

        # Mock the launches tool
        agent.launches_tool.execute = AsyncMock(return_value=large_result)

        # Create a mock tool call
        mock_tool_call = MagicMock()
        mock_tool_call.function.name = "search_launches"
        mock_tool_call.function.arguments = '{"query_type": "latest"}'

        # Patch logger to verify logging
        with patch('src.agent.core.logger') as mock_logger:
            # Execute the tool
            await agent._execute_tool(mock_tool_call)

            # Verify debug log was called with compression stats
            mock_logger.debug.assert_any_call(
                "Compressed result",
                extra={
                    "tool": "search_launches",
                    "original": 2500,
                    "compressed": pytest.approx(800, abs=100),
                    "reduction_pct": pytest.approx(68, abs=10)
                }
            )
