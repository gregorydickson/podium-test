# CLI Chat Interface

Console-based chat interface for the SpaceX AI Assistant using the Rich library.

## Features

- Rich formatted console output with colors and markdown
- Conversation history management
- Special commands for help, history viewing, and clearing
- Graceful error handling (Ctrl+C, timeouts, API errors)
- Tool call visibility during agent processing
- Thinking indicator while waiting for responses

## Usage

### Running the Chat Interface

```bash
# From project root
python -m src.cli.main

# Or directly
python src/cli/main.py
```

### Available Commands

- `/help` - Show available commands
- `/history` - Display conversation history
- `/clear` - Clear conversation history
- `/quit` - Exit the chat
- `quit`, `exit`, `bye` - Exit the chat

## Implementation Details

### Files

- `chat.py` - ChatInterface class with Rich-based UI components
- `main.py` - Main entry point with error handling and event loop
- `__init__.py` - Module exports

### Error Handling

The interface handles:
- **Keyboard Interrupt (Ctrl+C)**: Gracefully prompts user to use 'quit'
- **Empty Input**: Silently ignored
- **API Errors**: Displayed as formatted error messages
- **Network Timeouts**: User-friendly timeout message
- **EOF (Ctrl+D)**: Gracefully exits

### Integration Points

The interface expects the agent to implement:

```python
class SpaceXAgent:
    async def initialize() -> None: ...
    async def chat(
        user_input: str,
        on_tool_call: Optional[Callable[[str, dict], None]] = None
    ) -> str: ...
    async def cleanup() -> None: ...
```

## Development

### Running Tests

```bash
pytest tests/unit/test_chat_interface.py -v
pytest tests/unit/test_agent_core.py -v
```

### Type Checking

```bash
mypy src/cli/
```

### Code Formatting

```bash
black src/cli/
ruff check src/cli/
```
