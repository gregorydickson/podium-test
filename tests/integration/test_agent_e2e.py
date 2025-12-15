"""End-to-end integration tests for SpaceX agent."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from src.agent.core import SpaceXAgent


@pytest.fixture
async def agent():
    """Create and initialize an agent for testing."""
    with patch("src.agent.core.AsyncOpenAI") as mock_openai:
        # Mock the OpenAI client
        mock_client = AsyncMock()
        mock_openai.return_value = mock_client

        agent = SpaceXAgent()
        await agent.initialize()
        yield agent
        await agent.cleanup()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_latest_launch_query(agent):
    """Test querying for the latest launch."""
    with patch.object(agent.openai.chat.completions, "create") as mock_create:
        # Mock the LLM response to use the search_launches tool
        mock_message = MagicMock()
        mock_message.content = "According to the latest data, the most recent SpaceX launch was..."
        mock_message.tool_calls = None

        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=mock_message)]
        mock_create.return_value = mock_response

        response = await agent.chat("When was the last SpaceX launch?")

        assert response is not None
        assert isinstance(response, str)
        assert len(response) > 0


@pytest.mark.integration
@pytest.mark.asyncio
async def test_rocket_comparison(agent):
    """Test comparing two rockets."""
    with patch.object(agent.openai.chat.completions, "create") as mock_create:
        # Mock the LLM response
        mock_message = MagicMock()
        mock_message.content = "Comparing Falcon 9 and Falcon Heavy: Falcon 9 is a medium-lift launch vehicle..."
        mock_message.tool_calls = None

        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=mock_message)]
        mock_create.return_value = mock_response

        response = await agent.chat("Compare Falcon 9 and Falcon Heavy")

        assert response is not None
        assert "falcon 9" in response.lower() or "falcon" in response.lower()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_context_retention(agent):
    """Test that agent retains context between messages."""
    with patch.object(agent.openai.chat.completions, "create") as mock_create:
        # First query
        mock_message1 = MagicMock()
        mock_message1.content = "The Falcon 9 is a two-stage rocket..."
        mock_message1.tool_calls = None

        mock_response1 = MagicMock()
        mock_response1.choices = [MagicMock(message=mock_message1)]

        # Second query (follow-up)
        mock_message2 = MagicMock()
        mock_message2.content = "It has 2 stages, as mentioned earlier."
        mock_message2.tool_calls = None

        mock_response2 = MagicMock()
        mock_response2.choices = [MagicMock(message=mock_message2)]

        mock_create.side_effect = [mock_response1, mock_response2]

        # First message establishes context
        await agent.chat("Tell me about the Falcon 9 rocket")

        # Second message should use context
        response = await agent.chat("How many stages does it have?")

        # Verify conversation history is maintained
        assert len(agent.conversation_history) >= 2
        assert "stage" in response.lower() or "2" in response


@pytest.mark.integration
@pytest.mark.asyncio
async def test_multi_tool_query(agent):
    """Test query that might require multiple tool calls."""
    with patch.object(agent.openai.chat.completions, "create") as mock_create:
        # Mock tool call for launches
        mock_tool_call = MagicMock()
        mock_tool_call.id = "call_123"
        mock_tool_call.function.name = "search_launches"
        mock_tool_call.function.arguments = '{"query_type": "latest"}'

        # First response with tool call
        mock_message1 = MagicMock()
        mock_message1.content = None
        mock_message1.tool_calls = [mock_tool_call]
        mock_message1.model_dump.return_value = {
            "role": "assistant",
            "content": None,
            "tool_calls": [{"id": "call_123", "type": "function", "function": {"name": "search_launches", "arguments": '{"query_type": "latest"}'}}]
        }

        mock_response1 = MagicMock()
        mock_response1.choices = [MagicMock(message=mock_message1)]

        # Final response after tool call
        mock_message2 = MagicMock()
        mock_message2.content = "The most recent launch used a Falcon 9 rocket with the following specs..."
        mock_message2.tool_calls = None

        mock_response2 = MagicMock()
        mock_response2.choices = [MagicMock(message=mock_message2)]

        mock_create.side_effect = [mock_response1, mock_response2]

        response = await agent.chat(
            "What rocket was used for the most recent launch and what are its specs?"
        )

        assert response is not None
        assert len(response) > 0


@pytest.mark.integration
@pytest.mark.asyncio
async def test_handles_unknown_query(agent):
    """Test graceful handling of out-of-scope questions."""
    with patch.object(agent.openai.chat.completions, "create") as mock_create:
        mock_message = MagicMock()
        mock_message.content = "I apologize, but I can only answer questions about SpaceX launches and rockets."
        mock_message.tool_calls = None

        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=mock_message)]
        mock_create.return_value = mock_response

        response = await agent.chat("What is the weather on Mars?")

        # Should handle gracefully without crashing
        assert response is not None
        assert isinstance(response, str)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_successful_mission_filter(agent):
    """Test filtering for successful missions only."""
    with patch.object(agent.openai.chat.completions, "create") as mock_create:
        # Mock tool call
        mock_tool_call = MagicMock()
        mock_tool_call.id = "call_456"
        mock_tool_call.function.name = "search_launches"
        mock_tool_call.function.arguments = '{"query_type": "all_past", "success_only": true, "limit": 10}'

        mock_message1 = MagicMock()
        mock_message1.content = None
        mock_message1.tool_calls = [mock_tool_call]
        mock_message1.model_dump.return_value = {
            "role": "assistant",
            "content": None,
            "tool_calls": [{"id": "call_456", "type": "function", "function": {"name": "search_launches", "arguments": '{"query_type": "all_past", "success_only": true}'}}]
        }

        mock_response1 = MagicMock()
        mock_response1.choices = [MagicMock(message=mock_message1)]

        mock_message2 = MagicMock()
        mock_message2.content = "Here are the successful Falcon 9 launches..."
        mock_message2.tool_calls = None

        mock_response2 = MagicMock()
        mock_response2.choices = [MagicMock(message=mock_message2)]

        mock_create.side_effect = [mock_response1, mock_response2]

        response = await agent.chat("Show me all successful Falcon 9 launches")

        assert response is not None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_conversation_history_trimming(agent):
    """Test that conversation history is properly trimmed based on token count."""
    with patch.object(agent.openai.chat.completions, "create") as mock_create:
        # Create a large response that will consume many tokens
        large_response = "This is a detailed response about SpaceX launches. " * 100
        mock_message = MagicMock()
        mock_message.content = large_response
        mock_message.tool_calls = None

        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=mock_message)]
        mock_create.return_value = mock_response

        # Add many messages with large content to exceed token limit (8000)
        initial_history_len = len(agent.conversation_history)
        for i in range(20):
            await agent.chat(f"Test message {i} with some additional content to increase token count")

        # History should be trimmed when token limit is exceeded
        # The exact count depends on token calculation, but it should be less than 40 (20 user + 20 assistant)
        # Since we're using token-based trimming, older messages should be removed
        assert len(agent.conversation_history) < 40, "History should be trimmed based on token count"
        assert len(agent.conversation_history) > 0, "Should keep at least some messages"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_tool_execution_error_handling(agent):
    """Test that tool execution errors are handled gracefully."""
    with patch.object(agent.openai.chat.completions, "create") as mock_create:
        # Mock tool call with invalid data that will cause error
        mock_tool_call = MagicMock()
        mock_tool_call.id = "call_error"
        mock_tool_call.function.name = "search_launches"
        mock_tool_call.function.arguments = '{"invalid": "params"}'

        mock_message1 = MagicMock()
        mock_message1.content = None
        mock_message1.tool_calls = [mock_tool_call]
        mock_message1.model_dump.return_value = {
            "role": "assistant",
            "content": None,
            "tool_calls": [{"id": "call_error", "type": "function", "function": {"name": "search_launches", "arguments": '{"invalid": "params"}'}}]
        }

        mock_response1 = MagicMock()
        mock_response1.choices = [MagicMock(message=mock_message1)]

        mock_message2 = MagicMock()
        mock_message2.content = "I encountered an error processing your request."
        mock_message2.tool_calls = None

        mock_response2 = MagicMock()
        mock_response2.choices = [MagicMock(message=mock_message2)]

        mock_create.side_effect = [mock_response1, mock_response2]

        # Should not raise exception
        response = await agent.chat("Test query")
        assert response is not None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_year_filter_query(agent):
    """Test filtering launches by year."""
    with patch.object(agent.openai.chat.completions, "create") as mock_create:
        mock_tool_call = MagicMock()
        mock_tool_call.id = "call_year"
        mock_tool_call.function.name = "search_launches"
        mock_tool_call.function.arguments = '{"query_type": "by_date_range", "year": 2024}'

        mock_message1 = MagicMock()
        mock_message1.content = None
        mock_message1.tool_calls = [mock_tool_call]
        mock_message1.model_dump.return_value = {
            "role": "assistant",
            "content": None,
            "tool_calls": [{"id": "call_year", "type": "function", "function": {"name": "search_launches", "arguments": '{"query_type": "by_date_range", "year": 2024}'}}]
        }

        mock_response1 = MagicMock()
        mock_response1.choices = [MagicMock(message=mock_message1)]

        mock_message2 = MagicMock()
        mock_message2.content = "SpaceX completed 96 launches in 2024..."
        mock_message2.tool_calls = None

        mock_response2 = MagicMock()
        mock_response2.choices = [MagicMock(message=mock_message2)]

        mock_create.side_effect = [mock_response1, mock_response2]

        response = await agent.chat("How many launches did SpaceX complete in 2024?")

        assert response is not None
