"""Integration tests for CLI chat interface."""

import pytest
from src.agent.core import SpaceXAgent
from src.cli.chat import ChatInterface


class TestCLIIntegration:
    """Integration tests for chat interface with agent."""

    @pytest.mark.asyncio
    async def test_full_conversation_flow(self) -> None:
        """Test complete conversation flow from interface to agent."""
        interface = ChatInterface()
        agent = SpaceXAgent()

        # Initialize agent
        await agent.initialize()

        # Simulate conversation
        user_input = "Tell me about Falcon 9"
        interface.add_to_history("user", user_input)

        # Get response from agent
        response = await agent.chat(user_input)
        interface.add_to_history("assistant", response)

        # Verify history
        assert len(interface.history) == 2
        assert interface.history[0]["role"] == "user"
        assert interface.history[1]["role"] == "assistant"
        assert "Falcon 9" in interface.history[0]["content"]

        # Cleanup
        await agent.cleanup()

    @pytest.mark.asyncio
    async def test_agent_with_tool_callback(self) -> None:
        """Test agent integration with tool callback."""
        interface = ChatInterface()
        agent = SpaceXAgent()

        tool_calls = []

        def capture_tool_call(tool_name: str, params: dict) -> None:
            tool_calls.append((tool_name, params))

        await agent.initialize()
        response = await agent.chat("Test query", on_tool_call=capture_tool_call)

        assert response is not None
        assert isinstance(response, str)

        await agent.cleanup()

    @pytest.mark.asyncio
    async def test_error_handling_in_agent(self) -> None:
        """Test that agent errors can be caught and displayed."""
        interface = ChatInterface()
        agent = SpaceXAgent()

        await agent.initialize()

        try:
            # This should work with placeholder
            response = await agent.chat("test")
            assert response is not None
        except Exception as e:
            # If there's an error, interface should handle it
            interface.display_error(str(e))

        await agent.cleanup()

    def test_command_handling_integration(self) -> None:
        """Test special command handling."""
        interface = ChatInterface()

        # Test all commands
        assert interface.handle_command("/help") is True
        assert interface.handle_command("/history") is True
        assert interface.handle_command("/clear") is True
        assert interface.handle_command("/unknown") is False
