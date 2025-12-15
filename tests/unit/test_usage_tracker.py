"""Unit tests for token usage tracking."""

import csv
import pytest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock

from src.observability.usage_tracker import (
    QueryUsage,
    SessionUsage,
    UsageTracker,
)


class TestQueryUsage:
    """Test QueryUsage dataclass."""

    def test_create_query_usage(self) -> None:
        """Test creating a QueryUsage instance."""
        usage = QueryUsage(
            query="What was the latest SpaceX launch?",
            model="gpt-4o-mini",
            input_tokens=100,
            output_tokens=50,
            cached=False,
            timestamp=datetime.now(timezone.utc),
        )

        assert usage.query == "What was the latest SpaceX launch?"
        assert usage.model == "gpt-4o-mini"
        assert usage.input_tokens == 100
        assert usage.output_tokens == 50
        assert usage.cached is False
        assert isinstance(usage.timestamp, datetime)

    def test_cost_calculation_gpt4o_mini(self) -> None:
        """Test cost calculation for gpt-4o-mini."""
        usage = QueryUsage(
            query="test",
            model="gpt-4o-mini",
            input_tokens=1000,
            output_tokens=500,
            cached=False,
            timestamp=datetime.now(timezone.utc),
        )

        # gpt-4o-mini: $0.15 per 1M input, $0.60 per 1M output
        # 1000 input = 0.001M * 0.15 = 0.00015
        # 500 output = 0.0005M * 0.60 = 0.0003
        # Total = 0.00045
        expected_cost = 0.00045
        assert abs(usage.cost_usd - expected_cost) < 0.0000001

    def test_cost_calculation_gpt4o(self) -> None:
        """Test cost calculation for gpt-4o."""
        usage = QueryUsage(
            query="test",
            model="gpt-4o",
            input_tokens=2000,
            output_tokens=1000,
            cached=False,
            timestamp=datetime.now(timezone.utc),
        )

        # gpt-4o: $2.50 per 1M input, $10.00 per 1M output
        # 2000 input = 0.002M * 2.50 = 0.005
        # 1000 output = 0.001M * 10.00 = 0.01
        # Total = 0.015
        expected_cost = 0.015
        assert abs(usage.cost_usd - expected_cost) < 0.0000001

    def test_cost_calculation_cached(self) -> None:
        """Test cost is zero for cached queries."""
        usage = QueryUsage(
            query="test",
            model="gpt-4o-mini",
            input_tokens=0,
            output_tokens=0,
            cached=True,
            timestamp=datetime.now(timezone.utc),
        )

        assert usage.cost_usd == 0.0

    def test_cost_calculation_unknown_model(self) -> None:
        """Test cost calculation defaults to 0 for unknown models."""
        usage = QueryUsage(
            query="test",
            model="unknown-model",
            input_tokens=1000,
            output_tokens=500,
            cached=False,
            timestamp=datetime.now(timezone.utc),
        )

        assert usage.cost_usd == 0.0


class TestSessionUsage:
    """Test SessionUsage dataclass."""

    def test_create_empty_session(self) -> None:
        """Test creating an empty session."""
        session = SessionUsage(queries=[])

        assert session.queries == []
        assert session.total_tokens == 0
        assert session.total_cost_usd == 0.0
        assert session.cache_hit_rate == 0.0

    def test_total_tokens(self) -> None:
        """Test total_tokens aggregation."""
        queries = [
            QueryUsage(
                query="q1",
                model="gpt-4o-mini",
                input_tokens=100,
                output_tokens=50,
                cached=False,
                timestamp=datetime.now(timezone.utc),
            ),
            QueryUsage(
                query="q2",
                model="gpt-4o-mini",
                input_tokens=200,
                output_tokens=100,
                cached=False,
                timestamp=datetime.now(timezone.utc),
            ),
        ]
        session = SessionUsage(queries=queries)

        assert session.total_tokens == 450  # 100+50+200+100

    def test_total_cost_usd(self) -> None:
        """Test total_cost_usd aggregation."""
        queries = [
            QueryUsage(
                query="q1",
                model="gpt-4o-mini",
                input_tokens=1000,
                output_tokens=500,
                cached=False,
                timestamp=datetime.now(timezone.utc),
            ),
            QueryUsage(
                query="q2",
                model="gpt-4o",
                input_tokens=2000,
                output_tokens=1000,
                cached=False,
                timestamp=datetime.now(timezone.utc),
            ),
        ]
        session = SessionUsage(queries=queries)

        # First: 0.00045, Second: 0.015
        expected_total = 0.01545
        assert abs(session.total_cost_usd - expected_total) < 0.0000001

    def test_cache_hit_rate_no_queries(self) -> None:
        """Test cache hit rate with no queries."""
        session = SessionUsage(queries=[])

        assert session.cache_hit_rate == 0.0

    def test_cache_hit_rate_all_cached(self) -> None:
        """Test cache hit rate with all cached queries."""
        queries = [
            QueryUsage(
                query=f"q{i}",
                model="gpt-4o-mini",
                input_tokens=0,
                output_tokens=0,
                cached=True,
                timestamp=datetime.now(timezone.utc),
            )
            for i in range(5)
        ]
        session = SessionUsage(queries=queries)

        assert session.cache_hit_rate == 1.0

    def test_cache_hit_rate_partial(self) -> None:
        """Test cache hit rate with some cached queries."""
        queries = [
            QueryUsage(
                query="q1",
                model="gpt-4o-mini",
                input_tokens=100,
                output_tokens=50,
                cached=False,
                timestamp=datetime.now(timezone.utc),
            ),
            QueryUsage(
                query="q2",
                model="gpt-4o-mini",
                input_tokens=0,
                output_tokens=0,
                cached=True,
                timestamp=datetime.now(timezone.utc),
            ),
            QueryUsage(
                query="q3",
                model="gpt-4o-mini",
                input_tokens=0,
                output_tokens=0,
                cached=True,
                timestamp=datetime.now(timezone.utc),
            ),
        ]
        session = SessionUsage(queries=queries)

        # 2 out of 3 cached
        assert abs(session.cache_hit_rate - 0.6667) < 0.001

    def test_summary_format(self) -> None:
        """Test summary string formatting."""
        queries = [
            QueryUsage(
                query="q1",
                model="gpt-4o-mini",
                input_tokens=1000,
                output_tokens=500,
                cached=False,
                timestamp=datetime.now(timezone.utc),
            ),
        ]
        session = SessionUsage(queries=queries)

        summary = session.summary()

        assert "Total Queries: 1" in summary
        assert "Total Tokens: 1,500" in summary
        assert "Total Cost: $0.00045" in summary
        assert "Cache Hit Rate: 0.0%" in summary

    def test_summary_with_multiple_queries(self) -> None:
        """Test summary with multiple queries."""
        queries = [
            QueryUsage(
                query=f"q{i}",
                model="gpt-4o-mini",
                input_tokens=100,
                output_tokens=50,
                cached=False,
                timestamp=datetime.now(timezone.utc),
            )
            for i in range(10)
        ]
        session = SessionUsage(queries=queries)

        summary = session.summary()

        assert "Total Queries: 10" in summary
        assert "Total Tokens: 1,500" in summary


class TestUsageTracker:
    """Test UsageTracker class."""

    def test_initialization(self) -> None:
        """Test tracker initializes with empty session."""
        tracker = UsageTracker()

        assert len(tracker._session.queries) == 0

    def test_record_query_usage(self) -> None:
        """Test recording usage from OpenAI response."""
        tracker = UsageTracker()

        # Mock OpenAI response object
        mock_response = Mock()
        mock_response.usage = Mock()
        mock_response.usage.prompt_tokens = 100
        mock_response.usage.completion_tokens = 50

        tracker.record(
            query="What was the latest launch?",
            model="gpt-4o-mini",
            response=mock_response,
            cached=False,
        )

        assert len(tracker._session.queries) == 1
        query_usage = tracker._session.queries[0]
        assert query_usage.query == "What was the latest launch?"
        assert query_usage.model == "gpt-4o-mini"
        assert query_usage.input_tokens == 100
        assert query_usage.output_tokens == 50
        assert query_usage.cached is False

    def test_record_multiple_queries(self) -> None:
        """Test recording multiple queries."""
        tracker = UsageTracker()

        for i in range(3):
            mock_response = Mock()
            mock_response.usage = Mock()
            mock_response.usage.prompt_tokens = 100 * (i + 1)
            mock_response.usage.completion_tokens = 50 * (i + 1)

            tracker.record(
                query=f"Query {i}",
                model="gpt-4o-mini",
                response=mock_response,
                cached=False,
            )

        assert len(tracker._session.queries) == 3

    def test_record_cached_query(self) -> None:
        """Test recording a cached query."""
        tracker = UsageTracker()

        tracker.record(
            query="Cached query",
            model="gpt-4o-mini",
            response=None,  # No response for cached queries
            cached=True,
        )

        assert len(tracker._session.queries) == 1
        query_usage = tracker._session.queries[0]
        assert query_usage.cached is True
        assert query_usage.input_tokens == 0
        assert query_usage.output_tokens == 0

    def test_get_session_summary(self) -> None:
        """Test getting formatted session summary."""
        tracker = UsageTracker()

        mock_response = Mock()
        mock_response.usage = Mock()
        mock_response.usage.prompt_tokens = 1000
        mock_response.usage.completion_tokens = 500

        tracker.record(
            query="test",
            model="gpt-4o-mini",
            response=mock_response,
            cached=False,
        )

        summary = tracker.get_session_summary()

        assert isinstance(summary, str)
        assert "Total Queries: 1" in summary
        assert "Total Tokens: 1,500" in summary

    def test_export_csv(self, tmp_path: Path) -> None:
        """Test exporting usage data to CSV."""
        tracker = UsageTracker()

        # Record some queries
        for i in range(3):
            mock_response = Mock()
            mock_response.usage = Mock()
            mock_response.usage.prompt_tokens = 100
            mock_response.usage.completion_tokens = 50

            tracker.record(
                query=f"Query {i}",
                model="gpt-4o-mini",
                response=mock_response,
                cached=False,
            )

        # Export to CSV
        csv_path = tmp_path / "usage.csv"
        tracker.export_csv(str(csv_path))

        # Verify CSV was created and has correct content
        assert csv_path.exists()

        with open(csv_path, "r") as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        assert len(rows) == 3
        assert rows[0]["query"] == "Query 0"
        assert rows[0]["model"] == "gpt-4o-mini"
        assert rows[0]["input_tokens"] == "100"
        assert rows[0]["output_tokens"] == "50"
        assert rows[0]["cached"] == "False"

    def test_export_csv_empty_session(self, tmp_path: Path) -> None:
        """Test exporting empty session creates valid CSV."""
        tracker = UsageTracker()

        csv_path = tmp_path / "empty.csv"
        tracker.export_csv(str(csv_path))

        assert csv_path.exists()

        with open(csv_path, "r") as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        # Should have header but no data rows
        assert len(rows) == 0

    def test_export_csv_with_cached_queries(self, tmp_path: Path) -> None:
        """Test CSV export includes cached queries."""
        tracker = UsageTracker()

        # Regular query
        mock_response = Mock()
        mock_response.usage = Mock()
        mock_response.usage.prompt_tokens = 100
        mock_response.usage.completion_tokens = 50

        tracker.record(
            query="Regular query",
            model="gpt-4o-mini",
            response=mock_response,
            cached=False,
        )

        # Cached query
        tracker.record(
            query="Cached query",
            model="gpt-4o-mini",
            response=None,
            cached=True,
        )

        csv_path = tmp_path / "usage.csv"
        tracker.export_csv(str(csv_path))

        with open(csv_path, "r") as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        assert len(rows) == 2
        assert rows[0]["cached"] == "False"
        assert rows[1]["cached"] == "True"
        assert rows[1]["input_tokens"] == "0"
        assert rows[1]["output_tokens"] == "0"
