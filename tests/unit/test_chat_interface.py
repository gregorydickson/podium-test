"""Unit tests for the chat interface."""

import pytest
from src.cli.chat import ChatInterface


class TestChatInterface:
    """Test cases for ChatInterface."""

    def test_init(self) -> None:
        """Test ChatInterface initialization."""
        interface = ChatInterface()
        assert interface.history == []
        assert interface.console is not None

    def test_add_to_history(self) -> None:
        """Test adding messages to history."""
        interface = ChatInterface()
        interface.add_to_history("user", "Hello")
        interface.add_to_history("assistant", "Hi there!")

        assert len(interface.history) == 2
        assert interface.history[0] == {"role": "user", "content": "Hello"}
        assert interface.history[1] == {"role": "assistant", "content": "Hi there!"}

    def test_handle_command_help(self) -> None:
        """Test /help command."""
        interface = ChatInterface()
        result = interface.handle_command("/help")
        assert result is True

    def test_handle_command_history(self) -> None:
        """Test /history command."""
        interface = ChatInterface()
        result = interface.handle_command("/history")
        assert result is True

    def test_handle_command_clear(self) -> None:
        """Test /clear command."""
        interface = ChatInterface()
        interface.add_to_history("user", "test")
        interface.add_to_history("assistant", "response")

        result = interface.handle_command("/clear")
        assert result is True
        assert len(interface.history) == 0

    def test_handle_command_unknown(self) -> None:
        """Test unknown command."""
        interface = ChatInterface()
        result = interface.handle_command("/unknown")
        assert result is False

    def test_display_methods_dont_crash(self) -> None:
        """Test that display methods can be called without errors."""
        interface = ChatInterface()

        # These should not raise exceptions
        interface.display_welcome()
        interface.display_assistant_message("Test message")
        interface.display_error("Test error")
        interface.display_tool_call("test_tool", {"param": "value"})
        interface.display_history()
