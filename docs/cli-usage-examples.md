# CLI Usage Examples

This document provides examples of using the SpaceX AI Assistant chat interface.

## Starting the Chat Interface

```bash
# From project root
python -m src.cli.main

# Alternative method
python src/cli/main.py
```

## Example Conversation

```
╭─ Welcome ─────────────────────────────────────────────────╮
│ SpaceX AI Assistant                                        │
│ Ask me anything about SpaceX launches, rockets, and       │
│ missions!                                                  │
│ Type 'quit' or 'exit' to end the conversation.           │
╰────────────────────────────────────────────────────────────╯

You: What is the Falcon 9?

⠹ Thinking...

Assistant
The Falcon 9 is a reusable two-stage rocket designed and manufactured by
SpaceX...

You: /help

╭─ Help ────────────────────────────────────────────────────╮
│ Available Commands:                                        │
│   /help: Show available commands                          │
│   /history: Show conversation history                     │
│   /clear: Clear conversation history                      │
│   /quit: Exit the chat                                    │
╰────────────────────────────────────────────────────────────╯

You: /history

You: What is the Falcon 9?
Assistant: The Falcon 9 is a reusable two-stage rocket...

You: quit

Goodbye!
```

## Special Commands

### `/help`
Shows all available commands with descriptions.

### `/history`
Displays the entire conversation history for the current session.

### `/clear`
Clears the conversation history. The agent will start fresh without context from previous messages.

### `/quit`
Exits the chat interface. Alternatively, you can use `quit`, `exit`, or `bye`.

## Error Handling Examples

### Network Timeout
```
You: Tell me about all SpaceX launches

⠹ Thinking...

Error: Request timed out. Please try again with a simpler question.
```

### API Error
```
You: What happened to the last launch?

⠹ Thinking...

Error: Failed to get response: API rate limit exceeded
```

### Keyboard Interrupt (Ctrl+C)
```
You: Tell me about Starship
^C
Use 'quit' or 'exit' to end.

You: quit
Goodbye!
```

### Empty Input
```
You:

You: Actually, tell me about Dragon

⠹ Thinking...
```

## Tool Call Visibility

When the agent uses tools to fetch data, you'll see indicators:

```
You: When is the next launch?

⠹ Thinking...
📡 Calling get_upcoming_launches...
📡 Calling format_launch_info...

Assistant
The next SpaceX launch is scheduled for...
```

## Tips

1. **Be Specific**: Ask clear, specific questions for better responses
2. **Use History**: Type `/history` to review what you've asked before
3. **Clear Context**: Use `/clear` if you want to start a new topic without previous context
4. **Graceful Exit**: Always use `quit` or `exit` for clean shutdown (though Ctrl+C works too)

## Troubleshooting

### Chat won't start
```bash
# Make sure you're in the project root
cd /path/to/spacex-agent

# Check Python version (3.11+ required)
python --version

# Install dependencies
pip install -e .
```

### No responses from agent
The current implementation uses a placeholder agent that echoes your input. Once the full agent is implemented (WP-04), you'll get intelligent responses.

### Special commands not working
Make sure commands start with `/` and are typed exactly as shown (lowercase).

## Integration with Agent

The chat interface is designed to work with any agent that implements this interface:

```python
class SpaceXAgent:
    async def initialize(self) -> None: ...
    async def chat(
        self,
        user_input: str,
        on_tool_call: Optional[Callable[[str, dict], None]] = None
    ) -> str: ...
    async def cleanup(self) -> None: ...
```

Once the full LangGraph-based agent is implemented, the chat interface will automatically support:
- Multi-step reasoning
- Tool usage (API calls to SpaceX data)
- Context-aware conversations
- Streaming responses (future enhancement)
