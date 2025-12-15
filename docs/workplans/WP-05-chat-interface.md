# WP-05: Chat Interface

## Metadata
- **Dependencies:** WP-01 (Project Setup)
- **Parallelizable With:** WP-03, WP-04
- **Estimated Complexity:** Low
- **Output:** Console-based chat interface with rich formatting

## Objective
Create a simple but polished console interface for chatting with the agent.

## Tasks

### 1. Console UI
- [x] Create `src/cli/chat.py` with Rich library:
  ```python
  from rich.console import Console
  from rich.panel import Panel
  from rich.markdown import Markdown
  from rich.prompt import Prompt

  class ChatInterface:
      def __init__(self):
          self.console = Console()
          self.history: list[dict] = []

      def display_welcome(self):
          self.console.print(Panel(
              "[bold]SpaceX AI Assistant[/bold]\n"
              "Ask me anything about SpaceX launches, rockets, and missions!\n"
              "Type 'quit' or 'exit' to end the conversation.",
              title="Welcome",
              border_style="blue"
          ))

      def get_user_input(self) -> str:
          return Prompt.ask("[bold cyan]You[/bold cyan]")

      def display_assistant_message(self, message: str):
          self.console.print()
          self.console.print("[bold green]Assistant[/bold green]")
          self.console.print(Markdown(message))
          self.console.print()

      def display_thinking(self):
          """Show thinking indicator while agent processes."""
          return self.console.status("[bold yellow]Thinking...[/bold yellow]")

      def display_tool_call(self, tool_name: str, params: dict):
          """Show when a tool is being called."""
          self.console.print(f"[dim]📡 Calling {tool_name}...[/dim]")

      def display_error(self, error: str):
          self.console.print(f"[bold red]Error:[/bold red] {error}")
  ```

### 2. Main Entry Point
- [x] Create `src/cli/main.py`:
  ```python
  import asyncio
  from src.cli.chat import ChatInterface
  from src.agent.core import SpaceXAgent

  async def main():
      interface = ChatInterface()
      agent = SpaceXAgent()

      await agent.initialize()
      interface.display_welcome()

      while True:
          user_input = interface.get_user_input()

          if user_input.lower() in ('quit', 'exit', 'bye'):
              interface.console.print("[dim]Goodbye![/dim]")
              break

          with interface.display_thinking():
              response = await agent.chat(
                  user_input,
                  on_tool_call=interface.display_tool_call
              )

          interface.display_assistant_message(response)

      await agent.cleanup()

  if __name__ == "__main__":
      asyncio.run(main())
  ```

### 3. Conversation History Display
- [x] Add ability to show conversation history:
  ```python
  def display_history(self):
      """Display conversation history."""
      for msg in self.history:
          role = msg["role"]
          content = msg["content"]
          if role == "user":
              self.console.print(f"[cyan]You:[/cyan] {content}")
          else:
              self.console.print(f"[green]Assistant:[/green] {content}")
  ```

### 4. Special Commands
- [x] Handle special commands:
  ```python
  COMMANDS = {
      "/help": "Show available commands",
      "/history": "Show conversation history",
      "/clear": "Clear conversation history",
      "/quit": "Exit the chat"
  }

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
  ```

### 5. Error Handling
- [x] Graceful handling of:
  - [x] Keyboard interrupt (Ctrl+C)
  - [x] API errors
  - [x] Network timeouts
  - [x] Empty input

## Acceptance Criteria
- [x] Chat interface launches and displays welcome message
- [x] User can type messages and see responses
- [x] Tool calls are displayed while processing
- [x] Thinking indicator shows during processing
- [x] Special commands work (/help, /quit, etc.)
- [x] Ctrl+C exits gracefully

## Files to Create
- `src/cli/__init__.py`
- `src/cli/chat.py`
- `src/cli/main.py`

## Run Command
```bash
python -m src.cli.main
# OR
python src/cli/main.py
```
