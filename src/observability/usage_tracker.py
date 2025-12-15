"""Token usage tracking for LLM API calls."""

import csv
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Optional

from src.config import settings

# Model pricing per 1M tokens (USD)
MODEL_PRICING = {
    "gpt-4o-mini": {"input": 0.15, "output": 0.60},
    "gpt-4o": {"input": 2.50, "output": 10.00},
    "text-embedding-3-small": {"input": 0.02, "output": 0.0},
}


@dataclass
class QueryUsage:
    """Usage data for a single query."""

    query: str
    model: str
    input_tokens: int
    output_tokens: int
    cached: bool
    timestamp: datetime

    @property
    def cost_usd(self) -> float:
        """Calculate cost in USD.

        Returns:
            Cost in USD for this query
        """
        if self.cached:
            return 0.0

        if self.model not in MODEL_PRICING:
            return 0.0

        pricing = MODEL_PRICING[self.model]
        input_cost = (self.input_tokens / 1_000_000) * pricing["input"]
        output_cost = (self.output_tokens / 1_000_000) * pricing["output"]

        return input_cost + output_cost


@dataclass
class SessionUsage:
    """Aggregated usage data for a session."""

    queries: list[QueryUsage]

    @property
    def total_tokens(self) -> int:
        """Calculate total tokens across all queries.

        Returns:
            Total input + output tokens
        """
        return sum(q.input_tokens + q.output_tokens for q in self.queries)

    @property
    def total_cost_usd(self) -> float:
        """Calculate total cost across all queries.

        Returns:
            Total cost in USD
        """
        return sum(q.cost_usd for q in self.queries)

    @property
    def cache_hit_rate(self) -> float:
        """Calculate cache hit rate.

        Returns:
            Percentage of cached queries (0.0 to 1.0)
        """
        if not self.queries:
            return 0.0

        cached_count = sum(1 for q in self.queries if q.cached)
        return cached_count / len(self.queries)

    def summary(self) -> str:
        """Return formatted usage summary.

        Returns:
            Human-readable summary string
        """
        return f"""
Session Usage Summary
---------------------
Total Queries: {len(self.queries)}
Total Tokens: {self.total_tokens:,}
Total Cost: ${self.total_cost_usd:.5f}
Cache Hit Rate: {self.cache_hit_rate * 100:.1f}%
""".strip()


class UsageTracker:
    """Track token usage across queries."""

    def __init__(self) -> None:
        """Initialize the usage tracker."""
        self._session = SessionUsage(queries=[])

    def record(
        self,
        query: str,
        model: str,
        response: Optional[Any],
        cached: bool = False,
    ) -> None:
        """Record usage from OpenAI response object.

        Args:
            query: The user's query string
            model: Model name used
            response: OpenAI response object (or None if cached)
            cached: Whether this was a cache hit
        """
        if cached:
            # Cached queries have zero token usage
            usage = QueryUsage(
                query=query,
                model=model,
                input_tokens=0,
                output_tokens=0,
                cached=True,
                timestamp=datetime.now(timezone.utc),
            )
        else:
            # Extract usage from response
            usage = QueryUsage(
                query=query,
                model=model,
                input_tokens=response.usage.prompt_tokens,
                output_tokens=response.usage.completion_tokens,
                cached=False,
                timestamp=datetime.now(timezone.utc),
            )

        self._session.queries.append(usage)

    def get_session_summary(self) -> str:
        """Get formatted session summary.

        Returns:
            Human-readable summary string
        """
        return self._session.summary()

    def export_csv(self, path: str) -> None:
        """Export usage data to CSV.

        Args:
            path: File path to write CSV
        """
        with open(path, "w", newline="") as f:
            writer = csv.DictWriter(
                f,
                fieldnames=[
                    "query",
                    "model",
                    "input_tokens",
                    "output_tokens",
                    "cached",
                    "cost_usd",
                    "timestamp",
                ],
            )
            writer.writeheader()

            for query_usage in self._session.queries:
                writer.writerow(
                    {
                        "query": query_usage.query,
                        "model": query_usage.model,
                        "input_tokens": query_usage.input_tokens,
                        "output_tokens": query_usage.output_tokens,
                        "cached": query_usage.cached,
                        "cost_usd": f"{query_usage.cost_usd:.6f}",
                        "timestamp": query_usage.timestamp.isoformat(),
                    }
                )
