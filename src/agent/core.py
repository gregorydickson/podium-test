"""SpaceX Agent core implementation."""

import asyncio
import json
from typing import Any, AsyncIterator, Callable, Literal, Optional
from unittest.mock import MagicMock

import tiktoken
from openai import AsyncOpenAI

from src.cache.embeddings import EmbeddingService
from src.cache.semantic_cache import SemanticCache
from src.config import settings
from src.logging_config import get_logger
from src.observability.usage_tracker import UsageTracker
from src.tools.launches import LAUNCHES_TOOL_SCHEMA, LaunchesTool
from src.tools.rockets import ROCKETS_TOOL_SCHEMA, RocketsTool
from src.tools.result_compressor import ResultCompressor
from src.tools.spacex_client import SpaceXClient
from src.tools.exceptions import SpaceXAPIError

logger = get_logger(__name__)

QueryComplexity = Literal["simple", "complex"]

# Keywords indicating complex queries requiring more capable model
COMPLEX_QUERY_INDICATORS: frozenset[str] = frozenset({
    "compare", "comparison", "versus", "vs",
    "why", "explain", "analyze", "analysis",
    "difference", "differences", "between",
    "better", "best", "worst", "recommend",
    "pros and cons", "advantages", "disadvantages",
    "which should", "should i", "what if",
    "history of", "evolution", "over time",
    "summarize", "summary", "overview",
})

# Module-level constant for empty result detection (immutable)
EMPTY_RESULT_INDICATORS: frozenset[str] = frozenset({
    "no launches found",
    "no rocket found",
    "not found",
    "rocket(s) not found",
    "launchpad not found",
    "no active rockets found",
    "no results",
})


class SpaceXAgent:
    """Conversational agent for SpaceX data queries."""

    def __init__(self) -> None:
        """Initialize the SpaceX agent."""
        self.openai = AsyncOpenAI(api_key=settings.openai_api_key)
        self.client = SpaceXClient()
        self.launches_tool = LaunchesTool(self.client)
        self.rockets_tool = RocketsTool(self.client)
        self.compressor = ResultCompressor()
        self.usage_tracker = UsageTracker()
        self.conversation_history: list[dict[str, Any]] = []
        self.system_prompt = self._build_system_prompt()

        # Initialize semantic cache if enabled
        if settings.cache_enabled:
            embedding_service = EmbeddingService()
            self.cache: SemanticCache | None = SemanticCache(
                embedding_service=embedding_service,
                max_size=settings.cache_max_size,
                ttl_seconds=settings.cache_ttl_seconds,
                similarity_threshold=settings.cache_similarity_threshold,
            )
        else:
            self.cache = None

    def _build_system_prompt(self) -> str:
        """Build the system prompt for the agent.

        Returns:
            System prompt string
        """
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

If the user's question is ambiguous or could have multiple interpretations:
1. State your understanding of the question
2. Ask for clarification if needed
3. Offer to help with related questions

Examples of when to clarify:
- "recent launch" - how recent? Most recent or within a timeframe?
- "successful missions" - all time or specific period?
- "compare rockets" - which specific rockets?

Handling empty results:
- If a tool returns no results, try a different search approach
- Consider broadening your search criteria (e.g., remove filters, use partial names)
- Try alternative parameters or query types
- If still no results after trying alternatives, ask the user for clarification
"""

    @staticmethod
    def _classify_complexity(query: str) -> QueryComplexity:
        """Classify query complexity for model routing.

        Args:
            query: User's query string

        Returns:
            'complex' for analytical queries, 'simple' for factual lookups
        """
        query_lower = query.lower()

        # Check for complex query indicators
        if any(indicator in query_lower for indicator in COMPLEX_QUERY_INDICATORS):
            return "complex"

        # Multiple questions or conjunctions suggest complexity
        if query_lower.count("?") > 1 or " and " in query_lower:
            return "complex"

        return "simple"

    def _select_model(self, query: str) -> str:
        """Select appropriate model based on query complexity.

        Args:
            query: User's query string

        Returns:
            Model name to use for this query
        """
        complexity = self._classify_complexity(query)
        model = settings.model_complex if complexity == "complex" else settings.model_simple
        logger.debug("Model selected", extra={"complexity": complexity, "model": model})
        return model

    async def initialize(self) -> None:
        """Warm caches and prepare agent."""
        logger.info("Initializing SpaceX agent")
        await self.launches_tool.warm_cache()
        await self.rockets_tool.warm_cache()
        logger.info("Agent initialization complete")

    async def chat(
        self,
        user_message: str,
        on_tool_call: Optional[Callable[[str, str], None]] = None,
    ) -> str:
        """Process user message and return response.

        Args:
            user_message: The user's input message
            on_tool_call: Optional callback for tool invocations (name, arguments)

        Returns:
            The agent's response message
        """
        # Check cache first
        if self.cache:
            cached_entry = await self.cache.get(user_message)
            if cached_entry:
                # Track cached query
                self.usage_tracker.record(
                    query=user_message,
                    model=cached_entry.model_used,
                    response=None,
                    cached=True,
                )

                # Add to conversation history
                self.conversation_history.append({"role": "user", "content": user_message})
                self.conversation_history.append({"role": "assistant", "content": cached_entry.response})

                return cached_entry.response

        # Select model based on query complexity
        model = self._select_model(user_message)

        # Add user message to history
        self.conversation_history.append({"role": "user", "content": user_message})

        # Trim history if needed
        self._trim_history()

        messages = [
            {"role": "system", "content": self.system_prompt},
            *self.conversation_history,
        ]

        # Initial LLM call
        logger.debug("Sending LLM request", extra={"model": model, "message_count": len(messages)})
        response = await self.openai.chat.completions.create(
            model=model,
            messages=messages,
            tools=[LAUNCHES_TOOL_SCHEMA, ROCKETS_TOOL_SCHEMA],
            tool_choice="auto",
        )

        # Track usage for initial LLM call
        self.usage_tracker.record(
            query=user_message,
            model=model,
            response=response,
            cached=False,
        )

        message = response.choices[0].message
        logger.debug("Received LLM response", extra={"has_tool_calls": bool(message.tool_calls)})

        # Process any tool calls (use same model for consistency)
        message = await self._process_tool_calls(message, model, on_tool_call)

        # Add final response to history
        assistant_message = message.content or ""
        self.conversation_history.append(
            {"role": "assistant", "content": assistant_message}
        )

        # Store in cache if enabled
        if self.cache:
            # Extract tool calls from conversation history if any
            tool_calls_list = []
            for msg in reversed(self.conversation_history):
                if msg.get("role") == "assistant" and "tool_calls" in msg:
                    tool_calls_list = msg["tool_calls"]
                    break

            await self.cache.set(
                query=user_message,
                response=assistant_message,
                model=model,
                tool_calls=tool_calls_list,
            )

        return assistant_message

    async def chat_stream(
        self,
        user_message: str,
        on_tool_call: Optional[Callable[[str, str], None]] = None,
    ) -> AsyncIterator[str]:
        """Stream response tokens as they arrive.

        Args:
            user_message: The user's input message
            on_tool_call: Optional callback for tool invocations (name, arguments)

        Yields:
            Response tokens as they are generated
        """
        # Select model based on query complexity
        model = self._select_model(user_message)

        # Add user message to history
        self.conversation_history.append({"role": "user", "content": user_message})

        # Trim history if needed
        self._trim_history()

        messages = [
            {"role": "system", "content": self.system_prompt},
            *self.conversation_history,
        ]

        # Initial LLM call with streaming
        logger.debug("Sending streaming LLM request", extra={"model": model, "message_count": len(messages)})
        response = await self.openai.chat.completions.create(
            model=model,
            messages=messages,
            tools=[LAUNCHES_TOOL_SCHEMA, ROCKETS_TOOL_SCHEMA],
            tool_choice="auto",
            stream=True,
        )

        collected_content = []
        tool_calls_buffer: dict[int, dict[str, Any]] = {}

        # Stream chunks
        async for chunk in response:
            delta = chunk.choices[0].delta

            # Yield content tokens immediately
            if delta.content:
                collected_content.append(delta.content)
                yield delta.content

            # Buffer tool calls (they come in chunks)
            if delta.tool_calls:
                for tool_call_delta in delta.tool_calls:
                    idx = tool_call_delta.index
                    if idx not in tool_calls_buffer:
                        tool_calls_buffer[idx] = {
                            "id": None,
                            "type": None,
                            "function": {"name": None, "arguments": ""},
                        }

                    # Accumulate tool call data
                    if tool_call_delta.id:
                        tool_calls_buffer[idx]["id"] = tool_call_delta.id
                    if tool_call_delta.type:
                        tool_calls_buffer[idx]["type"] = tool_call_delta.type
                    if tool_call_delta.function:
                        if tool_call_delta.function.name:
                            tool_calls_buffer[idx]["function"]["name"] = tool_call_delta.function.name
                        if tool_call_delta.function.arguments:
                            tool_calls_buffer[idx]["function"]["arguments"] += tool_call_delta.function.arguments

        # If tool calls were buffered, execute them and stream follow-up
        if tool_calls_buffer:
            # Reconstruct tool calls from buffer
            tool_calls = []
            for idx in sorted(tool_calls_buffer.keys()):
                tc_data = tool_calls_buffer[idx]
                mock_tc = MagicMock()
                mock_tc.id = tc_data["id"]
                mock_tc.type = tc_data["type"]
                mock_tc.function = MagicMock()
                mock_tc.function.name = tc_data["function"]["name"]
                mock_tc.function.arguments = tc_data["function"]["arguments"]
                mock_tc.model_dump = lambda data=tc_data: data
                tool_calls.append(mock_tc)

            # Add assistant message with tool calls to history
            self.conversation_history.append(
                {
                    "role": "assistant",
                    "content": "".join(collected_content) if collected_content else None,
                    "tool_calls": [tc.model_dump() for tc in tool_calls],
                }
            )

            # Execute all tool calls
            tool_tasks = []
            for tool_call in tool_calls:
                logger.info("Executing tool", extra={"tool_name": tool_call.function.name, "tool_call_id": tool_call.id})
                if on_tool_call:
                    on_tool_call(tool_call.function.name, tool_call.function.arguments)
                tool_tasks.append(self._execute_tool(tool_call))

            # Gather results
            results = await asyncio.gather(*tool_tasks, return_exceptions=True)

            # Add tool results to history
            self._add_tool_results_to_history(tool_calls, results)

            # Stream follow-up response
            messages = [
                {"role": "system", "content": self.system_prompt},
                *self.conversation_history,
            ]
            follow_up_response = await self.openai.chat.completions.create(
                model=model,
                messages=messages,
                tools=[LAUNCHES_TOOL_SCHEMA, ROCKETS_TOOL_SCHEMA],
                tool_choice="auto",
                stream=True,
            )

            follow_up_content = []
            async for chunk in follow_up_response:
                delta = chunk.choices[0].delta
                if delta.content:
                    follow_up_content.append(delta.content)
                    yield delta.content

            # Store follow-up response in history
            self.conversation_history.append(
                {"role": "assistant", "content": "".join(follow_up_content)}
            )
        else:
            # No tool calls, just store the complete response
            full_response = "".join(collected_content)
            self.conversation_history.append(
                {"role": "assistant", "content": full_response}
            )

    async def _process_tool_calls(
        self,
        message: Any,
        model: str,
        on_tool_call: Optional[Callable[[str, str], None]] = None,
    ) -> Any:
        """Execute tool calls and return final LLM response.

        Args:
            message: OpenAI message with tool_calls
            model: Model to use for follow-up LLM calls
            on_tool_call: Optional callback for tool invocations

        Returns:
            Final message after all tool calls processed
        """
        while message.tool_calls:
            # Add assistant message with tool calls to history
            tool_calls_dict = [tc.model_dump() for tc in message.tool_calls]
            self.conversation_history.append(
                {
                    "role": "assistant",
                    "content": message.content,
                    "tool_calls": tool_calls_dict,
                }
            )

            # Execute all tool calls in parallel
            tool_tasks = []
            for tool_call in message.tool_calls:
                logger.info("Executing tool", extra={"tool_name": tool_call.function.name, "tool_call_id": tool_call.id})
                if on_tool_call:
                    on_tool_call(tool_call.function.name, tool_call.function.arguments)
                tool_tasks.append(self._execute_tool(tool_call))

            # Gather results (with exception handling)
            results = await asyncio.gather(*tool_tasks, return_exceptions=True)

            # Add tool results to conversation history
            self._add_tool_results_to_history(message.tool_calls, results)

            # Get next response
            messages = [
                {"role": "system", "content": self.system_prompt},
                *self.conversation_history,
            ]
            response = await self.openai.chat.completions.create(
                model=model,
                messages=messages,
                tools=[LAUNCHES_TOOL_SCHEMA, ROCKETS_TOOL_SCHEMA],
                tool_choice="auto",
            )

            # Track usage for follow-up LLM call
            self.usage_tracker.record(
                query="[tool follow-up]",
                model=model,
                response=response,
                cached=False,
            )

            message = response.choices[0].message

        return message

    def _add_tool_results_to_history(
        self,
        tool_calls: list,
        results: list,
    ) -> None:
        """Add tool execution results to conversation history.

        Args:
            tool_calls: List of OpenAI tool call objects
            results: List of results (may include exceptions)
        """
        for tool_call, result in zip(tool_calls, results):
            # Convert exceptions to error strings
            if isinstance(result, Exception):
                result_str = f"Error executing {tool_call.function.name}: {str(result)}"
                logger.error("Tool execution failed", extra={"tool_name": tool_call.function.name, "error": str(result)})
            else:
                result_str = result
                logger.debug("Tool execution complete", extra={"tool_name": tool_call.function.name, "result_length": len(result_str)})

            # Add tool result to conversation
            self.conversation_history.append(
                {
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": result_str,
                }
            )

    @staticmethod
    def _is_empty_result(result: str) -> bool:
        """Check if a tool result indicates no data was found.

        Args:
            result: Tool execution result string

        Returns:
            True if result indicates empty/no data, False otherwise
        """
        result_lower = result.lower()
        return any(indicator in result_lower for indicator in EMPTY_RESULT_INDICATORS)

    async def _execute_tool(self, tool_call: Any) -> str:
        """Execute a tool call and return the result.

        Args:
            tool_call: OpenAI tool call object

        Returns:
            Tool execution result as string
        """
        name = tool_call.function.name

        try:
            args = json.loads(tool_call.function.arguments)
            match name:
                case "search_launches":
                    result = await self.launches_tool.execute(**args)
                case "get_rocket_info":
                    result = await self.rockets_tool.execute(**args)
                case _:
                    logger.warning("Unknown tool requested", extra={"tool_name": name})
                    return f"Unknown tool: {name}"

            # Add guidance if result is empty
            if self._is_empty_result(result):
                guidance = "\n\nNote: This search returned no results. You may want to try a different search approach, broaden your criteria, or use alternative parameters."
                return result + guidance

            # Compress result if needed
            if self.compressor.should_compress(result):
                original_len = len(result)
                result = self.compressor.compress(result, name)
                logger.debug("Compressed result", extra={
                    "tool": name,
                    "original": original_len,
                    "compressed": len(result),
                    "reduction_pct": round((1 - len(result) / original_len) * 100, 1)
                })

            return result
        except json.JSONDecodeError as e:
            logger.error("Invalid tool parameters - JSON parsing failed", extra={"tool_name": name, "error": str(e), "raw_arguments": tool_call.function.arguments})
            return f"Invalid tool parameters for {name}: {str(e)}"
        except (KeyError, TypeError) as e:
            logger.error("Invalid tool parameters", extra={"tool_name": name, "error": str(e), "tool_args": args})
            return f"Invalid tool parameters for {name}: {str(e)}"
        except SpaceXAPIError as e:
            logger.error("API error", extra={"tool_name": name, "error": str(e)})
            return f"API error in {name}: {str(e)}"
        except Exception as e:
            # Keep as fallback for unexpected errors
            # Use locals().get() to avoid UnboundLocalError if args not yet defined
            logger.error("Unexpected tool error", extra={"tool_name": name, "error": str(e), "tool_args": locals().get("args", "N/A")})
            return f"Error executing {name}: {str(e)}"

    def _count_tokens(self, messages: list[dict[str, Any]]) -> int:
        """Count tokens in a list of messages.

        Args:
            messages: List of message dictionaries

        Returns:
            Total token count for the messages
        """
        encoding = tiktoken.encoding_for_model("gpt-4o-mini")
        num_tokens = 0

        for message in messages:
            # Count tokens for role and content
            num_tokens += 4  # Every message follows <im_start>{role/name}\n{content}<im_end>\n
            for key, value in message.items():
                if key == "content" and value:
                    num_tokens += len(encoding.encode(str(value)))
                elif key == "role":
                    num_tokens += len(encoding.encode(value))
                elif key == "tool_calls" and value:
                    # Count tokens in tool calls
                    num_tokens += len(encoding.encode(json.dumps(value)))

        num_tokens += 2  # Every reply is primed with <im_start>assistant
        return num_tokens

    def _trim_history(self, max_tokens: int = 8000) -> None:
        """Trim old messages to stay within token limit.

        Args:
            max_tokens: Maximum tokens to keep in history (default 8000)
        """
        # Always include system prompt in token count
        system_message = {"role": "system", "content": self.system_prompt}
        messages_to_count = [system_message] + self.conversation_history

        # Trim oldest messages (except system prompt) until under limit
        initial_count = len(self.conversation_history)
        while self._count_tokens(messages_to_count) > max_tokens:
            if len(self.conversation_history) > 1:
                self.conversation_history.pop(0)
                messages_to_count = [system_message] + self.conversation_history
            else:
                # Only one message left, can't trim further
                break

        if len(self.conversation_history) < initial_count:
            trimmed = initial_count - len(self.conversation_history)
            logger.debug("Trimmed conversation history", extra={"messages_removed": trimmed, "remaining": len(self.conversation_history)})

    def get_usage_summary(self) -> str:
        """Get formatted usage summary for the session.

        Returns:
            Human-readable usage summary string
        """
        return self.usage_tracker.get_session_summary()

    async def cleanup(self) -> None:
        """Clean up resources."""
        logger.info("Cleaning up agent resources")
        await self.client.client.aclose()
