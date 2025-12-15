# WP-06: Agent Core

## Metadata
- **Dependencies:** WP-03 (Launches Tool), WP-04 (Rockets Tool)
- **Parallelizable With:** None (critical path)
- **Estimated Complexity:** High
- **Output:** Conversational agent with tool usage and context management

## Objective
Build the core agent that orchestrates LLM calls, tool usage, and conversation context.

## Tasks

### 1. Agent Class Structure
- [x] Create `src/agent/core.py`:
  ```python
  from openai import AsyncOpenAI
  from typing import Callable, Optional
  from src.tools.launches import LaunchesTool, LAUNCHES_TOOL_SCHEMA
  from src.tools.rockets import RocketsTool, ROCKETS_TOOL_SCHEMA
  from src.tools.spacex_client import SpaceXClient
  from src.config import settings

  class SpaceXAgent:
      def __init__(self):
          self.openai = AsyncOpenAI(api_key=settings.openai_api_key)
          self.client = SpaceXClient()
          self.launches_tool = LaunchesTool(self.client)
          self.rockets_tool = RocketsTool(self.client)
          self.conversation_history: list[dict] = []
          self.system_prompt = self._build_system_prompt()

      async def initialize(self):
          """Warm caches and prepare agent."""
          await self.launches_tool.warm_cache()
          await self.rockets_tool.warm_cache()

      async def chat(
          self,
          user_message: str,
          on_tool_call: Optional[Callable] = None
      ) -> str:
          """Process user message and return response."""
          ...

      async def cleanup(self):
          """Clean up resources."""
          await self.client.client.aclose()
  ```

### 2. System Prompt Design
- [x] Create effective system prompt:
  ```python
  def _build_system_prompt(self) -> str:
      return """You are a helpful assistant that answers questions about SpaceX.

  You have access to live SpaceX data through tools. ALWAYS use your tools to get current, accurate information - never make up data.

  Guidelines:
  - Use search_launches for questions about launches, missions, dates, and outcomes
  - Use get_rocket_info for questions about rocket specifications and comparisons
  - If a question requires multiple pieces of information, make multiple tool calls
  - If the user's question is ambiguous, ask a clarifying question before proceeding
  - Always cite the data source (e.g., "According to the latest launch data...")
  - If no data is found, say so clearly rather than guessing
  - Keep responses concise but informative

  Current capabilities:
  - Launch history and upcoming launches
  - Mission details and outcomes
  - Rocket specifications and comparisons
  - Launch site information
  """
  ```

### 3. Conversation Loop
- [x] Implement the chat method with tool handling:
  ```python
  async def chat(self, user_message: str, on_tool_call=None) -> str:
      # Add user message to history
      self.conversation_history.append({
          "role": "user",
          "content": user_message
      })

      messages = [
          {"role": "system", "content": self.system_prompt},
          *self.conversation_history
      ]

      # Initial LLM call
      response = await self.openai.chat.completions.create(
          model=settings.model_name,
          messages=messages,
          tools=[LAUNCHES_TOOL_SCHEMA, ROCKETS_TOOL_SCHEMA],
          tool_choice="auto"
      )

      message = response.choices[0].message

      # Handle tool calls (may be multiple)
      while message.tool_calls:
          # Process each tool call
          for tool_call in message.tool_calls:
              if on_tool_call:
                  on_tool_call(tool_call.function.name, tool_call.function.arguments)

              result = await self._execute_tool(tool_call)

              # Add tool result to conversation
              self.conversation_history.append({
                  "role": "assistant",
                  "content": None,
                  "tool_calls": [tool_call.model_dump()]
              })
              self.conversation_history.append({
                  "role": "tool",
                  "tool_call_id": tool_call.id,
                  "content": result
              })

          # Get next response
          messages = [
              {"role": "system", "content": self.system_prompt},
              *self.conversation_history
          ]
          response = await self.openai.chat.completions.create(
              model=settings.model_name,
              messages=messages,
              tools=[LAUNCHES_TOOL_SCHEMA, ROCKETS_TOOL_SCHEMA],
              tool_choice="auto"
          )
          message = response.choices[0].message

      # Final response
      assistant_message = message.content
      self.conversation_history.append({
          "role": "assistant",
          "content": assistant_message
      })

      return assistant_message
  ```

### 4. Tool Execution Router
- [x] Create tool execution method:
  ```python
  async def _execute_tool(self, tool_call) -> str:
      import json

      name = tool_call.function.name
      args = json.loads(tool_call.function.arguments)

      try:
          match name:
              case "search_launches":
                  return await self.launches_tool.execute(**args)
              case "get_rocket_info":
                  return await self.rockets_tool.execute(**args)
              case _:
                  return f"Unknown tool: {name}"
      except Exception as e:
          return f"Error executing {name}: {str(e)}"
  ```

### 5. Context Management
- [x] Implement conversation trimming for long conversations:
  ```python
  def _trim_history(self, max_messages: int = 20):
      """Trim old messages, keeping system context."""
      if len(self.conversation_history) > max_messages:
          # Keep first message if it's important context
          # Remove oldest non-essential messages
          self.conversation_history = self.conversation_history[-max_messages:]
  ```

### 6. Agentic Behaviors
- [x] Implement clarifying question logic:
  ```python
  # In system prompt, add:
  """
  If the user's question is ambiguous or could have multiple interpretations:
  1. State your understanding of the question
  2. Ask for clarification if needed
  3. Offer to help with related questions

  Examples of when to clarify:
  - "recent launch" - how recent? Most recent or within a timeframe?
  - "successful missions" - all time or specific period?
  - "compare rockets" - which specific rockets?
  """
  ```

### 7. Unit Tests
- [x] Create `tests/unit/test_agent.py`:
  - [x] Test conversation history management
  - [x] Test tool routing
  - [x] Test context trimming
  - [x] Mock OpenAI calls for testing

## Acceptance Criteria
- [x] Agent initializes with warm caches
- [x] Tool calls are routed correctly
- [x] Conversation context persists across turns
- [x] Multiple tool calls in one turn work
- [x] Long conversations are handled gracefully
- [x] Unit tests pass

## Files to Create
- `src/agent/__init__.py`
- `src/agent/core.py`
- `tests/unit/test_agent.py`
