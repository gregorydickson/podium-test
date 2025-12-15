"""Main entry point for the chat interface."""

import asyncio
import sys
from typing import NoReturn

from src.agent.core import SpaceXAgent
from src.cli.chat import ChatInterface
from src.logging_config import get_logger, setup_logging

logger = get_logger(__name__)


async def _process_user_input(
    user_input: str,
    agent: SpaceXAgent,
    interface: ChatInterface,
) -> bool:
    """Process a single user input.

    Args:
        user_input: Raw user input string
        agent: SpaceX agent instance
        interface: Chat interface

    Returns:
        True if should exit, False to continue
    """
    # Handle empty input
    if not user_input.strip():
        return False

    # Handle quit commands
    if user_input.lower() in ("quit", "exit", "bye"):
        logger.info("User exited chat session")
        interface.console.print("[dim]Goodbye![/dim]")
        return True

    # Handle special commands
    if user_input.startswith("/"):
        if interface.handle_command(user_input):
            return False
        if user_input == "/quit":
            interface.console.print("[dim]Goodbye![/dim]")
            return True

    # Add user message to history
    interface.add_to_history("user", user_input)

    # Process with agent using streaming
    try:
        # Stream response tokens in real-time
        response = await interface.display_streaming_response(
            agent.chat_stream(user_input, on_tool_call=interface.display_tool_call)
        )

        # Add assistant response to history
        interface.add_to_history("assistant", response)

    except asyncio.TimeoutError:
        logger.warning("User query timed out")
        interface.display_error(
            "Request timed out. Please try again with a simpler question."
        )
    except Exception as e:
        logger.error("Failed to get response", extra={"error": str(e)})
        interface.display_error(f"Failed to get response: {str(e)}")

    return False


async def _run_chat_loop(agent: SpaceXAgent, interface: ChatInterface) -> None:
    """Run the main chat loop until user exits.

    Args:
        agent: Initialized SpaceX agent
        interface: Chat interface for I/O
    """
    while True:
        try:
            user_input = interface.get_user_input()
            should_exit = await _process_user_input(user_input, agent, interface)
            if should_exit:
                break

        except KeyboardInterrupt:
            # Handle Ctrl+C gracefully within the loop
            interface.console.print("\n[dim]Use 'quit' or 'exit' to end.[/dim]")
            continue
        except EOFError:
            # Handle Ctrl+D
            interface.console.print("\n[dim]Goodbye![/dim]")
            break


async def main() -> None:
    """Run the chat interface."""
    setup_logging()
    logger.info("Starting SpaceX chat interface")

    interface = ChatInterface()
    agent = SpaceXAgent()

    try:
        await agent.initialize()
        interface.display_welcome()
        await _run_chat_loop(agent, interface)

    except KeyboardInterrupt:
        # Handle Ctrl+C during initialization
        logger.info("Chat session interrupted by user")
        interface.console.print("\n[dim]Interrupted. Goodbye![/dim]")
        sys.exit(0)
    except Exception as e:
        logger.error("Fatal error in chat session", extra={"error": str(e)})
        interface.display_error(f"Fatal error: {str(e)}")
        sys.exit(1)
    finally:
        await agent.cleanup()
        logger.info("Chat session ended")


def run() -> NoReturn:
    """Entry point that can be called from command line."""
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nGoodbye!")
    sys.exit(0)


if __name__ == "__main__":
    run()
