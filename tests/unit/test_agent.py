"""Comprehensive unit tests for the SpaceX agent core."""

import json
from typing import Any
from unittest.mock import AsyncMock, MagicMock, Mock, patch

import pytest

from src.agent.core import SpaceXAgent


class TestAgentInitialization:
    """Test agent initialization and setup."""

    def test_agent_creation(self) -> None:
        """Test agent can be created."""
        with patch("src.agent.core.AsyncOpenAI"):
            agent = SpaceXAgent()
            assert agent is not None
            assert agent.conversation_history == []
            assert agent.system_prompt is not None

    def test_system_prompt_includes_guidelines(self) -> None:
        """Test system prompt contains key guidelines."""
        with patch("src.agent.core.AsyncOpenAI"):
            agent = SpaceXAgent()
            prompt = agent.system_prompt

            assert "SpaceX" in prompt
            assert "search_launches" in prompt
            assert "get_rocket_info" in prompt
            assert "tools" in prompt.lower()

    @pytest.mark.asyncio
    async def test_initialize_warms_caches(self) -> None:
        """Test initialize calls warm_cache on tools."""
        with patch("src.agent.core.AsyncOpenAI"):
            agent = SpaceXAgent()

            # Mock the warm_cache methods
            agent.launches_tool.warm_cache = AsyncMock()
            agent.rockets_tool.warm_cache = AsyncMock()

            await agent.initialize()

            agent.launches_tool.warm_cache.assert_called_once()
            agent.rockets_tool.warm_cache.assert_called_once()


class TestConversationHistory:
    """Test conversation history management."""

    @pytest.mark.asyncio
    async def test_user_message_added_to_history(self) -> None:
        """Test user message is added to conversation history."""
        with patch("src.agent.core.AsyncOpenAI") as mock_openai_class:
            # Mock OpenAI response
            mock_message = MagicMock()
            mock_message.tool_calls = None
            mock_message.content = "Response"

            mock_choice = MagicMock()
            mock_choice.message = mock_message

            mock_response = MagicMock()
            mock_response.choices = [mock_choice]

            mock_client = AsyncMock()
            mock_client.chat.completions.create = AsyncMock(return_value=mock_response)
            mock_openai_class.return_value = mock_client

            agent = SpaceXAgent()
            await agent.chat("Hello")

            # Check user message in history
            user_messages = [m for m in agent.conversation_history if m["role"] == "user"]
            assert len(user_messages) == 1
            assert user_messages[0]["content"] == "Hello"

    @pytest.mark.asyncio
    async def test_assistant_message_added_to_history(self) -> None:
        """Test assistant response is added to conversation history."""
        with patch("src.agent.core.AsyncOpenAI") as mock_openai_class:
            # Mock OpenAI response
            mock_message = MagicMock()
            mock_message.tool_calls = None
            mock_message.content = "Test response"

            mock_choice = MagicMock()
            mock_choice.message = mock_message

            mock_response = MagicMock()
            mock_response.choices = [mock_choice]

            mock_client = AsyncMock()
            mock_client.chat.completions.create = AsyncMock(return_value=mock_response)
            mock_openai_class.return_value = mock_client

            agent = SpaceXAgent()
            response = await agent.chat("Hello")

            # Check assistant message in history
            assistant_messages = [m for m in agent.conversation_history if m["role"] == "assistant"]
            assert len(assistant_messages) == 1
            assert assistant_messages[0]["content"] == "Test response"
            assert response == "Test response"

    def test_trim_history_keeps_recent_messages(self) -> None:
        """Test history trimming keeps most recent messages based on tokens."""
        with patch("src.agent.core.AsyncOpenAI"):
            agent = SpaceXAgent()

            # Add messages with known content
            for i in range(10):
                agent.conversation_history.append(
                    {"role": "user", "content": f"Message {i}"}
                )

            # Trim to very small token limit (will remove oldest messages)
            agent._trim_history(max_tokens=100)

            # Should have removed some messages
            assert len(agent.conversation_history) < 10
            # Should keep most recent messages
            assert agent.conversation_history[-1]["content"] == "Message 9"

    def test_trim_history_no_op_when_under_limit(self) -> None:
        """Test trimming does nothing when under token limit."""
        with patch("src.agent.core.AsyncOpenAI"):
            agent = SpaceXAgent()

            # Add 5 short messages
            for i in range(5):
                agent.conversation_history.append(
                    {"role": "user", "content": f"Message {i}"}
                )

            original_length = len(agent.conversation_history)
            agent._trim_history(max_tokens=8000)

            # Should not trim anything
            assert len(agent.conversation_history) == original_length

    def test_trim_history_preserves_at_least_one_message(self) -> None:
        """Test trimming preserves at least one message even if over limit."""
        with patch("src.agent.core.AsyncOpenAI"):
            agent = SpaceXAgent()

            # Add one very long message
            long_content = "word " * 10000  # Very long message
            agent.conversation_history.append(
                {"role": "user", "content": long_content}
            )

            # Trim with tiny limit
            agent._trim_history(max_tokens=10)

            # Should keep at least one message
            assert len(agent.conversation_history) == 1

    def test_count_tokens_basic(self) -> None:
        """Test token counting for basic messages."""
        with patch("src.agent.core.AsyncOpenAI"):
            agent = SpaceXAgent()

            messages = [
                {"role": "user", "content": "Hello"},
                {"role": "assistant", "content": "Hi there!"},
            ]

            token_count = agent._count_tokens(messages)

            # Should return a positive integer
            assert isinstance(token_count, int)
            assert token_count > 0

    def test_count_tokens_with_tool_calls(self) -> None:
        """Test token counting includes tool calls."""
        with patch("src.agent.core.AsyncOpenAI"):
            agent = SpaceXAgent()

            messages = [
                {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [
                        {
                            "id": "call_123",
                            "function": {
                                "name": "search_launches",
                                "arguments": '{"query_type": "latest"}',
                            },
                        }
                    ],
                }
            ]

            token_count = agent._count_tokens(messages)

            # Should count tokens from tool calls
            assert isinstance(token_count, int)
            assert token_count > 0

    def test_trim_history_removes_oldest_first(self) -> None:
        """Test that trimming removes oldest messages first."""
        with patch("src.agent.core.AsyncOpenAI"):
            agent = SpaceXAgent()

            # Add messages with identifiable content
            for i in range(20):
                agent.conversation_history.append(
                    {"role": "user", "content": f"This is message number {i} with some extra text to increase token count"}
                )

            # Trim to medium limit
            agent._trim_history(max_tokens=500)

            # Should have removed some messages
            assert len(agent.conversation_history) < 20

            # First remaining message should not be message 0
            first_remaining = agent.conversation_history[0]["content"]
            assert "message number 0" not in first_remaining

            # Last message should still be message 19
            assert "message number 19" in agent.conversation_history[-1]["content"]


class TestToolRouting:
    """Test tool execution routing."""

    @pytest.mark.asyncio
    async def test_execute_tool_launches(self) -> None:
        """Test routing to launches tool."""
        with patch("src.agent.core.AsyncOpenAI"):
            agent = SpaceXAgent()
            agent.launches_tool.execute = AsyncMock(return_value="Launch result")

            # Mock tool call
            mock_tool_call = MagicMock()
            mock_tool_call.function.name = "search_launches"
            mock_tool_call.function.arguments = json.dumps({"query_type": "latest"})

            result = await agent._execute_tool(mock_tool_call)

            assert result == "Launch result"
            agent.launches_tool.execute.assert_called_once_with(query_type="latest")

    @pytest.mark.asyncio
    async def test_execute_tool_rockets(self) -> None:
        """Test routing to rockets tool."""
        with patch("src.agent.core.AsyncOpenAI"):
            agent = SpaceXAgent()
            agent.rockets_tool.execute = AsyncMock(return_value="Rocket result")

            # Mock tool call
            mock_tool_call = MagicMock()
            mock_tool_call.function.name = "get_rocket_info"
            mock_tool_call.function.arguments = json.dumps(
                {"query_type": "single", "rocket_name": "Falcon 9"}
            )

            result = await agent._execute_tool(mock_tool_call)

            assert result == "Rocket result"
            agent.rockets_tool.execute.assert_called_once_with(
                query_type="single", rocket_name="Falcon 9"
            )

    @pytest.mark.asyncio
    async def test_execute_tool_unknown(self) -> None:
        """Test handling of unknown tool."""
        with patch("src.agent.core.AsyncOpenAI"):
            agent = SpaceXAgent()

            # Mock tool call
            mock_tool_call = MagicMock()
            mock_tool_call.function.name = "unknown_tool"
            mock_tool_call.function.arguments = json.dumps({})

            result = await agent._execute_tool(mock_tool_call)

            assert "Unknown tool" in result
            assert "unknown_tool" in result

    @pytest.mark.asyncio
    async def test_execute_tool_error_handling(self) -> None:
        """Test error handling in tool execution."""
        with patch("src.agent.core.AsyncOpenAI"):
            agent = SpaceXAgent()
            agent.launches_tool.execute = AsyncMock(
                side_effect=Exception("API error")
            )

            # Mock tool call
            mock_tool_call = MagicMock()
            mock_tool_call.function.name = "search_launches"
            mock_tool_call.function.arguments = json.dumps({"query_type": "latest"})

            result = await agent._execute_tool(mock_tool_call)

            assert "Error executing" in result
            assert "API error" in result


class TestToolCallHandling:
    """Test tool call integration in chat loop."""

    @pytest.mark.asyncio
    async def test_chat_with_single_tool_call(self) -> None:
        """Test chat handling a single tool call."""
        with patch("src.agent.core.AsyncOpenAI") as mock_openai_class:
            # First response: tool call
            mock_tool_call = MagicMock()
            mock_tool_call.id = "call_123"
            mock_tool_call.function.name = "search_launches"
            mock_tool_call.function.arguments = json.dumps({"query_type": "latest"})
            mock_tool_call.model_dump.return_value = {
                "id": "call_123",
                "function": {"name": "search_launches", "arguments": '{"query_type": "latest"}'},
            }

            mock_message_1 = MagicMock()
            mock_message_1.tool_calls = [mock_tool_call]
            mock_message_1.content = None

            mock_choice_1 = MagicMock()
            mock_choice_1.message = mock_message_1

            mock_response_1 = MagicMock()
            mock_response_1.choices = [mock_choice_1]

            # Second response: final answer
            mock_message_2 = MagicMock()
            mock_message_2.tool_calls = None
            mock_message_2.content = "The latest launch was Starlink."

            mock_choice_2 = MagicMock()
            mock_choice_2.message = mock_message_2

            mock_response_2 = MagicMock()
            mock_response_2.choices = [mock_choice_2]

            mock_client = AsyncMock()
            mock_client.chat.completions.create = AsyncMock(
                side_effect=[mock_response_1, mock_response_2]
            )
            mock_openai_class.return_value = mock_client

            agent = SpaceXAgent()
            agent.launches_tool.execute = AsyncMock(
                return_value="Latest launch: Starlink"
            )

            response = await agent.chat("What was the latest launch?")

            assert response == "The latest launch was Starlink."

            # Verify tool was called
            agent.launches_tool.execute.assert_called_once()

            # Verify conversation history
            tool_messages = [m for m in agent.conversation_history if m["role"] == "tool"]
            assert len(tool_messages) == 1
            assert tool_messages[0]["content"] == "Latest launch: Starlink"

    @pytest.mark.asyncio
    async def test_chat_with_tool_callback(self) -> None:
        """Test on_tool_call callback is invoked."""
        with patch("src.agent.core.AsyncOpenAI") as mock_openai_class:
            # First response: tool call
            mock_tool_call = MagicMock()
            mock_tool_call.id = "call_123"
            mock_tool_call.function.name = "search_launches"
            mock_tool_call.function.arguments = json.dumps({"query_type": "latest"})
            mock_tool_call.model_dump.return_value = {
                "id": "call_123",
                "function": {"name": "search_launches", "arguments": '{"query_type": "latest"}'},
            }

            mock_message_1 = MagicMock()
            mock_message_1.tool_calls = [mock_tool_call]
            mock_message_1.content = None

            mock_choice_1 = MagicMock()
            mock_choice_1.message = mock_message_1

            mock_response_1 = MagicMock()
            mock_response_1.choices = [mock_choice_1]

            # Second response: final answer
            mock_message_2 = MagicMock()
            mock_message_2.tool_calls = None
            mock_message_2.content = "Response"

            mock_choice_2 = MagicMock()
            mock_choice_2.message = mock_message_2

            mock_response_2 = MagicMock()
            mock_response_2.choices = [mock_choice_2]

            mock_client = AsyncMock()
            mock_client.chat.completions.create = AsyncMock(
                side_effect=[mock_response_1, mock_response_2]
            )
            mock_openai_class.return_value = mock_client

            agent = SpaceXAgent()
            agent.launches_tool.execute = AsyncMock(return_value="Result")

            # Set up callback
            called_tools = []

            def on_tool_call(name: str, args: str) -> None:
                called_tools.append((name, args))

            await agent.chat("Test", on_tool_call=on_tool_call)

            # Verify callback was called
            assert len(called_tools) == 1
            assert called_tools[0][0] == "search_launches"
            assert "latest" in called_tools[0][1]

    @pytest.mark.asyncio
    async def test_chat_with_multiple_tool_calls(self) -> None:
        """Test chat handling multiple tool calls in sequence."""
        with patch("src.agent.core.AsyncOpenAI") as mock_openai_class:
            # First response: first tool call
            mock_tool_call_1 = MagicMock()
            mock_tool_call_1.id = "call_1"
            mock_tool_call_1.function.name = "search_launches"
            mock_tool_call_1.function.arguments = json.dumps({"query_type": "latest"})
            mock_tool_call_1.model_dump.return_value = {
                "id": "call_1",
                "function": {"name": "search_launches", "arguments": '{"query_type": "latest"}'},
            }

            mock_message_1 = MagicMock()
            mock_message_1.tool_calls = [mock_tool_call_1]
            mock_message_1.content = None

            mock_choice_1 = MagicMock()
            mock_choice_1.message = mock_message_1

            mock_response_1 = MagicMock()
            mock_response_1.choices = [mock_choice_1]

            # Second response: second tool call
            mock_tool_call_2 = MagicMock()
            mock_tool_call_2.id = "call_2"
            mock_tool_call_2.function.name = "get_rocket_info"
            mock_tool_call_2.function.arguments = json.dumps(
                {"query_type": "single", "rocket_name": "Falcon 9"}
            )
            mock_tool_call_2.model_dump.return_value = {
                "id": "call_2",
                "function": {
                    "name": "get_rocket_info",
                    "arguments": '{"query_type": "single", "rocket_name": "Falcon 9"}',
                },
            }

            mock_message_2 = MagicMock()
            mock_message_2.tool_calls = [mock_tool_call_2]
            mock_message_2.content = None

            mock_choice_2 = MagicMock()
            mock_choice_2.message = mock_message_2

            mock_response_2 = MagicMock()
            mock_response_2.choices = [mock_choice_2]

            # Third response: final answer
            mock_message_3 = MagicMock()
            mock_message_3.tool_calls = None
            mock_message_3.content = "Final response"

            mock_choice_3 = MagicMock()
            mock_choice_3.message = mock_message_3

            mock_response_3 = MagicMock()
            mock_response_3.choices = [mock_choice_3]

            mock_client = AsyncMock()
            mock_client.chat.completions.create = AsyncMock(
                side_effect=[mock_response_1, mock_response_2, mock_response_3]
            )
            mock_openai_class.return_value = mock_client

            agent = SpaceXAgent()
            agent.launches_tool.execute = AsyncMock(return_value="Launch result")
            agent.rockets_tool.execute = AsyncMock(return_value="Rocket result")

            response = await agent.chat("Tell me about the latest launch and the rocket")

            assert response == "Final response"

            # Verify both tools were called
            agent.launches_tool.execute.assert_called_once()
            agent.rockets_tool.execute.assert_called_once()

            # Verify conversation history has both tool calls
            tool_messages = [m for m in agent.conversation_history if m["role"] == "tool"]
            assert len(tool_messages) == 2


class TestCleanup:
    """Test resource cleanup."""

    @pytest.mark.asyncio
    async def test_cleanup_closes_client(self) -> None:
        """Test cleanup closes SpaceX client."""
        with patch("src.agent.core.AsyncOpenAI"):
            agent = SpaceXAgent()
            agent.client.client.aclose = AsyncMock()

            await agent.cleanup()

            agent.client.client.aclose.assert_called_once()


class TestParallelToolExecution:
    """Test parallel execution of multiple tool calls."""

    @pytest.mark.asyncio
    async def test_parallel_tool_execution(self) -> None:
        """Test that multiple tools are executed in parallel."""
        with patch("src.agent.core.AsyncOpenAI") as mock_openai_class:
            # First response: multiple tool calls in single response
            mock_tool_call_1 = MagicMock()
            mock_tool_call_1.id = "call_1"
            mock_tool_call_1.function.name = "search_launches"
            mock_tool_call_1.function.arguments = json.dumps({"query_type": "latest"})
            mock_tool_call_1.model_dump.return_value = {
                "id": "call_1",
                "function": {"name": "search_launches", "arguments": '{"query_type": "latest"}'},
            }

            mock_tool_call_2 = MagicMock()
            mock_tool_call_2.id = "call_2"
            mock_tool_call_2.function.name = "get_rocket_info"
            mock_tool_call_2.function.arguments = json.dumps(
                {"query_type": "single", "rocket_name": "Falcon 9"}
            )
            mock_tool_call_2.model_dump.return_value = {
                "id": "call_2",
                "function": {
                    "name": "get_rocket_info",
                    "arguments": '{"query_type": "single", "rocket_name": "Falcon 9"}',
                },
            }

            mock_message_1 = MagicMock()
            mock_message_1.tool_calls = [mock_tool_call_1, mock_tool_call_2]
            mock_message_1.content = None

            mock_choice_1 = MagicMock()
            mock_choice_1.message = mock_message_1

            mock_response_1 = MagicMock()
            mock_response_1.choices = [mock_choice_1]

            # Second response: final answer
            mock_message_2 = MagicMock()
            mock_message_2.tool_calls = None
            mock_message_2.content = "Final response"

            mock_choice_2 = MagicMock()
            mock_choice_2.message = mock_message_2

            mock_response_2 = MagicMock()
            mock_response_2.choices = [mock_choice_2]

            mock_client = AsyncMock()
            mock_client.chat.completions.create = AsyncMock(
                side_effect=[mock_response_1, mock_response_2]
            )
            mock_openai_class.return_value = mock_client

            agent = SpaceXAgent()

            # Track execution timing to verify parallel execution
            execution_order = []

            async def mock_launches_execute(**kwargs: Any) -> str:
                execution_order.append("launches_start")
                # Simulate some work
                import asyncio
                await asyncio.sleep(0.01)
                execution_order.append("launches_end")
                return "Launch result"

            async def mock_rockets_execute(**kwargs: Any) -> str:
                execution_order.append("rockets_start")
                # Simulate some work
                import asyncio
                await asyncio.sleep(0.01)
                execution_order.append("rockets_end")
                return "Rocket result"

            agent.launches_tool.execute = mock_launches_execute
            agent.rockets_tool.execute = mock_rockets_execute

            response = await agent.chat("Tell me about the latest launch and Falcon 9")

            assert response == "Final response"

            # In parallel execution, both should start before either ends
            # execution_order should be like: [start1, start2, end1, end2] or [start1, start2, end2, end1]
            # NOT [start1, end1, start2, end2] which would be sequential
            launches_start_idx = execution_order.index("launches_start")
            rockets_start_idx = execution_order.index("rockets_start")
            launches_end_idx = execution_order.index("launches_end")
            rockets_end_idx = execution_order.index("rockets_end")

            # Both should start before either ends (parallel execution)
            assert launches_start_idx < launches_end_idx
            assert rockets_start_idx < rockets_end_idx
            # Both starts should happen before both ends
            assert max(launches_start_idx, rockets_start_idx) < min(launches_end_idx, rockets_end_idx)

    @pytest.mark.asyncio
    async def test_parallel_tool_execution_with_error(self) -> None:
        """Test that one tool failure doesn't prevent other tools from executing."""
        with patch("src.agent.core.AsyncOpenAI") as mock_openai_class:
            # First response: multiple tool calls
            mock_tool_call_1 = MagicMock()
            mock_tool_call_1.id = "call_1"
            mock_tool_call_1.function.name = "search_launches"
            mock_tool_call_1.function.arguments = json.dumps({"query_type": "latest"})
            mock_tool_call_1.model_dump.return_value = {
                "id": "call_1",
                "function": {"name": "search_launches", "arguments": '{"query_type": "latest"}'},
            }

            mock_tool_call_2 = MagicMock()
            mock_tool_call_2.id = "call_2"
            mock_tool_call_2.function.name = "get_rocket_info"
            mock_tool_call_2.function.arguments = json.dumps(
                {"query_type": "single", "rocket_name": "Falcon 9"}
            )
            mock_tool_call_2.model_dump.return_value = {
                "id": "call_2",
                "function": {
                    "name": "get_rocket_info",
                    "arguments": '{"query_type": "single", "rocket_name": "Falcon 9"}',
                },
            }

            mock_message_1 = MagicMock()
            mock_message_1.tool_calls = [mock_tool_call_1, mock_tool_call_2]
            mock_message_1.content = None

            mock_choice_1 = MagicMock()
            mock_choice_1.message = mock_message_1

            mock_response_1 = MagicMock()
            mock_response_1.choices = [mock_choice_1]

            # Second response: final answer
            mock_message_2 = MagicMock()
            mock_message_2.tool_calls = None
            mock_message_2.content = "Final response with partial data"

            mock_choice_2 = MagicMock()
            mock_choice_2.message = mock_message_2

            mock_response_2 = MagicMock()
            mock_response_2.choices = [mock_choice_2]

            mock_client = AsyncMock()
            mock_client.chat.completions.create = AsyncMock(
                side_effect=[mock_response_1, mock_response_2]
            )
            mock_openai_class.return_value = mock_client

            agent = SpaceXAgent()
            # First tool fails, second succeeds
            agent.launches_tool.execute = AsyncMock(side_effect=Exception("API error"))
            agent.rockets_tool.execute = AsyncMock(return_value="Rocket result")

            response = await agent.chat("Test")

            assert response == "Final response with partial data"

            # Verify both tools were called
            agent.launches_tool.execute.assert_called_once()
            agent.rockets_tool.execute.assert_called_once()

            # Verify conversation history has both results (one error, one success)
            tool_messages = [m for m in agent.conversation_history if m["role"] == "tool"]
            assert len(tool_messages) == 2

            # Check that error message is present
            error_messages = [m for m in tool_messages if "Error executing" in m["content"]]
            assert len(error_messages) == 1
            assert "API error" in error_messages[0]["content"]

            # Check that successful result is present
            success_messages = [m for m in tool_messages if "Rocket result" in m["content"]]
            assert len(success_messages) == 1

    @pytest.mark.asyncio
    async def test_parallel_tool_execution_callback(self) -> None:
        """Test that callback is invoked for all tools in parallel execution."""
        with patch("src.agent.core.AsyncOpenAI") as mock_openai_class:
            # First response: multiple tool calls
            mock_tool_call_1 = MagicMock()
            mock_tool_call_1.id = "call_1"
            mock_tool_call_1.function.name = "search_launches"
            mock_tool_call_1.function.arguments = json.dumps({"query_type": "latest"})
            mock_tool_call_1.model_dump.return_value = {
                "id": "call_1",
                "function": {"name": "search_launches", "arguments": '{"query_type": "latest"}'},
            }

            mock_tool_call_2 = MagicMock()
            mock_tool_call_2.id = "call_2"
            mock_tool_call_2.function.name = "get_rocket_info"
            mock_tool_call_2.function.arguments = json.dumps(
                {"query_type": "single", "rocket_name": "Falcon 9"}
            )
            mock_tool_call_2.model_dump.return_value = {
                "id": "call_2",
                "function": {
                    "name": "get_rocket_info",
                    "arguments": '{"query_type": "single", "rocket_name": "Falcon 9"}',
                },
            }

            mock_message_1 = MagicMock()
            mock_message_1.tool_calls = [mock_tool_call_1, mock_tool_call_2]
            mock_message_1.content = None

            mock_choice_1 = MagicMock()
            mock_choice_1.message = mock_message_1

            mock_response_1 = MagicMock()
            mock_response_1.choices = [mock_choice_1]

            # Second response: final answer
            mock_message_2 = MagicMock()
            mock_message_2.tool_calls = None
            mock_message_2.content = "Final response"

            mock_choice_2 = MagicMock()
            mock_choice_2.message = mock_message_2

            mock_response_2 = MagicMock()
            mock_response_2.choices = [mock_choice_2]

            mock_client = AsyncMock()
            mock_client.chat.completions.create = AsyncMock(
                side_effect=[mock_response_1, mock_response_2]
            )
            mock_openai_class.return_value = mock_client

            agent = SpaceXAgent()
            agent.launches_tool.execute = AsyncMock(return_value="Launch result")
            agent.rockets_tool.execute = AsyncMock(return_value="Rocket result")

            # Set up callback
            called_tools = []

            def on_tool_call(name: str, args: str) -> None:
                called_tools.append((name, args))

            await agent.chat("Test", on_tool_call=on_tool_call)

            # Verify callback was called for both tools
            assert len(called_tools) == 2
            tool_names = [t[0] for t in called_tools]
            assert "search_launches" in tool_names
            assert "get_rocket_info" in tool_names


class TestEdgeCases:
    """Test edge cases and error scenarios."""

    @pytest.mark.asyncio
    async def test_chat_with_empty_message(self) -> None:
        """Test chat with empty user message."""
        with patch("src.agent.core.AsyncOpenAI") as mock_openai_class:
            mock_message = MagicMock()
            mock_message.tool_calls = None
            mock_message.content = "I need more information to help you."

            mock_choice = MagicMock()
            mock_choice.message = mock_message

            mock_response = MagicMock()
            mock_response.choices = [mock_choice]

            mock_client = AsyncMock()
            mock_client.chat.completions.create = AsyncMock(return_value=mock_response)
            mock_openai_class.return_value = mock_client

            agent = SpaceXAgent()
            response = await agent.chat("")

            assert response == "I need more information to help you."

    @pytest.mark.asyncio
    async def test_chat_with_none_content_in_response(self) -> None:
        """Test handling of None content in assistant response."""
        with patch("src.agent.core.AsyncOpenAI") as mock_openai_class:
            mock_message = MagicMock()
            mock_message.tool_calls = None
            mock_message.content = None

            mock_choice = MagicMock()
            mock_choice.message = mock_message

            mock_response = MagicMock()
            mock_response.choices = [mock_choice]

            mock_client = AsyncMock()
            mock_client.chat.completions.create = AsyncMock(return_value=mock_response)
            mock_openai_class.return_value = mock_client

            agent = SpaceXAgent()
            response = await agent.chat("Hello")

            # Should return empty string instead of None
            assert response == ""


class TestSelfCorrection:
    """Test self-correction behavior for empty tool results."""

    @pytest.mark.asyncio
    async def test_is_empty_result_detects_no_launches(self) -> None:
        """Test _is_empty_result detects 'no launches found'."""
        with patch("src.agent.core.AsyncOpenAI"):
            agent = SpaceXAgent()

            assert agent._is_empty_result("No launches found matching the criteria.") is True
            assert agent._is_empty_result("Found 5 launches:") is False

    @pytest.mark.asyncio
    async def test_is_empty_result_detects_no_rocket(self) -> None:
        """Test _is_empty_result detects 'rocket not found'."""
        with patch("src.agent.core.AsyncOpenAI"):
            agent = SpaceXAgent()

            assert agent._is_empty_result("Rocket 'Starship' not found.") is True
            assert agent._is_empty_result("Rocket: Falcon 9") is False

    @pytest.mark.asyncio
    async def test_is_empty_result_detects_launchpad_not_found(self) -> None:
        """Test _is_empty_result detects 'launchpad not found'."""
        with patch("src.agent.core.AsyncOpenAI"):
            agent = SpaceXAgent()

            assert agent._is_empty_result("Launchpad not found: Baikonur") is True
            assert agent._is_empty_result("Launch Site: Kennedy Space Center") is False

    @pytest.mark.asyncio
    async def test_is_empty_result_case_insensitive(self) -> None:
        """Test _is_empty_result is case insensitive."""
        with patch("src.agent.core.AsyncOpenAI"):
            agent = SpaceXAgent()

            assert agent._is_empty_result("NO LAUNCHES FOUND") is True
            assert agent._is_empty_result("Rocket NOT FOUND") is True

    @pytest.mark.asyncio
    async def test_empty_result_includes_retry_guidance(self) -> None:
        """Test that empty tool results include guidance for the LLM to retry."""
        with patch("src.agent.core.AsyncOpenAI") as mock_openai_class:
            # Mock tool call that returns empty result
            mock_tool_call = MagicMock()
            mock_tool_call.id = "call_123"
            mock_tool_call.function.name = "search_launches"
            mock_tool_call.function.arguments = json.dumps({"query_type": "by_rocket", "rocket_name": "InvalidRocket"})
            mock_tool_call.model_dump.return_value = {
                "id": "call_123",
                "function": {"name": "search_launches", "arguments": '{"query_type": "by_rocket", "rocket_name": "InvalidRocket"}'},
            }

            mock_message_1 = MagicMock()
            mock_message_1.tool_calls = [mock_tool_call]
            mock_message_1.content = None

            mock_choice_1 = MagicMock()
            mock_choice_1.message = mock_message_1

            mock_response_1 = MagicMock()
            mock_response_1.choices = [mock_choice_1]

            # Second response: final answer
            mock_message_2 = MagicMock()
            mock_message_2.tool_calls = None
            mock_message_2.content = "I couldn't find that rocket."

            mock_choice_2 = MagicMock()
            mock_choice_2.message = mock_message_2

            mock_response_2 = MagicMock()
            mock_response_2.choices = [mock_choice_2]

            mock_client = AsyncMock()
            mock_client.chat.completions.create = AsyncMock(
                side_effect=[mock_response_1, mock_response_2]
            )
            mock_openai_class.return_value = mock_client

            agent = SpaceXAgent()
            agent.launches_tool.execute = AsyncMock(
                return_value="Rocket not found: InvalidRocket"
            )

            await agent.chat("Find launches for InvalidRocket")

            # Verify tool result message includes retry guidance
            tool_messages = [m for m in agent.conversation_history if m["role"] == "tool"]
            assert len(tool_messages) == 1
            assert "Rocket not found" in tool_messages[0]["content"]
            assert "try a different search" in tool_messages[0]["content"].lower() or "alternative" in tool_messages[0]["content"].lower()

    @pytest.mark.asyncio
    async def test_system_prompt_includes_empty_result_guidance(self) -> None:
        """Test system prompt guides LLM on handling empty results."""
        with patch("src.agent.core.AsyncOpenAI"):
            agent = SpaceXAgent()
            prompt = agent.system_prompt

            # Check for guidance on handling empty results
            prompt_lower = prompt.lower()
            assert "empty" in prompt_lower or "no data" in prompt_lower or "no results" in prompt_lower
            assert "broaden" in prompt_lower or "alternative" in prompt_lower or "different" in prompt_lower


class TestModelRouting:
    """Test model routing based on query complexity."""

    def test_simple_query_classification(self) -> None:
        """Test simple queries are classified correctly."""
        with patch("src.agent.core.AsyncOpenAI"):
            agent = SpaceXAgent()

            # Simple factual queries
            assert agent._classify_complexity("When was the latest launch?") == "simple"
            assert agent._classify_complexity("List all rockets") == "simple"
            assert agent._classify_complexity("What is Falcon 9?") == "simple"
            assert agent._classify_complexity("Show me upcoming launches") == "simple"

    def test_complex_query_classification(self) -> None:
        """Test complex queries are classified correctly."""
        with patch("src.agent.core.AsyncOpenAI"):
            agent = SpaceXAgent()

            # Comparison queries
            assert agent._classify_complexity("Compare Falcon 9 and Falcon Heavy") == "complex"
            assert agent._classify_complexity("What's the difference between rockets?") == "complex"
            assert agent._classify_complexity("Falcon 9 vs Starship") == "complex"

            # Analysis/explanation queries
            assert agent._classify_complexity("Why did the mission fail?") == "complex"
            assert agent._classify_complexity("Explain the reusability of Falcon 9") == "complex"
            assert agent._classify_complexity("Analyze the success rate") == "complex"

            # Recommendation queries
            assert agent._classify_complexity("Which rocket is better for heavy payloads?") == "complex"
            assert agent._classify_complexity("What are the pros and cons?") == "complex"

    def test_multiple_questions_classified_as_complex(self) -> None:
        """Test queries with multiple questions are classified as complex."""
        with patch("src.agent.core.AsyncOpenAI"):
            agent = SpaceXAgent()

            # Multiple question marks
            assert agent._classify_complexity("When was it? Where?") == "complex"
            assert agent._classify_complexity("What rocket? When did it launch?") == "complex"

    def test_conjunction_queries_classified_as_complex(self) -> None:
        """Test queries with 'and' conjunction are classified as complex."""
        with patch("src.agent.core.AsyncOpenAI"):
            agent = SpaceXAgent()

            assert agent._classify_complexity("Tell me about Falcon 9 and its missions") == "complex"

    def test_select_model_returns_simple_model(self) -> None:
        """Test simple queries select the fast model."""
        with patch("src.agent.core.AsyncOpenAI"), \
             patch("src.agent.core.settings") as mock_settings:
            mock_settings.model_simple = "gpt-4o-mini"
            mock_settings.model_complex = "gpt-4o"

            agent = SpaceXAgent()
            model = agent._select_model("What is the latest launch?")

            assert model == "gpt-4o-mini"

    def test_select_model_returns_complex_model(self) -> None:
        """Test complex queries select the capable model."""
        with patch("src.agent.core.AsyncOpenAI"), \
             patch("src.agent.core.settings") as mock_settings:
            mock_settings.model_simple = "gpt-4o-mini"
            mock_settings.model_complex = "gpt-4o"

            agent = SpaceXAgent()
            model = agent._select_model("Compare Falcon 9 and Falcon Heavy")

            assert model == "gpt-4o"

    @pytest.mark.asyncio
    async def test_chat_uses_selected_model(self) -> None:
        """Test chat method uses the model selected by routing."""
        with patch("src.agent.core.AsyncOpenAI") as mock_openai_class:
            # Set up mock response
            mock_message = MagicMock()
            mock_message.tool_calls = None
            mock_message.content = "Here's the comparison..."

            mock_choice = MagicMock()
            mock_choice.message = mock_message

            mock_response = MagicMock()
            mock_response.choices = [mock_choice]
            mock_response.usage = MagicMock()
            mock_response.usage.prompt_tokens = 100
            mock_response.usage.completion_tokens = 50

            mock_client = AsyncMock()
            mock_client.chat.completions.create = AsyncMock(return_value=mock_response)
            mock_openai_class.return_value = mock_client

            with patch("src.agent.core.settings") as mock_settings:
                mock_settings.model_simple = "gpt-4o-mini"
                mock_settings.model_complex = "gpt-4o"
                mock_settings.cache_enabled = False  # Disable cache for this test

                agent = SpaceXAgent()

                # Complex query should use gpt-4o
                await agent.chat("Compare Falcon 9 and Falcon Heavy")

                # Verify the correct model was used
                call_kwargs = mock_client.chat.completions.create.call_args.kwargs
                assert call_kwargs["model"] == "gpt-4o"
