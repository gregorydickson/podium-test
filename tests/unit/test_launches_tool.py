"""Unit tests for launches tool."""

import pytest
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock

from src.tools.launches import LaunchesTool, LAUNCHES_TOOL_SCHEMA
from src.tools.models import Launch, Rocket, Launchpad
from src.tools.spacex_client import SpaceXClient
from src.tools.exceptions import SpaceXAPIError


class TestLaunchesToolSchema:
    """Test the OpenAI function schema definition."""

    def test_schema_structure(self) -> None:
        """Test schema has required OpenAI format."""
        assert LAUNCHES_TOOL_SCHEMA["type"] == "function"
        assert "function" in LAUNCHES_TOOL_SCHEMA
        assert "name" in LAUNCHES_TOOL_SCHEMA["function"]
        assert "description" in LAUNCHES_TOOL_SCHEMA["function"]
        assert "parameters" in LAUNCHES_TOOL_SCHEMA["function"]

    def test_schema_function_name(self) -> None:
        """Test function name is correct."""
        assert LAUNCHES_TOOL_SCHEMA["function"]["name"] == "search_launches"

    def test_schema_has_query_type(self) -> None:
        """Test query_type parameter exists and is required."""
        params = LAUNCHES_TOOL_SCHEMA["function"]["parameters"]
        assert "query_type" in params["properties"]
        assert "query_type" in params["required"]

    def test_schema_query_type_enum(self) -> None:
        """Test query_type has expected values."""
        query_type = LAUNCHES_TOOL_SCHEMA["function"]["parameters"]["properties"]["query_type"]
        expected_types = [
            "latest", "next", "by_date_range", "by_rocket",
            "by_name", "by_launchpad", "all_upcoming", "all_past"
        ]
        assert set(query_type["enum"]) == set(expected_types)

    def test_schema_optional_parameters(self) -> None:
        """Test optional parameters are defined."""
        props = LAUNCHES_TOOL_SCHEMA["function"]["parameters"]["properties"]
        assert "rocket_name" in props
        assert "mission_name" in props
        assert "year" in props
        assert "success_only" in props
        assert "launchpad_name" in props
        assert "limit" in props


class TestLaunchesTool:
    """Test LaunchesTool class functionality."""

    @pytest.fixture
    def mock_client(self) -> SpaceXClient:
        """Create a mock SpaceX client."""
        client = MagicMock(spec=SpaceXClient)
        client.query_launches = AsyncMock()
        client.get_rockets = AsyncMock()
        client.get_launchpads = AsyncMock()
        return client

    @pytest.fixture
    def sample_rockets(self) -> list[Rocket]:
        """Create sample rocket data."""
        return [
            Rocket(
                id="r1",
                name="Falcon 9",
                type="rocket",
                active=True,
                stages=2,
                boosters=0,
                cost_per_launch=50000000,
                success_rate_pct=98.0,
                first_flight="2010-06-04",
                description="Two-stage rocket"
            ),
            Rocket(
                id="r2",
                name="Falcon Heavy",
                type="rocket",
                active=True,
                stages=2,
                boosters=2,
                cost_per_launch=90000000,
                success_rate_pct=100.0,
                first_flight="2018-02-06",
                description="Heavy-lift rocket"
            )
        ]

    @pytest.fixture
    def sample_launchpads(self) -> list[Launchpad]:
        """Create sample launchpad data."""
        return [
            Launchpad(
                id="p1",
                name="VAFB SLC 4E",
                full_name="Vandenberg Air Force Base Space Launch Complex 4E",
                locality="Vandenberg",
                region="California",
                latitude=34.632093,
                longitude=-120.610829,
                launch_attempts=100,
                launch_successes=98
            ),
            Launchpad(
                id="p2",
                name="KSC LC 39A",
                full_name="Kennedy Space Center Historic Launch Complex 39A",
                locality="Cape Canaveral",
                region="Florida",
                latitude=28.608389,
                longitude=-80.604333,
                launch_attempts=200,
                launch_successes=195
            )
        ]

    @pytest.fixture
    def sample_launch(self) -> Launch:
        """Create sample launch data."""
        return Launch(
            id="l1",
            name="Starlink-123",
            date_utc=datetime(2024, 12, 14, 10, 0, 0),
            date_local="2024-12-14T10:00:00-05:00",
            success=True,
            rocket="r1",
            launchpad="p2",
            details="Successful Starlink deployment",
            flight_number=123,
            upcoming=False
        )

    @pytest.mark.asyncio
    async def test_tool_initialization(self, mock_client: SpaceXClient) -> None:
        """Test tool initializes with empty caches."""
        tool = LaunchesTool(mock_client)

        assert tool.client == mock_client
        assert tool._rockets_cache == {}
        assert tool._launchpads_cache == {}

    @pytest.mark.asyncio
    async def test_warm_cache(
        self,
        mock_client: SpaceXClient,
        sample_rockets: list[Rocket],
        sample_launchpads: list[Launchpad]
    ) -> None:
        """Test cache warming loads rockets and launchpads."""
        mock_client.get_rockets.return_value = sample_rockets
        mock_client.get_launchpads.return_value = sample_launchpads

        tool = LaunchesTool(mock_client)
        await tool.warm_cache()

        assert len(tool._rockets_cache) == 2
        assert "r1" in tool._rockets_cache
        assert "r2" in tool._rockets_cache
        assert len(tool._launchpads_cache) == 2
        assert "p1" in tool._launchpads_cache
        assert "p2" in tool._launchpads_cache

    @pytest.mark.asyncio
    async def test_execute_latest_launch(
        self,
        mock_client: SpaceXClient,
        sample_launch: Launch,
        sample_rockets: list[Rocket],
        sample_launchpads: list[Launchpad]
    ) -> None:
        """Test getting latest launch."""
        mock_client.query_launches.return_value = [sample_launch]
        mock_client.get_rockets.return_value = sample_rockets
        mock_client.get_launchpads.return_value = sample_launchpads

        tool = LaunchesTool(mock_client)
        await tool.warm_cache()

        result = await tool.execute(query_type="latest")

        assert "Starlink-123" in result
        assert "Falcon 9" in result
        assert "Kennedy Space Center" in result or "KSC LC 39A" in result
        assert "Successful" in result

    @pytest.mark.asyncio
    async def test_execute_next_launch(
        self,
        mock_client: SpaceXClient,
        sample_rockets: list[Rocket],
        sample_launchpads: list[Launchpad]
    ) -> None:
        """Test getting next upcoming launch."""
        upcoming_launch = Launch(
            id="l2",
            name="Crew-10",
            date_utc=datetime(2025, 1, 15, 9, 0, 0),
            date_local="2025-01-15T04:00:00-05:00",
            success=None,
            rocket="r1",
            launchpad="p2",
            details="Commercial crew mission",
            flight_number=200,
            upcoming=True
        )

        mock_client.query_launches.return_value = [upcoming_launch]
        mock_client.get_rockets.return_value = sample_rockets
        mock_client.get_launchpads.return_value = sample_launchpads

        tool = LaunchesTool(mock_client)
        await tool.warm_cache()

        result = await tool.execute(query_type="next")

        assert "Crew-10" in result
        assert "Upcoming" in result

    @pytest.mark.asyncio
    async def test_execute_by_rocket(
        self,
        mock_client: SpaceXClient,
        sample_launch: Launch,
        sample_rockets: list[Rocket],
        sample_launchpads: list[Launchpad]
    ) -> None:
        """Test filtering by rocket name."""
        mock_client.query_launches.return_value = [sample_launch]
        mock_client.get_rockets.return_value = sample_rockets
        mock_client.get_launchpads.return_value = sample_launchpads

        tool = LaunchesTool(mock_client)
        await tool.warm_cache()

        result = await tool.execute(query_type="by_rocket", rocket_name="Falcon 9", limit=5)

        assert "Starlink-123" in result
        mock_client.query_launches.assert_called_once()
        query, options = mock_client.query_launches.call_args[0]
        assert query["rocket"] == "r1"
        assert options["limit"] == 5

    @pytest.mark.asyncio
    async def test_execute_by_year(
        self,
        mock_client: SpaceXClient,
        sample_launch: Launch,
        sample_rockets: list[Rocket],
        sample_launchpads: list[Launchpad]
    ) -> None:
        """Test filtering by year."""
        mock_client.query_launches.return_value = [sample_launch]
        mock_client.get_rockets.return_value = sample_rockets
        mock_client.get_launchpads.return_value = sample_launchpads

        tool = LaunchesTool(mock_client)
        await tool.warm_cache()

        result = await tool.execute(query_type="by_date_range", year=2024)

        mock_client.query_launches.assert_called_once()
        query, _ = mock_client.query_launches.call_args[0]
        assert "date_utc" in query
        assert "$gte" in query["date_utc"]
        assert "2024" in query["date_utc"]["$gte"]

    @pytest.mark.asyncio
    async def test_execute_success_only(
        self,
        mock_client: SpaceXClient,
        sample_launch: Launch,
        sample_rockets: list[Rocket],
        sample_launchpads: list[Launchpad]
    ) -> None:
        """Test filtering for successful launches only."""
        mock_client.query_launches.return_value = [sample_launch]
        mock_client.get_rockets.return_value = sample_rockets
        mock_client.get_launchpads.return_value = sample_launchpads

        tool = LaunchesTool(mock_client)
        await tool.warm_cache()

        result = await tool.execute(query_type="all_past", success_only=True)

        mock_client.query_launches.assert_called_once()
        query, _ = mock_client.query_launches.call_args[0]
        assert query["success"] is True

    @pytest.mark.asyncio
    async def test_execute_by_launchpad(
        self,
        mock_client: SpaceXClient,
        sample_launch: Launch,
        sample_rockets: list[Rocket],
        sample_launchpads: list[Launchpad]
    ) -> None:
        """Test filtering by launchpad name."""
        mock_client.query_launches.return_value = [sample_launch]
        mock_client.get_rockets.return_value = sample_rockets
        mock_client.get_launchpads.return_value = sample_launchpads

        tool = LaunchesTool(mock_client)
        await tool.warm_cache()

        result = await tool.execute(query_type="by_launchpad", launchpad_name="Kennedy")

        mock_client.query_launches.assert_called_once()
        query, _ = mock_client.query_launches.call_args[0]
        assert query["launchpad"] == "p2"

    @pytest.mark.asyncio
    async def test_execute_by_name(
        self,
        mock_client: SpaceXClient,
        sample_launch: Launch,
        sample_rockets: list[Rocket],
        sample_launchpads: list[Launchpad]
    ) -> None:
        """Test searching by mission name."""
        mock_client.query_launches.return_value = [sample_launch]
        mock_client.get_rockets.return_value = sample_rockets
        mock_client.get_launchpads.return_value = sample_launchpads

        tool = LaunchesTool(mock_client)
        await tool.warm_cache()

        result = await tool.execute(query_type="by_name", mission_name="Starlink")

        assert "Starlink-123" in result
        mock_client.query_launches.assert_called_once()
        query, _ = mock_client.query_launches.call_args[0]
        assert "name" in query
        assert "$regex" in query["name"]

    @pytest.mark.asyncio
    async def test_execute_no_results(
        self,
        mock_client: SpaceXClient,
        sample_rockets: list[Rocket],
        sample_launchpads: list[Launchpad]
    ) -> None:
        """Test handling when no launches are found."""
        mock_client.query_launches.return_value = []
        mock_client.get_rockets.return_value = sample_rockets
        mock_client.get_launchpads.return_value = sample_launchpads

        tool = LaunchesTool(mock_client)
        await tool.warm_cache()

        result = await tool.execute(query_type="latest")

        assert "No launches found" in result or "not found" in result.lower()

    @pytest.mark.asyncio
    async def test_execute_multiple_results(
        self,
        mock_client: SpaceXClient,
        sample_rockets: list[Rocket],
        sample_launchpads: list[Launchpad]
    ) -> None:
        """Test formatting multiple launches."""
        launches = [
            Launch(
                id=f"l{i}",
                name=f"Launch-{i}",
                date_utc=datetime(2024, 12, i, 10, 0, 0),
                date_local=f"2024-12-{i:02d}T10:00:00",
                success=True,
                rocket="r1",
                launchpad="p1",
                details=f"Launch {i}",
                flight_number=i,
                upcoming=False
            )
            for i in range(1, 4)
        ]

        mock_client.query_launches.return_value = launches
        mock_client.get_rockets.return_value = sample_rockets
        mock_client.get_launchpads.return_value = sample_launchpads

        tool = LaunchesTool(mock_client)
        await tool.warm_cache()

        result = await tool.execute(query_type="all_past", limit=3)

        assert "Launch-1" in result
        assert "Launch-2" in result
        assert "Launch-3" in result

    @pytest.mark.asyncio
    async def test_cache_usage(
        self,
        mock_client: SpaceXClient,
        sample_launch: Launch,
        sample_rockets: list[Rocket],
        sample_launchpads: list[Launchpad]
    ) -> None:
        """Test that cache is used and API calls are minimized."""
        mock_client.query_launches.return_value = [sample_launch]
        mock_client.get_rockets.return_value = sample_rockets
        mock_client.get_launchpads.return_value = sample_launchpads

        tool = LaunchesTool(mock_client)
        await tool.warm_cache()

        # Execute multiple queries
        await tool.execute(query_type="latest")
        await tool.execute(query_type="next")

        # Rockets and launchpads should only be fetched once during warm_cache
        assert mock_client.get_rockets.call_count == 1
        assert mock_client.get_launchpads.call_count == 1

    @pytest.mark.asyncio
    async def test_error_handling(
        self,
        mock_client: SpaceXClient,
        sample_rockets: list[Rocket],
        sample_launchpads: list[Launchpad]
    ) -> None:
        """Test error handling when API fails."""
        mock_client.query_launches.side_effect = SpaceXAPIError("API error")
        mock_client.get_rockets.return_value = sample_rockets
        mock_client.get_launchpads.return_value = sample_launchpads

        tool = LaunchesTool(mock_client)
        await tool.warm_cache()

        with pytest.raises(SpaceXAPIError):
            await tool.execute(query_type="latest")

    @pytest.mark.asyncio
    async def test_format_failed_launch(
        self,
        mock_client: SpaceXClient,
        sample_rockets: list[Rocket],
        sample_launchpads: list[Launchpad]
    ) -> None:
        """Test formatting of failed launch."""
        failed_launch = Launch(
            id="l_fail",
            name="Failed Mission",
            date_utc=datetime(2020, 1, 1, 10, 0, 0),
            date_local="2020-01-01T10:00:00",
            success=False,
            rocket="r1",
            launchpad="p1",
            details="Engine failure",
            flight_number=50,
            upcoming=False
        )

        mock_client.query_launches.return_value = [failed_launch]
        mock_client.get_rockets.return_value = sample_rockets
        mock_client.get_launchpads.return_value = sample_launchpads

        tool = LaunchesTool(mock_client)
        await tool.warm_cache()

        result = await tool.execute(query_type="latest")

        assert "Failed" in result
        assert "Failed Mission" in result

    @pytest.mark.asyncio
    async def test_format_no_details(
        self,
        mock_client: SpaceXClient,
        sample_rockets: list[Rocket],
        sample_launchpads: list[Launchpad]
    ) -> None:
        """Test formatting launch with no details."""
        launch_no_details = Launch(
            id="l_no_details",
            name="Mystery Launch",
            date_utc=datetime(2024, 1, 1, 10, 0, 0),
            date_local="2024-01-01T10:00:00",
            success=True,
            rocket="r1",
            launchpad="p1",
            details=None,
            flight_number=99,
            upcoming=False
        )

        mock_client.query_launches.return_value = [launch_no_details]
        mock_client.get_rockets.return_value = sample_rockets
        mock_client.get_launchpads.return_value = sample_launchpads

        tool = LaunchesTool(mock_client)
        await tool.warm_cache()

        result = await tool.execute(query_type="latest")

        assert "Mystery Launch" in result
        assert "No details available" in result or "details" not in result.lower()

    @pytest.mark.asyncio
    async def test_cache_ttl_initialization(
        self,
        mock_client: SpaceXClient
    ) -> None:
        """Test cache TTL is initialized correctly."""
        tool = LaunchesTool(mock_client)

        assert tool.CACHE_TTL_SECONDS == 3600  # 1 hour default
        assert tool._cache_timestamp is None

    @pytest.mark.asyncio
    async def test_cache_valid_after_warm_cache(
        self,
        mock_client: SpaceXClient,
        sample_rockets: list[Rocket],
        sample_launchpads: list[Launchpad]
    ) -> None:
        """Test cache is valid immediately after warming."""
        mock_client.get_rockets.return_value = sample_rockets
        mock_client.get_launchpads.return_value = sample_launchpads

        tool = LaunchesTool(mock_client)
        await tool.warm_cache()

        assert tool._is_cache_valid() is True
        assert tool._cache_timestamp is not None

    @pytest.mark.asyncio
    async def test_cache_expires_after_ttl(
        self,
        mock_client: SpaceXClient,
        sample_rockets: list[Rocket],
        sample_launchpads: list[Launchpad]
    ) -> None:
        """Test cache expires after TTL period."""
        from datetime import timezone, timedelta

        mock_client.get_rockets.return_value = sample_rockets
        mock_client.get_launchpads.return_value = sample_launchpads

        tool = LaunchesTool(mock_client)
        await tool.warm_cache()

        # Manually set timestamp to 2 hours ago (past TTL)
        tool._cache_timestamp = datetime.now(timezone.utc) - timedelta(hours=2)

        assert tool._is_cache_valid() is False

    @pytest.mark.asyncio
    async def test_cache_auto_refresh_on_execute(
        self,
        mock_client: SpaceXClient,
        sample_launch: Launch,
        sample_rockets: list[Rocket],
        sample_launchpads: list[Launchpad]
    ) -> None:
        """Test cache automatically refreshes when stale during execute."""
        from datetime import timezone, timedelta

        mock_client.query_launches.return_value = [sample_launch]
        mock_client.get_rockets.return_value = sample_rockets
        mock_client.get_launchpads.return_value = sample_launchpads

        tool = LaunchesTool(mock_client)
        await tool.warm_cache()

        # First call should use cache
        assert mock_client.get_rockets.call_count == 1

        # Manually expire cache
        tool._cache_timestamp = datetime.now(timezone.utc) - timedelta(hours=2)

        # Second call should refresh cache
        await tool.execute(query_type="latest")

        assert mock_client.get_rockets.call_count == 2
        assert mock_client.get_launchpads.call_count == 2


class TestLaunchesToolValidation:
    """Test input validation for LaunchesTool."""

    @pytest.fixture
    def mock_client(self) -> SpaceXClient:
        """Create a mock SpaceX client."""
        client = MagicMock(spec=SpaceXClient)
        client.get_rockets = AsyncMock(return_value=[])
        client.get_launchpads = AsyncMock(return_value=[])
        return client

    @pytest.mark.asyncio
    async def test_validate_limit_valid(
        self, mock_client: SpaceXClient
    ) -> None:
        """Test validation accepts valid limit values."""
        tool = LaunchesTool(mock_client)

        # Test valid limits
        assert tool._validate_query_params({"limit": 1}) is None
        assert tool._validate_query_params({"limit": 50}) is None
        assert tool._validate_query_params({"limit": 100}) is None

    @pytest.mark.asyncio
    async def test_validate_limit_too_low(
        self, mock_client: SpaceXClient
    ) -> None:
        """Test validation rejects limit < 1."""
        tool = LaunchesTool(mock_client)

        error = tool._validate_query_params({"limit": 0})
        assert error is not None
        assert "limit must be 1-100" in error
        assert "0" in error

        error = tool._validate_query_params({"limit": -5})
        assert error is not None
        assert "limit must be 1-100" in error

    @pytest.mark.asyncio
    async def test_validate_limit_too_high(
        self, mock_client: SpaceXClient
    ) -> None:
        """Test validation rejects limit > 100."""
        tool = LaunchesTool(mock_client)

        error = tool._validate_query_params({"limit": 101})
        assert error is not None
        assert "limit must be 1-100" in error
        assert "101" in error

        error = tool._validate_query_params({"limit": 1000})
        assert error is not None
        assert "limit must be 1-100" in error

    @pytest.mark.asyncio
    async def test_validate_limit_not_integer(
        self, mock_client: SpaceXClient
    ) -> None:
        """Test validation rejects non-integer limit."""
        tool = LaunchesTool(mock_client)

        error = tool._validate_query_params({"limit": "50"})
        assert error is not None
        assert "limit must be 1-100" in error

        error = tool._validate_query_params({"limit": 50.5})
        assert error is not None
        assert "limit must be 1-100" in error

    @pytest.mark.asyncio
    async def test_validate_query_type_valid(
        self, mock_client: SpaceXClient
    ) -> None:
        """Test validation accepts valid query_type values."""
        tool = LaunchesTool(mock_client)

        valid_types = [
            "latest", "next", "by_date_range", "by_rocket",
            "by_name", "by_launchpad", "all_upcoming", "all_past"
        ]

        for query_type in valid_types:
            assert tool._validate_query_params({"query_type": query_type}) is None

    @pytest.mark.asyncio
    async def test_validate_query_type_invalid(
        self, mock_client: SpaceXClient
    ) -> None:
        """Test validation rejects invalid query_type."""
        tool = LaunchesTool(mock_client)

        error = tool._validate_query_params({"query_type": "invalid_type"})
        assert error is not None
        assert "query_type" in error.lower()
        assert "invalid_type" in error

    @pytest.mark.asyncio
    async def test_validate_query_params_missing_query_type(
        self, mock_client: SpaceXClient
    ) -> None:
        """Test validation when query_type is missing."""
        tool = LaunchesTool(mock_client)

        # query_type is required, so missing should be handled
        # (This is enforced by execute() expecting params["query_type"])
        assert tool._validate_query_params({}) is None  # No validation error for missing optional params

    @pytest.mark.asyncio
    async def test_validate_no_params_provided(
        self, mock_client: SpaceXClient
    ) -> None:
        """Test validation with empty params dict."""
        tool = LaunchesTool(mock_client)

        error = tool._validate_query_params({})
        assert error is None  # No params to validate

    @pytest.mark.asyncio
    async def test_validate_multiple_params(
        self, mock_client: SpaceXClient
    ) -> None:
        """Test validation with multiple parameters."""
        tool = LaunchesTool(mock_client)

        # Valid combination
        params = {"query_type": "by_rocket", "limit": 10, "rocket_name": "Falcon 9"}
        assert tool._validate_query_params(params) is None

        # Invalid limit with valid query_type
        params = {"query_type": "latest", "limit": 150}
        error = tool._validate_query_params(params)
        assert error is not None
        assert "limit" in error

    @pytest.mark.asyncio
    async def test_execute_with_invalid_params(
        self, mock_client: SpaceXClient
    ) -> None:
        """Test execute returns error message for invalid params."""
        tool = LaunchesTool(mock_client)
        await tool.warm_cache()

        result = await tool.execute(query_type="latest", limit=200)

        assert isinstance(result, str)
        assert "limit must be 1-100" in result
