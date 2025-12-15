# Phase 1 Workplan: Performance & Cost Optimization

## Overview
Reduce LLM API costs and improve response latency through semantic caching, streaming, and usage tracking.

**Estimated Work Packages:** 4
**Dependencies:** None (builds on existing codebase)

---

## Status

| Work Package | Status | Started | Completed |
|--------------|--------|---------|-----------|
| WP-1.1: Semantic Caching | ✅ Complete | 2025-12-14 | 2025-12-14 |
| WP-1.2: Streaming Responses | ✅ Complete | 2025-12-14 | 2025-12-14 |
| WP-1.3: Token Usage Tracking | ✅ Complete | 2025-12-14 | 2025-12-14 |
| WP-1.4: Response Compression | ✅ Complete | 2025-12-14 | 2025-12-14 |

---

## WP-1.1: Semantic Caching

### Objective
Cache LLM responses based on semantic similarity of queries to avoid redundant API calls.

### Files to Create
- `src/cache/__init__.py`
- `src/cache/semantic_cache.py`
- `src/cache/embeddings.py`
- `tests/unit/test_semantic_cache.py`

### Files to Modify
- `src/agent/core.py` - integrate cache lookup/store
- `src/config.py` - add cache configuration
- `pyproject.toml` - add `numpy` dependency

### Implementation Steps

1. **Add configuration** (`src/config.py`):
```python
cache_enabled: bool = Field(default=True, description="Enable semantic caching")
cache_similarity_threshold: float = Field(default=0.92, description="Cosine similarity threshold for cache hits")
cache_ttl_seconds: int = Field(default=3600, description="Cache TTL in seconds")
cache_max_size: int = Field(default=1000, description="Maximum cache entries")
```

2. **Create embeddings module** (`src/cache/embeddings.py`):
```python
class EmbeddingService:
    """Generate embeddings using OpenAI API."""

    async def embed(self, text: str) -> list[float]:
        """Generate embedding vector for text."""
        # Use text-embedding-3-small model
        # Return 1536-dimensional vector

    def cosine_similarity(self, a: list[float], b: list[float]) -> float:
        """Compute cosine similarity between vectors."""
```

3. **Create semantic cache** (`src/cache/semantic_cache.py`):
```python
@dataclass
class CacheEntry:
    query: str
    embedding: list[float]
    response: str
    model_used: str
    created_at: datetime
    tool_calls: list[dict]  # Cache tool results too

class SemanticCache:
    """LRU cache with semantic similarity lookup."""

    def __init__(self, embedding_service: EmbeddingService, max_size: int, ttl: int):
        self._entries: OrderedDict[str, CacheEntry] = OrderedDict()

    async def get(self, query: str) -> CacheEntry | None:
        """Find cached response for semantically similar query."""
        # 1. Generate embedding for query
        # 2. Compare against all cached embeddings
        # 3. Return best match if similarity > threshold
        # 4. Return None if no match or expired

    async def set(self, query: str, response: str, model: str, tool_calls: list) -> None:
        """Store query-response pair in cache."""
        # 1. Generate embedding
        # 2. Evict oldest if at capacity
        # 3. Store entry with timestamp

    def _evict_expired(self) -> None:
        """Remove entries older than TTL."""

    @property
    def stats(self) -> dict:
        """Return cache statistics (hits, misses, size)."""
```

4. **Integrate into agent** (`src/agent/core.py`):
```python
# In __init__:
self.cache = SemanticCache(...) if settings.cache_enabled else None

# In chat() method, before LLM call:
if self.cache:
    cached = await self.cache.get(user_message)
    if cached:
        logger.info("Cache hit", extra={"similarity": cached.similarity})
        return cached.response

# After successful response:
if self.cache:
    await self.cache.set(user_message, response, model, tool_calls)
```

### Acceptance Criteria
- [ ] Cache hit returns response without LLM call
- [ ] Cache miss proceeds to normal LLM flow
- [ ] Similar queries (e.g., "latest launch" vs "most recent launch") hit cache
- [ ] Different queries miss cache
- [ ] Expired entries are not returned
- [ ] Cache respects max size limit
- [ ] Stats tracking works (hits, misses, hit rate)

### Tests to Write
```python
class TestSemanticCache:
    async def test_exact_match_hits_cache(self)
    async def test_similar_query_hits_cache(self)
    async def test_different_query_misses_cache(self)
    async def test_expired_entry_misses_cache(self)
    async def test_cache_eviction_at_capacity(self)
    async def test_cache_disabled_bypasses_lookup(self)
    async def test_cache_stats_tracking(self)
```

---

## WP-1.2: Streaming Responses

### Objective
Stream LLM responses token-by-token for improved perceived latency.

### Files to Create
- `src/agent/streaming.py`
- `tests/unit/test_streaming.py`

### Files to Modify
- `src/agent/core.py` - add `chat_stream()` method
- `src/cli/chat.py` - use streaming in CLI

### Implementation Steps

1. **Add streaming method** (`src/agent/core.py`):
```python
async def chat_stream(
    self,
    user_message: str,
    on_tool_call: Optional[Callable[[str, str], None]] = None,
) -> AsyncIterator[str]:
    """Stream response tokens as they arrive.

    Yields:
        Response tokens as they are generated
    """
    model = self._select_model(user_message)
    self.conversation_history.append({"role": "user", "content": user_message})
    self._trim_history()

    messages = [{"role": "system", "content": self.system_prompt}, *self.conversation_history]

    # Use stream=True
    response = await self.openai.chat.completions.create(
        model=model,
        messages=messages,
        tools=[LAUNCHES_TOOL_SCHEMA, ROCKETS_TOOL_SCHEMA],
        tool_choice="auto",
        stream=True,
    )

    collected_content = []
    tool_calls_buffer = []

    async for chunk in response:
        delta = chunk.choices[0].delta

        if delta.content:
            collected_content.append(delta.content)
            yield delta.content

        if delta.tool_calls:
            # Buffer tool calls, don't yield
            tool_calls_buffer.extend(delta.tool_calls)

    # If tool calls were made, execute and continue
    if tool_calls_buffer:
        # Reconstruct tool calls from buffer
        # Execute tools
        # Stream follow-up response
        async for token in self._stream_tool_followup(tool_calls_buffer, model):
            yield token

    # Store complete response in history
    full_response = "".join(collected_content)
    self.conversation_history.append({"role": "assistant", "content": full_response})
```

2. **Update CLI** (`src/cli/chat.py`):
```python
async def display_streaming_response(agent: SpaceXAgent, message: str) -> None:
    """Display streaming response with real-time output."""
    console.print("[bold blue]Agent:[/bold blue] ", end="")

    full_response = []
    async for token in agent.chat_stream(message):
        console.print(token, end="")
        full_response.append(token)

    console.print()  # Newline at end
```

### Acceptance Criteria
- [ ] Tokens yield immediately as generated
- [ ] Tool calls still work (buffered, then executed)
- [ ] Complete response stored in history
- [ ] CLI displays tokens in real-time
- [ ] Errors handled gracefully mid-stream

### Tests to Write
```python
class TestStreamingResponse:
    async def test_stream_yields_tokens(self)
    async def test_stream_with_tool_calls(self)
    async def test_stream_stores_complete_history(self)
    async def test_stream_error_handling(self)
```

---

## WP-1.3: Token Usage Tracking

### Objective
Track token usage and estimated costs per query and session.

### Files to Create
- `src/observability/usage_tracker.py`
- `tests/unit/test_usage_tracker.py`

### Files to Modify
- `src/agent/core.py` - integrate usage tracking
- `src/config.py` - add pricing configuration

### Implementation Steps

1. **Add pricing config** (`src/config.py`):
```python
# Pricing per 1M tokens (as of 2024)
model_pricing: dict = Field(
    default={
        "gpt-4o-mini": {"input": 0.15, "output": 0.60},
        "gpt-4o": {"input": 2.50, "output": 10.00},
        "text-embedding-3-small": {"input": 0.02, "output": 0.0},
    },
    description="Model pricing per 1M tokens"
)
```

2. **Create usage tracker** (`src/observability/usage_tracker.py`):
```python
@dataclass
class QueryUsage:
    query: str
    model: str
    input_tokens: int
    output_tokens: int
    cached: bool
    timestamp: datetime

    @property
    def cost_usd(self) -> float:
        """Calculate cost in USD."""

@dataclass
class SessionUsage:
    queries: list[QueryUsage]

    @property
    def total_tokens(self) -> int

    @property
    def total_cost_usd(self) -> float

    @property
    def cache_hit_rate(self) -> float

    def summary(self) -> str:
        """Return formatted usage summary."""

class UsageTracker:
    """Track token usage across queries."""

    def __init__(self):
        self._session = SessionUsage(queries=[])

    def record(self, query: str, model: str, response: Any, cached: bool = False) -> None:
        """Record usage from OpenAI response object."""
        # Extract usage from response.usage
        # input_tokens = response.usage.prompt_tokens
        # output_tokens = response.usage.completion_tokens

    def get_session_summary(self) -> str:
        """Get formatted session summary."""

    def export_csv(self, path: str) -> None:
        """Export usage data to CSV."""
```

3. **Integrate into agent** (`src/agent/core.py`):
```python
# In __init__:
self.usage_tracker = UsageTracker()

# After each LLM call:
self.usage_tracker.record(
    query=user_message,
    model=model,
    response=response,
    cached=False
)

# Add method to get usage:
def get_usage_summary(self) -> str:
    return self.usage_tracker.get_session_summary()
```

4. **Display in CLI** (`src/cli/main.py`):
```python
# On exit or /usage command:
print(agent.get_usage_summary())
```

### Acceptance Criteria
- [ ] Token counts recorded for each query
- [ ] Costs calculated correctly per model
- [ ] Cache hits tracked (zero tokens)
- [ ] Session totals aggregate correctly
- [ ] Summary displays in CLI on exit
- [ ] CSV export works

### Tests to Write
```python
class TestUsageTracker:
    def test_record_query_usage(self)
    def test_cost_calculation_gpt4o_mini(self)
    def test_cost_calculation_gpt4o(self)
    def test_session_totals(self)
    def test_cache_hit_rate(self)
    def test_csv_export(self)
```

---

## WP-1.4: Response Compression

### Objective
Reduce token usage by summarizing verbose tool results before sending to LLM.

### Files to Create
- `src/tools/result_compressor.py`
- `tests/unit/test_result_compressor.py`

### Files to Modify
- `src/agent/core.py` - compress tool results

### Implementation Steps

1. **Create compressor** (`src/tools/result_compressor.py`):
```python
class ResultCompressor:
    """Compress tool results to reduce token usage."""

    # Threshold for compression (characters)
    COMPRESSION_THRESHOLD: int = 2000

    # Target size after compression
    TARGET_SIZE: int = 800

    def should_compress(self, result: str) -> bool:
        """Check if result exceeds compression threshold."""
        return len(result) > self.COMPRESSION_THRESHOLD

    def compress(self, result: str, tool_name: str) -> str:
        """Compress result while preserving key information.

        Strategy by tool type:
        - search_launches: Keep latest N launches, summarize rest
        - get_rocket_info: Keep key specs, trim descriptions
        """
        if not self.should_compress(result):
            return result

        match tool_name:
            case "search_launches":
                return self._compress_launches(result)
            case "get_rocket_info":
                return self._compress_rocket_info(result)
            case _:
                return self._generic_compress(result)

    def _compress_launches(self, result: str) -> str:
        """Keep first 3 launches in detail, summarize rest."""
        # Parse launches from result
        # Keep full detail for first 3
        # For rest: "...and N more launches (dates: X to Y)"

    def _compress_rocket_info(self, result: str) -> str:
        """Keep specs, trim long descriptions."""
        # Truncate description fields to 100 chars
        # Keep all numeric specs

    def _generic_compress(self, result: str) -> str:
        """Truncate with ellipsis, preserving structure."""
        # Keep first TARGET_SIZE chars
        # Add "[truncated]" indicator
```

2. **Integrate into agent** (`src/agent/core.py`):
```python
# In __init__:
self.compressor = ResultCompressor()

# In _execute_tool, before returning:
result = await self.launches_tool.execute(**args)
if self.compressor.should_compress(result):
    original_len = len(result)
    result = self.compressor.compress(result, name)
    logger.debug("Compressed result", extra={
        "tool": name,
        "original": original_len,
        "compressed": len(result)
    })
return result
```

### Acceptance Criteria
- [ ] Results under threshold pass through unchanged
- [ ] Large launch lists compressed to top 3 + summary
- [ ] Rocket info preserves key specs
- [ ] Compressed results still parseable by LLM
- [ ] Token savings logged

### Tests to Write
```python
class TestResultCompressor:
    def test_small_result_not_compressed(self)
    def test_large_launch_list_compressed(self)
    def test_rocket_info_compressed(self)
    def test_compressed_result_contains_key_data(self)
    def test_generic_compression_fallback(self)
```

---

## Implementation Order

```
WP-1.3 (Usage Tracking)     # Foundation - no dependencies
    ↓
WP-1.4 (Response Compression) # Quick win - reduces tokens
    ↓
WP-1.1 (Semantic Caching)    # Highest impact - needs embeddings
    ↓
WP-1.2 (Streaming)           # UX improvement - independent
```

## Success Metrics

| Metric | Baseline | Target |
|--------|----------|--------|
| Avg response time | ~3s | <1s (cache hit) |
| API cost per query | $0.002 | $0.0008 (60% reduction) |
| Cache hit rate | 0% | 40%+ |
| Token usage per query | ~2000 | ~1200 (compression) |

## Notes for Implementation Agent

1. **TDD Required**: Write failing tests first, then implement
2. **Type Hints**: All functions must have complete type annotations
3. **Logging**: Use structured logging with `extra={}` dict
4. **Error Handling**: Graceful degradation - cache/compression failures should not break chat
5. **Config**: All thresholds configurable via environment variables
6. **Async**: All I/O operations must be async
