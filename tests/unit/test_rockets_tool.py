"""Unit tests for Rockets tool."""

import pytest
from unittest.mock import AsyncMock

from src.tools.models import Rocket
from src.tools.rockets import RocketsTool, ROCKETS_TOOL_SCHEMA
from src.tools.spacex_client import SpaceXClient


class TestRocketsToolSchema:
    """Test OpenAI function schema is valid."""

    def test_schema_structure(self) -> None:
        """Test schema has required OpenAI fields."""
        assert ROCKETS_TOOL_SCHEMA["type"] == "function"
        assert "function" in ROCKETS_TOOL_SCHEMA

        function = ROCKETS_TOOL_SCHEMA["function"]
        assert function["name"] == "get_rocket_info"
        assert "description" in function
        assert "parameters" in function

    def test_schema_parameters(self) -> None:
        """Test schema parameters are correctly defined."""
        params = ROCKETS_TOOL_SCHEMA["function"]["parameters"]

        assert params["type"] == "object"
        assert "properties" in params
        assert "required" in params
        assert "query_type" in params["required"]

        # Check query_type enum
        query_type = params["properties"]["query_type"]
        assert query_type["type"] == "string"
        assert set(query_type["enum"]) == {"single", "compare", "list_all", "active_only"}


class TestRocketsTool:
    """Test RocketsTool functionality."""

    @pytest.fixture
    def mock_client(self) -> SpaceXClient:
        """Create mock SpaceX client."""
        client = AsyncMock(spec=SpaceXClient)
        return client

    @pytest.fixture
    def sample_rockets(self) -> list[Rocket]:
        """Create sample rocket data."""
        return [
            Rocket(
                id="5e9d0d95eda69955f709d1eb",
                name="Falcon 1",
                type="rocket",
                active=False,
                stages=2,
                boosters=0,
                cost_per_launch=6700000,
                success_rate_pct=40.0,
                first_flight="2006-03-24",
                description="The Falcon 1 was an expendable launch system.",
            ),
            Rocket(
                id="5e9d0d95eda69973a809d1ec",
                name="Falcon 9",
                type="rocket",
                active=True,
                stages=2,
                boosters=0,
                cost_per_launch=50000000,
                success_rate_pct=98.5,
                first_flight="2010-06-04",
                description="Falcon 9 is a reusable, two-stage rocket.",
            ),
            Rocket(
                id="5e9d0d95eda69974db09d1ed",
                name="Falcon Heavy",
                type="rocket",
                active=True,
                stages=2,
                boosters=2,
                cost_per_launch=90000000,
                success_rate_pct=100.0,
                first_flight="2018-02-06",
                description="Falcon Heavy is a heavy-lift launch vehicle.",
            ),
        ]

    @pytest.mark.asyncio
    async def test_single_rocket_lookup(
        self, mock_client: SpaceXClient, sample_rockets: list[Rocket]
    ) -> None:
        """Test single rocket query returns detailed info."""
        mock_client.get_rockets.return_value = sample_rockets
        tool = RocketsTool(mock_client)

        result = await tool.execute(query_type="single", rocket_name="Falcon 9")

        assert "Falcon 9" in result
        assert "Active" in result
        assert "98.5%" in result
        assert "$50,000,000" in result
        assert "2010-06-04" in result
        assert "reusable" in result

    @pytest.mark.asyncio
    async def test_fuzzy_name_matching(
        self, mock_client: SpaceXClient, sample_rockets: list[Rocket]
    ) -> None:
        """Test fuzzy matching works for rocket names."""
        mock_client.get_rockets.return_value = sample_rockets
        tool = RocketsTool(mock_client)

        # Test case-insensitive partial match
        result = await tool.execute(query_type="single", rocket_name="falcon")
        assert "Falcon" in result

        # Test with different case
        result = await tool.execute(query_type="single", rocket_name="HEAVY")
        assert "Falcon Heavy" in result

    @pytest.mark.asyncio
    async def test_unknown_rocket_name(
        self, mock_client: SpaceXClient, sample_rockets: list[Rocket]
    ) -> None:
        """Test handling of unknown rocket names."""
        mock_client.get_rockets.return_value = sample_rockets
        tool = RocketsTool(mock_client)

        result = await tool.execute(query_type="single", rocket_name="Starship")

        assert "not found" in result.lower() or "unknown" in result.lower()

    @pytest.mark.asyncio
    async def test_compare_rockets(
        self, mock_client: SpaceXClient, sample_rockets: list[Rocket]
    ) -> None:
        """Test rocket comparison returns side-by-side data."""
        mock_client.get_rockets.return_value = sample_rockets
        tool = RocketsTool(mock_client)

        result = await tool.execute(
            query_type="compare", compare_rockets=["Falcon 9", "Falcon Heavy"]
        )

        # Should contain both rocket names
        assert "Falcon 9" in result
        assert "Falcon Heavy" in result

        # Should contain comparison attributes
        assert "Cost/Launch" in result or "Cost" in result
        assert "Success Rate" in result or "Success" in result
        assert "Stages" in result

        # Should show different values
        assert "$50,000,000" in result
        assert "$90,000,000" in result

    @pytest.mark.asyncio
    async def test_list_all_rockets(
        self, mock_client: SpaceXClient, sample_rockets: list[Rocket]
    ) -> None:
        """Test list_all returns all rockets."""
        mock_client.get_rockets.return_value = sample_rockets
        tool = RocketsTool(mock_client)

        result = await tool.execute(query_type="list_all")

        assert "Falcon 1" in result
        assert "Falcon 9" in result
        assert "Falcon Heavy" in result

    @pytest.mark.asyncio
    async def test_list_active_only(
        self, mock_client: SpaceXClient, sample_rockets: list[Rocket]
    ) -> None:
        """Test active_only filters out inactive rockets."""
        mock_client.get_rockets.return_value = sample_rockets
        tool = RocketsTool(mock_client)

        result = await tool.execute(query_type="active_only")

        # Should contain active rockets
        assert "Falcon 9" in result
        assert "Falcon Heavy" in result

        # Should NOT contain inactive rockets
        assert "Falcon 1" not in result

    @pytest.mark.asyncio
    async def test_caches_rockets(
        self, mock_client: SpaceXClient, sample_rockets: list[Rocket]
    ) -> None:
        """Test tool caches rockets to avoid repeated API calls."""
        mock_client.get_rockets.return_value = sample_rockets
        tool = RocketsTool(mock_client)

        # First call
        await tool.execute(query_type="list_all")

        # Second call
        await tool.execute(query_type="single", rocket_name="Falcon 9")

        # Should only call API once
        assert mock_client.get_rockets.call_count == 1

    @pytest.mark.asyncio
    async def test_compare_missing_rocket(
        self, mock_client: SpaceXClient, sample_rockets: list[Rocket]
    ) -> None:
        """Test comparison handles missing rockets gracefully."""
        mock_client.get_rockets.return_value = sample_rockets
        tool = RocketsTool(mock_client)

        result = await tool.execute(
            query_type="compare", compare_rockets=["Falcon 9", "Starship"]
        )

        # Should indicate issue with missing rocket
        assert "not found" in result.lower() or "unknown" in result.lower()

    @pytest.mark.asyncio
    async def test_cache_ttl_initialization(
        self, mock_client: SpaceXClient
    ) -> None:
        """Test cache TTL is initialized correctly."""
        tool = RocketsTool(mock_client)

        assert tool.CACHE_TTL_SECONDS == 3600  # 1 hour default
        assert tool._cache_timestamp is None

    @pytest.mark.asyncio
    async def test_cache_valid_after_warm_cache(
        self, mock_client: SpaceXClient, sample_rockets: list[Rocket]
    ) -> None:
        """Test cache is valid immediately after warming."""
        mock_client.get_rockets.return_value = sample_rockets

        tool = RocketsTool(mock_client)
        await tool.warm_cache()

        assert tool._is_cache_valid() is True
        assert tool._cache_timestamp is not None

    @pytest.mark.asyncio
    async def test_cache_expires_after_ttl(
        self, mock_client: SpaceXClient, sample_rockets: list[Rocket]
    ) -> None:
        """Test cache expires after TTL period."""
        from datetime import datetime, timezone, timedelta

        mock_client.get_rockets.return_value = sample_rockets

        tool = RocketsTool(mock_client)
        await tool.warm_cache()

        # Manually set timestamp to 2 hours ago (past TTL)
        tool._cache_timestamp = datetime.now(timezone.utc) - timedelta(hours=2)

        assert tool._is_cache_valid() is False

    @pytest.mark.asyncio
    async def test_cache_auto_refresh_on_execute(
        self, mock_client: SpaceXClient, sample_rockets: list[Rocket]
    ) -> None:
        """Test cache automatically refreshes when stale during execute."""
        from datetime import datetime, timezone, timedelta

        mock_client.get_rockets.return_value = sample_rockets

        tool = RocketsTool(mock_client)
        await tool.warm_cache()

        # First call should use cache
        assert mock_client.get_rockets.call_count == 1

        # Manually expire cache
        tool._cache_timestamp = datetime.now(timezone.utc) - timedelta(hours=2)

        # Second call should refresh cache
        await tool.execute(query_type="list_all")

        assert mock_client.get_rockets.call_count == 2


class TestRocketsToolValidation:
    """Test input validation for RocketsTool."""

    @pytest.fixture
    def mock_client(self) -> SpaceXClient:
        """Create a mock SpaceX client."""
        client = AsyncMock(spec=SpaceXClient)
        client.get_rockets = AsyncMock(return_value=[])
        return client

    @pytest.mark.asyncio
    async def test_validate_query_type_valid(
        self, mock_client: SpaceXClient
    ) -> None:
        """Test validation accepts valid query_type values."""
        tool = RocketsTool(mock_client)

        # Query types that don't require additional params
        assert tool._validate_query_params({"query_type": "list_all"}) is None
        assert tool._validate_query_params({"query_type": "active_only"}) is None

        # Query types with required params
        assert tool._validate_query_params({"query_type": "single", "rocket_name": "Falcon 9"}) is None
        assert tool._validate_query_params({"query_type": "compare", "compare_rockets": ["F9", "FH"]}) is None

    @pytest.mark.asyncio
    async def test_validate_query_type_invalid(
        self, mock_client: SpaceXClient
    ) -> None:
        """Test validation rejects invalid query_type."""
        tool = RocketsTool(mock_client)

        error = tool._validate_query_params({"query_type": "invalid_type"})
        assert error is not None
        assert "query_type" in error.lower()
        assert "invalid_type" in error

    @pytest.mark.asyncio
    async def test_validate_no_params_provided(
        self, mock_client: SpaceXClient
    ) -> None:
        """Test validation with empty params dict requires query_type."""
        tool = RocketsTool(mock_client)

        error = tool._validate_query_params({})
        assert error is not None
        assert "query_type is required" in error

    @pytest.mark.asyncio
    async def test_validate_valid_params(
        self, mock_client: SpaceXClient
    ) -> None:
        """Test validation with valid parameters."""
        tool = RocketsTool(mock_client)

        # Valid single query
        params = {"query_type": "single", "rocket_name": "Falcon 9"}
        assert tool._validate_query_params(params) is None

        # Valid compare query
        params = {"query_type": "compare", "compare_rockets": ["Falcon 9", "Falcon Heavy"]}
        assert tool._validate_query_params(params) is None

    @pytest.mark.asyncio
    async def test_execute_with_invalid_query_type(
        self, mock_client: SpaceXClient
    ) -> None:
        """Test execute returns error message for invalid query_type."""
        tool = RocketsTool(mock_client)
        await tool.warm_cache()

        result = await tool.execute(query_type="invalid_query")

        assert isinstance(result, str)
        assert "query_type" in result.lower() or "invalid_query" in result
