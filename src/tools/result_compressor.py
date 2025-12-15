"""Result compression to reduce token usage."""

import re
from typing import Literal

from src.logging_config import get_logger

logger = get_logger(__name__)

ToolName = Literal["search_launches", "get_rocket_info"]


class ResultCompressor:
    """Compress tool results to reduce token usage."""

    # Threshold for compression (characters)
    COMPRESSION_THRESHOLD: int = 2000

    # Target size after compression
    TARGET_SIZE: int = 800

    def should_compress(self, result: str) -> bool:
        """Check if result exceeds compression threshold.

        Args:
            result: Tool execution result string

        Returns:
            True if result should be compressed, False otherwise
        """
        return len(result) > self.COMPRESSION_THRESHOLD

    def compress(self, result: str, tool_name: str) -> str:
        """Compress result while preserving key information.

        Strategy by tool type:
        - search_launches: Keep latest N launches, summarize rest
        - get_rocket_info: Keep key specs, trim descriptions

        Args:
            result: Tool execution result to compress
            tool_name: Name of the tool that generated this result

        Returns:
            Compressed result string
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
        """Keep first 3 launches in detail, summarize rest.

        Args:
            result: Launch search result

        Returns:
            Compressed result with top 3 launches + summary
        """
        # Check if this is a multi-launch result
        if "Found" in result and "launches:" in result:
            # Extract total count
            count_match = re.search(r"Found (\d+) launches:", result)
            if not count_match:
                return self._generic_compress(result)

            total_count = int(count_match.group(1))

            # Split launches by separator
            parts = result.split("\n---\n")

            if len(parts) <= 4:  # Header + 3 launches = 4 parts
                # Already small enough
                return result

            # Keep header and first 3 launches
            compressed_parts = parts[:4]  # Header + first 3 launches

            # Add summary for remaining launches
            remaining = total_count - 3
            if remaining > 0:
                compressed_parts.append(
                    f"\n...and {remaining} additional launches (showing top 3 for brevity)"
                )

            return "\n---\n".join(compressed_parts)

        # Single launch or different format - use generic compression
        return self._generic_compress(result)

    def _compress_rocket_info(self, result: str) -> str:
        """Keep specs, trim long descriptions.

        Args:
            result: Rocket info result

        Returns:
            Compressed rocket info with truncated descriptions
        """
        # Find the description section
        desc_match = re.search(r"Description: (.+)", result, re.DOTALL)

        if not desc_match:
            # No description found, return as-is or generic compress
            return result if len(result) <= self.TARGET_SIZE else self._generic_compress(result)

        description = desc_match.group(1)

        # If description is long, truncate it
        if len(description) > 100:
            truncated_desc = description[:100] + "... [truncated]"
            compressed = result.replace(
                f"Description: {description}",
                f"Description: {truncated_desc}"
            )
            return compressed

        # Description is short, use generic compression if still too long
        return result if len(result) <= self.TARGET_SIZE else self._generic_compress(result)

    def _generic_compress(self, result: str) -> str:
        """Truncate with ellipsis, preserving structure.

        Args:
            result: Result to compress

        Returns:
            Truncated result with indicator
        """
        if len(result) <= self.TARGET_SIZE:
            return result

        # Truncate to target size and add indicator
        truncated = result[:self.TARGET_SIZE]

        # Try to truncate at a newline to preserve structure
        last_newline = truncated.rfind("\n")
        if last_newline > self.TARGET_SIZE * 0.8:  # If newline is in last 20%
            truncated = truncated[:last_newline]

        return truncated + "\n\n... [truncated for brevity]"
