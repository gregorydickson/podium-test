"""Console-based chat interface using Rich library."""

from typing import Any, AsyncIterator

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.prompt import Prompt


COMMANDS = {
    "/help": "Show available commands",
    "/history": "Show conversation history",
    "/clear": "Clear conversation history",
    "/quit": "Exit the chat",
}


class ChatInterface:
    """Rich-based console interface for chatting with the agent."""

    def __init__(self) -> None:
        """Initialize the chat interface."""
        self.console = Console()
        self.history: list[dict[str, str]] = []

    def display_welcome(self) -> None:
        """Display welcome message."""
        self.console.print(
            Panel(
                "[bold]SpaceX AI Assistant[/bold]\n"
                "Ask me anything about SpaceX launches, rockets, and missions!\n"
                "Type 'quit' or 'exit' to end the conversation.",
                title="Welcome",
                border_style="blue",
            )
        )

    def get_user_input(self) -> str:
        """Get user input from the console."""
        return Prompt.ask("[bold cyan]You[/bold cyan]")

    def display_assistant_message(self, message: str) -> None:
        """Display assistant's message with markdown formatting."""
        self.console.print()
        self.console.print("[bold green]Assistant[/bold green]")
        self.console.print(Markdown(message))
        self.console.print()

    async def display_streaming_response(self, token_stream: AsyncIterator[str]) -> str:
        """Display streaming response with real-time output.

        Args:
            token_stream: Async iterator of response tokens

        Returns:
            Complete response text
        """
        self.console.print()
        self.console.print("[bold green]Assistant[/bold green]")

        full_response = []
        async for token in token_stream:
            self.console.print(token, end="")
            full_response.append(token)

        self.console.print()  # Newline at end
        self.console.print()

        return "".join(full_response)

    def display_thinking(self) -> Any:
        """Show thinking indicator while agent processes."""
        return self.console.status("[bold yellow]Thinking...[/bold yellow]")

    def display_tool_call(self, tool_name: str, params: dict[str, Any]) -> None:
        """Show when a tool is being called."""
        self.console.print(f"[dim]📡 Calling {tool_name}...[/dim]")

    def display_error(self, error: str) -> None:
        """Display error message."""
        self.console.print(f"[bold red]Error:[/bold red] {error}")

    def display_history(self) -> None:
        """Display conversation history."""
        if not self.history:
            self.console.print("[dim]No conversation history yet.[/dim]")
            return

        for msg in self.history:
            role = msg["role"]
            content = msg["content"]
            if role == "user":
                self.console.print(f"[cyan]You:[/cyan] {content}")
            else:
                self.console.print(f"[green]Assistant:[/green] {content}")

    def handle_command(self, command: str) -> bool:
        """Handle special commands. Returns True if handled."""
        if command == "/help":
            self._show_help()
            return True
        elif command == "/history":
            self.display_history()
            return True
        elif command == "/clear":
            self.history.clear()
            self.console.print("[dim]History cleared.[/dim]")
            return True
        return False

    def _show_help(self) -> None:
        """Show available commands."""
        help_text = "[bold]Available Commands:[/bold]\n"
        for cmd, desc in COMMANDS.items():
            help_text += f"  {cmd}: {desc}\n"
        self.console.print(Panel(help_text, title="Help", border_style="yellow"))

    def add_to_history(self, role: str, content: str) -> None:
        """Add a message to conversation history."""
        self.history.append({"role": role, "content": content})
