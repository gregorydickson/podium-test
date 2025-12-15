"""OpenAI function-callable tool for rocket queries and comparisons."""

from datetime import datetime, timezone
from typing import Any, Optional

from src.logging_config import get_logger

from .cache_mixin import CacheMixin
from .models import Rocket
from .spacex_client import SpaceXClient

logger = get_logger(__name__)


ROCKETS_TOOL_SCHEMA = {
    "type": "function",
    "function": {
        "name": "get_rocket_info",
        "description": "Get information about SpaceX rockets. Use this to answer questions about rocket specifications, capabilities, and comparisons.",
        "parameters": {
            "type": "object",
            "properties": {
                "query_type": {
                    "type": "string",
                    "enum": ["single", "compare", "list_all", "active_only"],
                    "description": "Type of rocket query",
                },
                "rocket_name": {
                    "type": "string",
                    "description": "Name of rocket (e.g., 'Falcon 9', 'Falcon Heavy', 'Starship')",
                },
                "compare_rockets": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of rocket names to compare (for query_type='compare')",
                },
            },
            "required": ["query_type"],
        },
    },
}


class RocketsTool(CacheMixin):
    """Tool for querying and comparing SpaceX rockets."""

    def __init__(self, client: SpaceXClient) -> None:
        """Initialize the rockets tool.

        Args:
            client: SpaceX API client
        """
        super().__init__()
        self.client = client
        self._rockets: list[Rocket] = []

    async def warm_cache(self) -> None:
        """Load rockets into cache."""
        logger.info("Warming rockets tool cache")
        self._rockets = await self.client.get_rockets()
        self._cache_timestamp = datetime.now(timezone.utc)
        logger.info("Cache warmed", extra={"rockets": len(self._rockets)})

    def _validate_query_params(self, params: dict) -> str | None:
        """Validate query parameters.

        Args:
            params: Query parameters to validate

        Returns:
            Error message if invalid, None if valid
        """
        # Validate query_type parameter
        valid_query_types = {"single", "compare", "list_all", "active_only"}
        query_type = params.get("query_type")
        if query_type is None:
            return "query_type is required"
        if query_type not in valid_query_types:
            return f"Invalid query_type: {query_type}. Must be one of {valid_query_types}"

        # Validate required parameters for specific query types
        if query_type == "single" and not params.get("rocket_name"):
            return "rocket_name is required for query_type='single'"
        if query_type == "compare" and not params.get("compare_rockets"):
            return "compare_rockets is required for query_type='compare'"

        return None

    async def execute(self, **params: Any) -> str:
        """Execute the rocket query.

        Args:
            **params: Query parameters matching ROCKETS_TOOL_SCHEMA

        Returns:
            Formatted string response
        """
        # Validate parameters first
        validation_error = self._validate_query_params(params)
        if validation_error:
            return validation_error

        await self._ensure_cache()
        query_type = params["query_type"]
        logger.info("Executing rockets query", extra={"query_type": query_type, "params": params})

        match query_type:
            case "single":
                return await self._get_single_rocket(params.get("rocket_name", ""))
            case "compare":
                return await self._compare_rockets(params.get("compare_rockets", []))
            case "list_all":
                return await self._list_all_rockets()
            case "active_only":
                return await self._list_active_rockets()
            case _:
                return f"Unknown query type: {query_type}"

    async def _get_single_rocket(self, name: str) -> str:
        """Get details about a specific rocket.

        Args:
            name: Rocket name (supports fuzzy matching)

        Returns:
            Formatted rocket details
        """
        rocket = self._find_rocket_by_name(name)

        if rocket is None:
            return f"Rocket '{name}' not found. Available rockets: {', '.join(r.name for r in self._rockets)}"

        return self._format_rocket(rocket)

    async def _compare_rockets(self, names: list[str]) -> str:
        """Compare multiple rockets side-by-side.

        Args:
            names: List of rocket names to compare

        Returns:
            Formatted comparison table
        """
        # Single pass to get all results
        found = [(name, self._find_rocket_by_name(name)) for name in names]

        # Partition into two lists based on condition
        rockets = [r for _, r in found if r is not None]
        missing = [name for name, r in found if r is None]

        if missing:
            return f"Rocket(s) not found: {', '.join(missing)}. Available rockets: {', '.join(r.name for r in self._rockets)}"

        if len(rockets) < 2:
            return "Please provide at least 2 rockets to compare."

        return self._format_comparison(rockets)

    async def _list_all_rockets(self) -> str:
        """List all rockets.

        Returns:
            Formatted list of all rockets
        """
        lines = ["SpaceX Rockets:\n"]

        for rocket in self._rockets:
            status = "Active" if rocket.active else "Retired"
            lines.append(
                f"- {rocket.name} ({status}) - {rocket.type}, ${rocket.cost_per_launch:,}/launch"
            )

        return "\n".join(lines)

    async def _list_active_rockets(self) -> str:
        """List only active rockets.

        Returns:
            Formatted list of active rockets
        """
        active_rockets = [r for r in self._rockets if r.active]

        if not active_rockets:
            return "No active rockets found."

        lines = ["Active SpaceX Rockets:\n"]

        for rocket in active_rockets:
            lines.append(
                f"- {rocket.name} - {rocket.type}, ${rocket.cost_per_launch:,}/launch"
            )

        return "\n".join(lines)

    def _find_rocket_by_name(self, name: str) -> Optional[Rocket]:
        """Fuzzy match rocket by name.

        Args:
            name: Rocket name (case-insensitive, supports partial match)

        Returns:
            Matching Rocket or None
        """
        name_lower = name.lower()
        return next(
            (r for r in self._rockets if name_lower in r.name.lower()),
            None
        )

    def _format_rocket(self, rocket: Rocket) -> str:
        """Format a single rocket's details.

        Args:
            rocket: Rocket to format

        Returns:
            Formatted rocket information
        """
        return f"""Rocket: {rocket.name}
Type: {rocket.type}
Status: {'Active' if rocket.active else 'Retired'}
Stages: {rocket.stages}
Boosters: {rocket.boosters}
Cost per Launch: ${rocket.cost_per_launch:,}
Success Rate: {rocket.success_rate_pct}%
First Flight: {rocket.first_flight}

Description: {rocket.description}"""

    def _format_comparison(self, rockets: list[Rocket]) -> str:
        """Format a side-by-side comparison of rockets.

        Args:
            rockets: List of rockets to compare

        Returns:
            Formatted comparison table
        """
        headers = ["Attribute"] + [r.name for r in rockets]

        rows = [
            ["Type"] + [r.type for r in rockets],
            ["Active"] + ["Yes" if r.active else "No" for r in rockets],
            ["Stages"] + [str(r.stages) for r in rockets],
            ["Boosters"] + [str(r.boosters) for r in rockets],
            ["Cost/Launch"] + [f"${r.cost_per_launch:,}" for r in rockets],
            ["Success Rate"] + [f"{r.success_rate_pct}%" for r in rockets],
            ["First Flight"] + [r.first_flight for r in rockets],
        ]

        # Calculate column widths using list comprehension
        all_rows = [headers] + rows
        col_widths = [
            max(len(row[i]) for row in all_rows)
            for i in range(len(headers))
        ]

        # Format table
        lines = []

        # Header
        header_line = " | ".join(
            headers[i].ljust(col_widths[i]) for i in range(len(headers))
        )
        lines.append(header_line)
        lines.append("-" * len(header_line))

        # Rows
        for row in rows:
            row_line = " | ".join(
                row[i].ljust(col_widths[i]) for i in range(len(row))
            )
            lines.append(row_line)

        return "\n".join(lines)
