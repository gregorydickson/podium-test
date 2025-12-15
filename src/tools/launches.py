"""OpenAI function-callable tool for SpaceX launch queries."""

from datetime import datetime, timezone
from typing import Any, Optional, TypedDict

from src.logging_config import get_logger

from .cache_mixin import CacheMixin
from .spacex_client import SpaceXClient
from .models import Launch, Rocket, Launchpad
from .query_builder import LaunchQueryBuilder

logger = get_logger(__name__)


class EnrichedLaunch(TypedDict):
    """Type-safe structure for enriched launch data."""

    name: str
    date_utc: str
    date_local: str
    success: bool | None
    rocket_name: str
    launchpad_name: str
    details: str | None
    flight_number: int
    upcoming: bool


LAUNCHES_TOOL_SCHEMA = {
    "type": "function",
    "function": {
        "name": "search_launches",
        "description": "Search SpaceX launches by various criteria. Use this to answer questions about past or upcoming launches, launch dates, success rates, and mission details.",
        "parameters": {
            "type": "object",
            "properties": {
                "query_type": {
                    "type": "string",
                    "enum": ["latest", "next", "by_date_range", "by_rocket", "by_name", "by_launchpad", "all_upcoming", "all_past"],
                    "description": "Type of launch query to perform"
                },
                "rocket_name": {
                    "type": "string",
                    "description": "Filter by rocket name (e.g., 'Falcon 9', 'Falcon Heavy', 'Starship')"
                },
                "mission_name": {
                    "type": "string",
                    "description": "Search for launches by mission name (partial match supported)"
                },
                "year": {
                    "type": "integer",
                    "description": "Filter launches by year"
                },
                "success_only": {
                    "type": "boolean",
                    "description": "If true, only return successful launches"
                },
                "launchpad_name": {
                    "type": "string",
                    "description": "Filter by launch site (e.g., 'Vandenberg', 'Kennedy', 'Cape Canaveral')"
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of results to return (default 10)"
                }
            },
            "required": ["query_type"]
        }
    }
}


class LaunchesTool(CacheMixin):
    """Tool for querying SpaceX launches with enriched data."""

    def __init__(self, client: SpaceXClient) -> None:
        """Initialize launches tool.

        Args:
            client: SpaceX API client
        """
        super().__init__()
        self.client = client
        self._rockets_cache: dict[str, Rocket] = {}
        self._launchpads_cache: dict[str, Launchpad] = {}

    async def warm_cache(self) -> None:
        """Load rockets and launchpads into cache."""
        logger.info("Warming launches tool cache")
        rockets = await self.client.get_rockets()
        self._rockets_cache = {r.id: r for r in rockets}

        launchpads = await self.client.get_launchpads()
        self._launchpads_cache = {lp.id: lp for lp in launchpads}
        self._cache_timestamp = datetime.now(timezone.utc)
        logger.info("Cache warmed", extra={"rockets": len(self._rockets_cache), "launchpads": len(self._launchpads_cache)})

    def _validate_query_params(self, params: dict) -> str | None:
        """Validate query parameters.

        Args:
            params: Query parameters to validate

        Returns:
            Error message if invalid, None if valid
        """
        # Validate limit parameter
        if "limit" in params:
            limit = params["limit"]
            if not isinstance(limit, int) or limit < 1 or limit > 100:
                return f"limit must be 1-100, got {limit}"

        # Validate query_type parameter
        if "query_type" in params:
            valid_query_types = {
                "latest", "next", "by_date_range", "by_rocket",
                "by_name", "by_launchpad", "all_upcoming", "all_past"
            }
            query_type = params["query_type"]
            if query_type not in valid_query_types:
                return f"Invalid query_type: {query_type}. Must be one of {valid_query_types}"

        return None

    async def execute(self, **params: Any) -> str:
        """Execute the tool and return formatted string result.

        Args:
            **params: Tool parameters including query_type and optional filters

        Returns:
            Formatted string describing the launch(es)

        Raises:
            SpaceXAPIError: If API request fails
        """
        # Validate parameters first
        validation_error = self._validate_query_params(params)
        if validation_error:
            return validation_error

        await self._ensure_cache()
        query_type = params["query_type"]
        logger.info("Executing launches query", extra={"query_type": query_type, "params": params})

        match query_type:
            case "latest":
                return await self._get_latest_launch()
            case "next":
                return await self._get_next_launch()
            case "by_date_range":
                return await self._get_by_date_range(params)
            case "by_rocket":
                return await self._get_by_rocket(params)
            case "by_name":
                return await self._get_by_name(params)
            case "by_launchpad":
                return await self._get_by_launchpad(params)
            case "all_upcoming":
                return await self._get_all_upcoming(params)
            case "all_past":
                return await self._get_all_past(params)
            case _:
                return f"Unknown query type: {query_type}"

    async def _get_latest_launch(self) -> str:
        """Get the most recent past launch."""
        builder = LaunchQueryBuilder()
        query, options = builder.upcoming(False).limit(1).build()

        launches = await self.client.query_launches(query, options)
        return self._format_results(launches)

    async def _get_next_launch(self) -> str:
        """Get the next upcoming launch."""
        builder = LaunchQueryBuilder()
        query, options = builder.upcoming(True).sort_ascending().limit(1).build()

        launches = await self.client.query_launches(query, options)
        return self._format_results(launches)

    async def _get_by_date_range(self, params: dict) -> str:
        """Get launches by date range or year."""
        builder = LaunchQueryBuilder()

        if "year" in params:
            year = params["year"]
            start = f"{year}-01-01T00:00:00.000Z"
            end = f"{year}-12-31T23:59:59.999Z"
            builder.date_range(start, end)

        if params.get("success_only"):
            builder.successful()

        limit = params.get("limit", 10)
        builder.limit(limit)

        query, options = builder.build()
        launches = await self.client.query_launches(query, options)
        return self._format_results(launches)

    async def _get_by_rocket(self, params: dict) -> str:
        """Get launches by rocket name."""
        rocket_name = params.get("rocket_name", "")
        rocket_id = self._find_rocket_id(rocket_name)

        if not rocket_id:
            return f"Rocket not found: {rocket_name}"

        builder = LaunchQueryBuilder()
        builder.by_rocket(rocket_id)

        if params.get("success_only"):
            builder.successful()

        limit = params.get("limit", 10)
        builder.limit(limit)

        query, options = builder.build()
        launches = await self.client.query_launches(query, options)
        return self._format_results(launches)

    async def _get_by_name(self, params: dict) -> str:
        """Get launches by mission name (partial match)."""
        mission_name = params.get("mission_name", "")

        query = {
            "name": {"$regex": mission_name, "$options": "i"}
        }

        if params.get("success_only"):
            query["success"] = True

        limit = params.get("limit", 10)
        options = {"sort": {"date_utc": "desc"}, "limit": limit}

        launches = await self.client.query_launches(query, options)
        return self._format_results(launches)

    async def _get_by_launchpad(self, params: dict) -> str:
        """Get launches by launchpad name."""
        launchpad_name = params.get("launchpad_name", "")
        launchpad_id = self._find_launchpad_id(launchpad_name)

        if not launchpad_id:
            return f"Launchpad not found: {launchpad_name}"

        query = {"launchpad": launchpad_id}

        if params.get("success_only"):
            query["success"] = True

        limit = params.get("limit", 10)
        options = {"sort": {"date_utc": "desc"}, "limit": limit}

        launches = await self.client.query_launches(query, options)
        return self._format_results(launches)

    async def _get_all_upcoming(self, params: dict) -> str:
        """Get all upcoming launches."""
        query = {"upcoming": True}

        if params.get("success_only"):
            query["success"] = True

        limit = params.get("limit", 10)
        options = {"sort": {"date_utc": "asc"}, "limit": limit}

        launches = await self.client.query_launches(query, options)
        return self._format_results(launches)

    async def _get_all_past(self, params: dict) -> str:
        """Get all past launches."""
        builder = LaunchQueryBuilder()
        builder.upcoming(False)

        if params.get("success_only"):
            builder.successful()

        limit = params.get("limit", 10)
        builder.limit(limit)

        query, options = builder.build()
        launches = await self.client.query_launches(query, options)
        return self._format_results(launches)

    def _find_rocket_id(self, rocket_name: str) -> Optional[str]:
        """Find rocket ID by name (case-insensitive partial match)."""
        rocket_name_lower = rocket_name.lower()
        return next(
            (r.id for r in self._rockets_cache.values()
             if rocket_name_lower in r.name.lower()),
            None
        )

    def _find_launchpad_id(self, launchpad_name: str) -> Optional[str]:
        """Find launchpad ID by name (case-insensitive partial match)."""
        name_lower = launchpad_name.lower()
        return next(
            (lp.id for lp in self._launchpads_cache.values()
             if name_lower in lp.name.lower()
             or name_lower in lp.full_name.lower()
             or name_lower in lp.locality.lower()),
            None
        )

    def _format_launch(self, launch_data: EnrichedLaunch) -> str:
        """Format single launch for LLM consumption.

        Args:
            launch_data: Enriched launch dictionary

        Returns:
            Formatted string describing the launch
        """
        status = "Upcoming"
        if launch_data["success"] is True:
            status = "Successful"
        elif launch_data["success"] is False:
            status = "Failed"

        details = launch_data.get("details") or "No details available"

        return f"""Mission: {launch_data['name']}
Date: {launch_data['date_local']}
Rocket: {launch_data['rocket_name']}
Launch Site: {launch_data['launchpad_name']}
Status: {status}
Details: {details}"""

    def _format_results(self, launches: list[Launch]) -> str:
        """Format multiple launches for LLM consumption.

        Args:
            launches: List of Launch objects

        Returns:
            Formatted string describing all launches
        """
        if not launches:
            logger.debug("No launches found")
            return "No launches found matching the criteria."

        logger.debug("Formatting launches", extra={"count": len(launches)})
        formatted_launches = []
        for launch in launches:
            enriched = self._enrich_launch(launch)
            formatted_launches.append(self._format_launch(enriched))

        if len(launches) == 1:
            return formatted_launches[0]

        # Multiple launches - add separators
        result = f"Found {len(launches)} launches:\n\n"
        result += "\n---\n".join(formatted_launches)
        return result

    def _enrich_launch(self, launch: Launch) -> EnrichedLaunch:
        """Add rocket and launchpad names to launch data.

        Args:
            launch: Launch object

        Returns:
            EnrichedLaunch with rocket and launchpad names resolved
        """
        rocket = self._rockets_cache.get(launch.rocket)
        launchpad = self._launchpads_cache.get(launch.launchpad)

        return EnrichedLaunch(
            name=launch.name,
            date_utc=launch.date_utc,
            date_local=launch.date_local,
            success=launch.success,
            rocket_name=rocket.name if rocket else "Unknown",
            launchpad_name=launchpad.full_name if launchpad else "Unknown",
            details=launch.details,
            flight_number=launch.flight_number,
            upcoming=launch.upcoming,
        )
