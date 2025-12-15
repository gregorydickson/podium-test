"""Unit tests for ResultCompressor."""

import pytest

from src.tools.result_compressor import ResultCompressor


class TestResultCompressor:
    """Test result compression for reducing token usage."""

    @pytest.fixture
    def compressor(self) -> ResultCompressor:
        """Create a ResultCompressor instance."""
        return ResultCompressor()

    def test_small_result_not_compressed(self, compressor: ResultCompressor) -> None:
        """Results under threshold should pass through unchanged."""
        small_result = "Mission: Test\nDate: 2024-01-01\nStatus: Success"

        assert not compressor.should_compress(small_result)
        assert compressor.compress(small_result, "search_launches") == small_result

    def test_should_compress_threshold(self, compressor: ResultCompressor) -> None:
        """Results over COMPRESSION_THRESHOLD should be flagged for compression."""
        # Create result just over threshold (2000 chars)
        large_result = "x" * 2001

        assert compressor.should_compress(large_result)

    def test_should_not_compress_at_threshold(self, compressor: ResultCompressor) -> None:
        """Results exactly at threshold should not be compressed."""
        at_threshold = "x" * 2000

        assert not compressor.should_compress(at_threshold)

    def test_large_launch_list_compressed(self, compressor: ResultCompressor) -> None:
        """Large launch lists should be compressed to top 3 + summary."""
        # Create a result with 10 launches (each ~300 chars, with longer details to exceed threshold)
        launches = []
        for i in range(10):
            launches.append(f"""Mission: Launch {i}
Date: 2024-01-{i+1:02d}T00:00:00-05:00
Rocket: Falcon 9
Launch Site: Kennedy Space Center
Status: Successful
Details: This is launch number {i} with some details about the mission. Adding more text to make each launch longer so we exceed the compression threshold. More details about the payload, trajectory, and mission objectives go here.""")

        large_result = f"Found 10 launches:\n\n" + "\n---\n".join(launches)

        assert len(large_result) > compressor.COMPRESSION_THRESHOLD

        compressed = compressor.compress(large_result, "search_launches")

        # Should contain first 3 launches
        assert "Launch 0" in compressed
        assert "Launch 1" in compressed
        assert "Launch 2" in compressed

        # Should summarize the rest
        assert "7 more launches" in compressed or "7 additional" in compressed

        # Should be smaller than original
        assert len(compressed) < len(large_result)
        assert len(compressed) <= compressor.TARGET_SIZE * 2  # Allow some flexibility

    def test_rocket_info_compressed(self, compressor: ResultCompressor) -> None:
        """Rocket info should preserve specs but truncate descriptions."""
        # Create a rocket with very long description (exceed 2000 char threshold)
        long_description = "x" * 2000
        rocket_info = f"""Rocket: Falcon 9
Type: orbital
Status: Active
Stages: 2
Boosters: 0
Cost per Launch: $67,000,000
Success Rate: 98%
First Flight: 2010-06-04

Description: {long_description}"""

        assert len(rocket_info) > compressor.COMPRESSION_THRESHOLD

        compressed = compressor.compress(rocket_info, "get_rocket_info")

        # Should preserve key specs
        assert "Falcon 9" in compressed
        assert "98%" in compressed
        assert "$67,000,000" in compressed

        # Description should be truncated
        assert len(compressed) < len(rocket_info)

    def test_compressed_result_contains_key_data(self, compressor: ResultCompressor) -> None:
        """Compressed launch results should retain most important information."""
        # Create realistic multi-launch result
        launches = []
        for i in range(5):
            launches.append(f"""Mission: Starlink Group {i}
Date: 2024-0{i+1}-15T10:30:00-05:00
Rocket: Falcon 9
Launch Site: Cape Canaveral Space Force Station
Status: Successful
Details: Launch of 60 Starlink satellites to low Earth orbit. Booster B106{i} completed its {i+1}th flight.""")

        result = f"Found 5 launches:\n\n" + "\n---\n".join(launches)

        compressed = compressor.compress(result, "search_launches")

        # Should contain total count
        assert "5" in compressed

        # Should contain first few launches
        assert "Starlink Group 0" in compressed

    def test_generic_compression_fallback(self, compressor: ResultCompressor) -> None:
        """Unknown tool types should use generic truncation."""
        large_result = "x" * 3000

        compressed = compressor.compress(large_result, "unknown_tool")

        # Should be truncated
        assert len(compressed) <= compressor.TARGET_SIZE + 50  # Small buffer for truncation marker

        # Should have truncation indicator
        assert "[truncated]" in compressed or "..." in compressed

    def test_compression_stats_logged(self, compressor: ResultCompressor) -> None:
        """Compression should return reduced size for logging."""
        large_result = "x" * 3000

        compressed = compressor.compress(large_result, "search_launches")

        # Verify compression happened
        assert len(compressed) < len(large_result)
