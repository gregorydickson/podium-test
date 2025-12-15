"""Unit tests for streaming responses."""

import json
from typing import AsyncIterator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.agent.core import SpaceXAgent


class TestStreamingResponse:
    """Test cases for streaming chat responses."""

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

    @staticmethod
    async def create_mock_stream(tokens: list[str]) -> AsyncIterator[MagicMock]:
        """Create mock streaming response that yields tokens."""
        for token in tokens:
            mock_chunk = MagicMock()
            mock_delta = MagicMock()
            mock_delta.content = token
            mock_delta.tool_calls = None
            mock_chunk.choices = [MagicMock(delta=mock_delta)]
            yield mock_chunk

    @pytest.mark.asyncio
    async def test_stream_yields_tokens(self, agent: SpaceXAgent) -> None:
        """Test that chat_stream yields tokens as they arrive."""
        tokens = ["Hello", " there", "!", " How", " can", " I", " help", "?"]

        # Mock streaming response
        agent.openai.chat.completions.create.return_value = self.create_mock_stream(tokens)

        # Collect streamed tokens
        collected = []
        async for token in agent.chat_stream("Hello"):
            collected.append(token)

        # Verify all tokens yielded
        assert collected == tokens

        # Verify conversation history updated with complete response
        assert len(agent.conversation_history) == 2
        assert agent.conversation_history[0]["role"] == "user"
        assert agent.conversation_history[0]["content"] == "Hello"
        assert agent.conversation_history[1]["role"] == "assistant"
        assert agent.conversation_history[1]["content"] == "Hello there! How can I help?"

    @pytest.mark.asyncio
    async def test_stream_with_tool_calls(self, agent: SpaceXAgent) -> None:
        """Test that streaming handles tool calls correctly."""
        # Create tool call mock
        mock_tool_call = MagicMock()
        mock_tool_call.id = "call_123"
        mock_tool_call.function.name = "search_launches"
        mock_tool_call.function.arguments = ""
        mock_tool_call.index = 0

        # First stream: tool call chunks
        async def first_stream() -> AsyncIterator[MagicMock]:
            # Tool call comes in chunks
            mock_chunk_1 = MagicMock()
            mock_delta_1 = MagicMock()
            mock_delta_1.content = None
            # First chunk with tool call metadata
            tool_call_delta_1 = MagicMock()
            tool_call_delta_1.id = "call_123"
            tool_call_delta_1.type = "function"
            tool_call_delta_1.function = MagicMock()
            tool_call_delta_1.function.name = "search_launches"
            tool_call_delta_1.function.arguments = ""
            tool_call_delta_1.index = 0
            mock_delta_1.tool_calls = [tool_call_delta_1]
            mock_chunk_1.choices = [MagicMock(delta=mock_delta_1)]
            yield mock_chunk_1

            # Second chunk with arguments
            mock_chunk_2 = MagicMock()
            mock_delta_2 = MagicMock()
            mock_delta_2.content = None
            tool_call_delta_2 = MagicMock()
            tool_call_delta_2.id = None
            tool_call_delta_2.type = None
            tool_call_delta_2.function = MagicMock()
            tool_call_delta_2.function.name = None
            tool_call_delta_2.function.arguments = '{"query_type"'
            tool_call_delta_2.index = 0
            mock_delta_2.tool_calls = [tool_call_delta_2]
            mock_chunk_2.choices = [MagicMock(delta=mock_delta_2)]
            yield mock_chunk_2

            # Third chunk with rest of arguments
            mock_chunk_3 = MagicMock()
            mock_delta_3 = MagicMock()
            mock_delta_3.content = None
            tool_call_delta_3 = MagicMock()
            tool_call_delta_3.id = None
            tool_call_delta_3.type = None
            tool_call_delta_3.function = MagicMock()
            tool_call_delta_3.function.name = None
            tool_call_delta_3.function.arguments = ': "latest"}'
            tool_call_delta_3.index = 0
            mock_delta_3.tool_calls = [tool_call_delta_3]
            mock_chunk_3.choices = [MagicMock(delta=mock_delta_3)]
            yield mock_chunk_3

        # Second stream: response after tool execution
        async def second_stream() -> AsyncIterator[MagicMock]:
            for token in ["The", " latest", " launch", " was", " Starlink", "-", "123", "."]:
                mock_chunk = MagicMock()
                mock_delta = MagicMock()
                mock_delta.content = token
                mock_delta.tool_calls = None
                mock_chunk.choices = [MagicMock(delta=mock_delta)]
                yield mock_chunk

        # Mock tool execution
        agent.launches_tool.execute = AsyncMock(
            return_value="Mission: Starlink-123\nDate: 2024-12-14\nStatus: Successful"
        )

        # Set up the two streams
        agent.openai.chat.completions.create.side_effect = [
            first_stream(),
            second_stream(),
        ]

        # Collect streamed tokens
        collected = []
        async for token in agent.chat_stream("What was the latest launch?"):
            collected.append(token)

        # Should only yield tokens from second stream (after tool execution)
        assert collected == ["The", " latest", " launch", " was", " Starlink", "-", "123", "."]

        # Verify tool was executed
        agent.launches_tool.execute.assert_called_once_with(query_type="latest")

        # Verify conversation history
        # Should have: user, assistant with tool call, tool result, final assistant
        assert len(agent.conversation_history) == 4
        assert agent.conversation_history[0]["role"] == "user"
        assert agent.conversation_history[1]["role"] == "assistant"
        assert agent.conversation_history[1]["tool_calls"] is not None
        assert agent.conversation_history[2]["role"] == "tool"
        assert agent.conversation_history[3]["role"] == "assistant"
        assert agent.conversation_history[3]["content"] == "The latest launch was Starlink-123."

    @pytest.mark.asyncio
    async def test_stream_stores_complete_history(self, agent: SpaceXAgent) -> None:
        """Test that complete response is stored in history after streaming."""
        tokens = ["First", " message", "."]

        # First stream
        agent.openai.chat.completions.create.return_value = self.create_mock_stream(tokens)

        # Stream first message
        collected = []
        async for token in agent.chat_stream("Question 1"):
            collected.append(token)

        assert len(agent.conversation_history) == 2
        assert agent.conversation_history[1]["content"] == "First message."

        # Second stream
        tokens2 = ["Second", " response", "."]
        agent.openai.chat.completions.create.return_value = self.create_mock_stream(tokens2)

        collected2 = []
        async for token in agent.chat_stream("Question 2"):
            collected2.append(token)

        # History should have both exchanges
        assert len(agent.conversation_history) == 4
        assert agent.conversation_history[0]["content"] == "Question 1"
        assert agent.conversation_history[1]["content"] == "First message."
        assert agent.conversation_history[2]["content"] == "Question 2"
        assert agent.conversation_history[3]["content"] == "Second response."

    @pytest.mark.asyncio
    async def test_stream_error_handling(self, agent: SpaceXAgent) -> None:
        """Test that errors during streaming are handled gracefully."""
        # Mock a stream that raises an error mid-stream
        async def failing_stream() -> AsyncIterator[MagicMock]:
            # Yield a couple tokens first
            for token in ["Hello", " there"]:
                mock_chunk = MagicMock()
                mock_delta = MagicMock()
                mock_delta.content = token
                mock_delta.tool_calls = None
                mock_chunk.choices = [MagicMock(delta=mock_delta)]
                yield mock_chunk

            # Then raise an error
            raise Exception("API connection lost")

        agent.openai.chat.completions.create.return_value = failing_stream()

        # Stream should raise the error
        with pytest.raises(Exception, match="API connection lost"):
            collected = []
            async for token in agent.chat_stream("Hello"):
                collected.append(token)

    @pytest.mark.asyncio
    async def test_stream_with_callback(self, agent: SpaceXAgent) -> None:
        """Test that on_tool_call callback is invoked during streaming."""
        # Create tool call chunks
        async def tool_stream() -> AsyncIterator[MagicMock]:
            mock_chunk = MagicMock()
            mock_delta = MagicMock()
            mock_delta.content = None
            tool_call_delta = MagicMock()
            tool_call_delta.id = "call_456"
            tool_call_delta.type = "function"
            tool_call_delta.function = MagicMock()
            tool_call_delta.function.name = "get_rocket_info"
            tool_call_delta.function.arguments = '{"rocket_name": "Falcon 9"}'
            tool_call_delta.index = 0
            mock_delta.tool_calls = [tool_call_delta]
            mock_chunk.choices = [MagicMock(delta=mock_delta)]
            yield mock_chunk

        # Response stream after tool
        async def response_stream() -> AsyncIterator[MagicMock]:
            for token in ["Falcon", " 9", " specs"]:
                mock_chunk = MagicMock()
                mock_delta = MagicMock()
                mock_delta.content = token
                mock_delta.tool_calls = None
                mock_chunk.choices = [MagicMock(delta=mock_delta)]
                yield mock_chunk

        agent.rockets_tool.execute = AsyncMock(return_value="Falcon 9: Two-stage rocket")
        agent.openai.chat.completions.create.side_effect = [
            tool_stream(),
            response_stream(),
        ]

        # Track callback
        called = []

        def on_tool_call(tool_name: str, params: str) -> None:
            called.append((tool_name, params))

        collected = []
        async for token in agent.chat_stream("Tell me about Falcon 9", on_tool_call=on_tool_call):
            collected.append(token)

        # Verify callback was invoked
        assert len(called) == 1
        assert called[0][0] == "get_rocket_info"
        assert "Falcon 9" in called[0][1]

    @pytest.mark.asyncio
    async def test_stream_empty_response(self, agent: SpaceXAgent) -> None:
        """Test streaming with empty/no content."""
        # Mock empty stream
        async def empty_stream() -> AsyncIterator[MagicMock]:
            mock_chunk = MagicMock()
            mock_delta = MagicMock()
            mock_delta.content = None
            mock_delta.tool_calls = None
            mock_chunk.choices = [MagicMock(delta=mock_delta)]
            yield mock_chunk

        agent.openai.chat.completions.create.return_value = empty_stream()

        collected = []
        async for token in agent.chat_stream("Hello"):
            collected.append(token)

        # Should yield nothing but still update history
        assert collected == []
        assert len(agent.conversation_history) == 2
        assert agent.conversation_history[1]["content"] == ""
