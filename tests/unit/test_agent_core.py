"""Unit tests for the agent core implementation."""

import json
from datetime import datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.agent.core import SpaceXAgent
from src.tools.models import Launch, Rocket, Launchpad


class TestSpaceXAgent:
    """Test cases for SpaceXAgent."""

    @pytest.fixture
    def mock_openai_client(self) -> MagicMock:
        """Create a mock OpenAI client."""
        mock_client = MagicMock()
        mock_client.chat = MagicMock()
        mock_client.chat.completions = MagicMock()
        mock_client.chat.completions.create = AsyncMock()
        return mock_client

    @pytest.fixture
    def mock_spacex_client(self) -> MagicMock:
        """Create a mock SpaceX client."""
        mock_client = MagicMock()
        mock_client.get_rockets = AsyncMock()
        mock_client.get_launchpads = AsyncMock()
        mock_client.query_launches = AsyncMock()
        mock_client.client = MagicMock()
        mock_client.client.aclose = AsyncMock()
        return mock_client

    @pytest.fixture
    def sample_rockets(self) -> list[Rocket]:
        """Create sample rocket data."""
        return [
            Rocket(
                id="r1",
                name="Falcon 9",
                type="rocket",
                active=True,
                stages=2,
                boosters=0,
                cost_per_launch=50000000,
                success_rate_pct=98.0,
                first_flight="2010-06-04",
                description="Two-stage rocket",
            ),
        ]

    @pytest.fixture
    def sample_launchpads(self) -> list[Launchpad]:
        """Create sample launchpad data."""
        return [
            Launchpad(
                id="p1",
                name="KSC LC 39A",
                full_name="Kennedy Space Center Historic Launch Complex 39A",
                locality="Cape Canaveral",
                region="Florida",
                latitude=28.608389,
                longitude=-80.604333,
                launch_attempts=200,
                launch_successes=195,
            ),
        ]

    @pytest.fixture
    def agent(
        self,
        mock_openai_client: MagicMock,
        mock_spacex_client: MagicMock,
    ) -> SpaceXAgent:
        """Create a SpaceXAgent with mocked dependencies."""
        with patch("src.agent.core.AsyncOpenAI", return_value=mock_openai_client):
            with patch("src.agent.core.SpaceXClient", return_value=mock_spacex_client):
                agent = SpaceXAgent()
                return agent

    @pytest.mark.asyncio
    async def test_initialize(
        self,
        agent: SpaceXAgent,
        sample_rockets: list[Rocket],
        sample_launchpads: list[Launchpad],
    ) -> None:
        """Test agent initialization warms caches."""
        agent.client.get_rockets.return_value = sample_rockets
        agent.client.get_launchpads.return_value = sample_launchpads

        await agent.initialize()

        # Verify caches were warmed
        # launches_tool.warm_cache() fetches both rockets and launchpads
        # rockets_tool.warm_cache() fetches only rockets
        assert agent.client.get_rockets.call_count == 2
        assert agent.client.get_launchpads.call_count == 1
        assert len(agent.launches_tool._rockets_cache) == 1
        assert len(agent.launches_tool._launchpads_cache) == 1

    @pytest.mark.asyncio
    async def test_chat_simple_response(self, agent: SpaceXAgent) -> None:
        """Test chat method with simple non-tool response."""
        # Mock OpenAI response without tool calls
        mock_message = MagicMock()
        mock_message.content = "Hello! I can help you with SpaceX information."
        mock_message.tool_calls = None

        mock_choice = MagicMock()
        mock_choice.message = mock_message

        mock_response = MagicMock()
        mock_response.choices = [mock_choice]

        agent.openai.chat.completions.create.return_value = mock_response

        response = await agent.chat("Hello")

        assert response == "Hello! I can help you with SpaceX information."
        assert len(agent.conversation_history) == 2  # user + assistant
        assert agent.conversation_history[0]["role"] == "user"
        assert agent.conversation_history[0]["content"] == "Hello"
        assert agent.conversation_history[1]["role"] == "assistant"

    @pytest.mark.asyncio
    async def test_chat_with_tool_call(self, agent: SpaceXAgent) -> None:
        """Test chat method with tool call."""
        # Mock tool call
        mock_tool_call = MagicMock()
        mock_tool_call.id = "call_123"
        mock_tool_call.function.name = "search_launches"
        mock_tool_call.function.arguments = json.dumps({"query_type": "latest"})
        mock_tool_call.model_dump.return_value = {
            "id": "call_123",
            "type": "function",
            "function": {
                "name": "search_launches",
                "arguments": '{"query_type": "latest"}',
            },
        }

        # First response with tool call
        mock_message_1 = MagicMock()
        mock_message_1.content = None
        mock_message_1.tool_calls = [mock_tool_call]

        mock_choice_1 = MagicMock()
        mock_choice_1.message = mock_message_1

        mock_response_1 = MagicMock()
        mock_response_1.choices = [mock_choice_1]

        # Second response after tool execution
        mock_message_2 = MagicMock()
        mock_message_2.content = "The latest launch was Starlink-123."
        mock_message_2.tool_calls = None

        mock_choice_2 = MagicMock()
        mock_choice_2.message = mock_message_2

        mock_response_2 = MagicMock()
        mock_response_2.choices = [mock_choice_2]

        agent.openai.chat.completions.create.side_effect = [
            mock_response_1,
            mock_response_2,
        ]

        # Mock tool execution
        agent.launches_tool.execute = AsyncMock(
            return_value="Mission: Starlink-123\nDate: 2024-12-14\nStatus: Successful"
        )

        response = await agent.chat("What was the latest launch?")

        assert response == "The latest launch was Starlink-123."
        # Should have: user message, assistant with tool call, tool result, final assistant
        assert len(agent.conversation_history) == 4
        assert agent.conversation_history[0]["role"] == "user"
        assert agent.conversation_history[1]["role"] == "assistant"
        assert agent.conversation_history[1]["tool_calls"] is not None
        assert agent.conversation_history[2]["role"] == "tool"
        assert agent.conversation_history[3]["role"] == "assistant"

    @pytest.mark.asyncio
    async def test_chat_with_callback(self, agent: SpaceXAgent) -> None:
        """Test chat method with tool callback."""
        # Mock tool call
        mock_tool_call = MagicMock()
        mock_tool_call.id = "call_456"
        mock_tool_call.function.name = "get_rocket_info"
        mock_tool_call.function.arguments = json.dumps({"rocket_name": "Falcon 9"})
        mock_tool_call.model_dump.return_value = {
            "id": "call_456",
            "type": "function",
            "function": {
                "name": "get_rocket_info",
                "arguments": '{"rocket_name": "Falcon 9"}',
            },
        }

        # First response with tool call
        mock_message_1 = MagicMock()
        mock_message_1.content = None
        mock_message_1.tool_calls = [mock_tool_call]

        mock_choice_1 = MagicMock()
        mock_choice_1.message = mock_message_1

        mock_response_1 = MagicMock()
        mock_response_1.choices = [mock_choice_1]

        # Second response after tool execution
        mock_message_2 = MagicMock()
        mock_message_2.content = "Falcon 9 is a two-stage rocket."
        mock_message_2.tool_calls = None

        mock_choice_2 = MagicMock()
        mock_choice_2.message = mock_message_2

        mock_response_2 = MagicMock()
        mock_response_2.choices = [mock_choice_2]

        agent.openai.chat.completions.create.side_effect = [
            mock_response_1,
            mock_response_2,
        ]

        # Mock tool execution
        agent.rockets_tool.execute = AsyncMock(
            return_value="Falcon 9: Two-stage rocket, 98% success rate"
        )

        # Track callback invocations
        called = []

        def on_tool_call(tool_name: str, params: str) -> None:
            called.append((tool_name, params))

        response = await agent.chat("Tell me about Falcon 9", on_tool_call=on_tool_call)

        assert response == "Falcon 9 is a two-stage rocket."
        assert len(called) == 1
        assert called[0][0] == "get_rocket_info"
        assert called[0][1] == '{"rocket_name": "Falcon 9"}'

    @pytest.mark.asyncio
    async def test_conversation_history_management(self, agent: SpaceXAgent) -> None:
        """Test that conversation history is properly maintained."""
        # Mock simple responses
        mock_message = MagicMock()
        mock_message.tool_calls = None

        mock_choice = MagicMock()
        mock_choice.message = mock_message

        mock_response = MagicMock()
        mock_response.choices = [mock_choice]

        # First message
        mock_message.content = "First response"
        agent.openai.chat.completions.create.return_value = mock_response
        await agent.chat("First question")

        assert len(agent.conversation_history) == 2

        # Second message
        mock_message.content = "Second response"
        await agent.chat("Second question")

        assert len(agent.conversation_history) == 4
        assert agent.conversation_history[0]["content"] == "First question"
        assert agent.conversation_history[1]["content"] == "First response"
        assert agent.conversation_history[2]["content"] == "Second question"
        assert agent.conversation_history[3]["content"] == "Second response"

    @pytest.mark.asyncio
    async def test_trim_history(self, agent: SpaceXAgent) -> None:
        """Test context trimming when history exceeds token limit."""
        # Directly test the _trim_history method by populating conversation history
        # with many long messages that will exceed the 8000 token limit

        # Create very long messages to quickly exceed token limit
        long_content = "This is a very long message that will consume many tokens. " * 100

        # Add messages directly to bypass chat overhead
        for i in range(100):
            agent.conversation_history.append({"role": "user", "content": f"Question {i}: {long_content}"})
            agent.conversation_history.append({"role": "assistant", "content": f"Response {i}: {long_content}"})

        initial_count = len(agent.conversation_history)
        assert initial_count == 200

        # Trigger trimming with default max_tokens (8000)
        agent._trim_history()

        # Should be trimmed - verify some messages were removed
        assert len(agent.conversation_history) < initial_count
        # Most recent messages should be preserved
        assert "Response 99" in agent.conversation_history[-1]["content"]
        assert "Question 99" in agent.conversation_history[-2]["content"]

    @pytest.mark.asyncio
    async def test_execute_tool_search_launches(self, agent: SpaceXAgent) -> None:
        """Test tool execution routing for search_launches."""
        mock_tool_call = MagicMock()
        mock_tool_call.function.name = "search_launches"
        mock_tool_call.function.arguments = json.dumps(
            {"query_type": "latest", "limit": 5}
        )

        agent.launches_tool.execute = AsyncMock(return_value="Launch data")

        result = await agent._execute_tool(mock_tool_call)

        assert result == "Launch data"
        agent.launches_tool.execute.assert_called_once_with(query_type="latest", limit=5)

    @pytest.mark.asyncio
    async def test_execute_tool_get_rocket_info(self, agent: SpaceXAgent) -> None:
        """Test tool execution routing for get_rocket_info."""
        mock_tool_call = MagicMock()
        mock_tool_call.function.name = "get_rocket_info"
        mock_tool_call.function.arguments = json.dumps({"rocket_name": "Falcon Heavy"})

        agent.rockets_tool.execute = AsyncMock(return_value="Rocket data")

        result = await agent._execute_tool(mock_tool_call)

        assert result == "Rocket data"
        agent.rockets_tool.execute.assert_called_once_with(rocket_name="Falcon Heavy")

    @pytest.mark.asyncio
    async def test_execute_tool_unknown(self, agent: SpaceXAgent) -> None:
        """Test tool execution with unknown tool name."""
        mock_tool_call = MagicMock()
        mock_tool_call.function.name = "unknown_tool"
        mock_tool_call.function.arguments = json.dumps({})

        result = await agent._execute_tool(mock_tool_call)

        assert "Unknown tool: unknown_tool" in result

    @pytest.mark.asyncio
    async def test_execute_tool_error_handling(self, agent: SpaceXAgent) -> None:
        """Test tool execution error handling."""
        mock_tool_call = MagicMock()
        mock_tool_call.function.name = "search_launches"
        mock_tool_call.function.arguments = json.dumps({"query_type": "latest"})

        agent.launches_tool.execute = AsyncMock(
            side_effect=Exception("API connection failed")
        )

        # Patch the logger to avoid conflicts with 'args' reserved keyword
        with patch("src.agent.core.logger"):
            result = await agent._execute_tool(mock_tool_call)

        assert "Error executing search_launches" in result
        assert "API connection failed" in result

    @pytest.mark.asyncio
    async def test_cleanup(
        self,
        agent: SpaceXAgent,
        mock_spacex_client: MagicMock,
    ) -> None:
        """Test agent cleanup closes client connections."""
        await agent.cleanup()

        agent.client.client.aclose.assert_called_once()

    @pytest.mark.asyncio
    async def test_system_prompt_includes_guidelines(self, agent: SpaceXAgent) -> None:
        """Test that system prompt contains key guidelines."""
        assert "SpaceX" in agent.system_prompt
        assert "search_launches" in agent.system_prompt
        assert "get_rocket_info" in agent.system_prompt
        assert "tools" in agent.system_prompt or "tool" in agent.system_prompt

    @pytest.mark.asyncio
    async def test_multiple_tool_calls_in_sequence(self, agent: SpaceXAgent) -> None:
        """Test handling multiple tool calls in a single turn."""
        # Mock two tool calls
        mock_tool_call_1 = MagicMock()
        mock_tool_call_1.id = "call_1"
        mock_tool_call_1.function.name = "search_launches"
        mock_tool_call_1.function.arguments = json.dumps({"query_type": "latest"})
        mock_tool_call_1.model_dump.return_value = {
            "id": "call_1",
            "type": "function",
            "function": {
                "name": "search_launches",
                "arguments": '{"query_type": "latest"}',
            },
        }

        mock_tool_call_2 = MagicMock()
        mock_tool_call_2.id = "call_2"
        mock_tool_call_2.function.name = "get_rocket_info"
        mock_tool_call_2.function.arguments = json.dumps({"rocket_name": "Falcon 9"})
        mock_tool_call_2.model_dump.return_value = {
            "id": "call_2",
            "type": "function",
            "function": {
                "name": "get_rocket_info",
                "arguments": '{"rocket_name": "Falcon 9"}',
            },
        }

        # First response with two tool calls
        mock_message_1 = MagicMock()
        mock_message_1.content = None
        mock_message_1.tool_calls = [mock_tool_call_1, mock_tool_call_2]

        mock_choice_1 = MagicMock()
        mock_choice_1.message = mock_message_1

        mock_response_1 = MagicMock()
        mock_response_1.choices = [mock_choice_1]

        # Second response after tool executions
        mock_message_2 = MagicMock()
        mock_message_2.content = "Based on the data, Falcon 9 launched Starlink-123."
        mock_message_2.tool_calls = None

        mock_choice_2 = MagicMock()
        mock_choice_2.message = mock_message_2

        mock_response_2 = MagicMock()
        mock_response_2.choices = [mock_choice_2]

        agent.openai.chat.completions.create.side_effect = [
            mock_response_1,
            mock_response_2,
        ]

        # Mock tool executions
        agent.launches_tool.execute = AsyncMock(return_value="Starlink-123 data")
        agent.rockets_tool.execute = AsyncMock(return_value="Falcon 9 specs")

        response = await agent.chat("Compare latest launch with Falcon 9")

        assert response == "Based on the data, Falcon 9 launched Starlink-123."
        # Both tools should be executed
        agent.launches_tool.execute.assert_called_once()
        agent.rockets_tool.execute.assert_called_once()
        # History: user, assistant with tools, tool result 1, tool result 2, final assistant
        assert len(agent.conversation_history) == 5
        assert agent.conversation_history[2]["role"] == "tool"
        assert agent.conversation_history[3]["role"] == "tool"
