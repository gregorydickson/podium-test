"""Unit tests for SpaceX API client."""

import pytest
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

from src.tools.models import Launch, Rocket, Launchpad
from src.tools.spacex_client import SpaceXClient
from src.tools.query_builder import LaunchQueryBuilder
from src.tools.exceptions import NotFoundError, RateLimitError, SpaceXAPIError


class TestModels:
    """Test Pydantic model parsing from sample JSON."""

    def test_launch_model_parsing(self) -> None:
        """Test Launch model parses valid JSON."""
        launch_data = {
            "id": "5eb87cd9ffd86e000604b32a",
            "name": "FalconSat",
            "date_utc": "2006-03-24T22:30:00.000Z",
            "date_local": "2006-03-25T10:30:00+12:00",
            "success": False,
            "rocket": "5e9d0d95eda69955f709d1eb",
            "launchpad": "5e9e4502f5090995de566f86",
            "details": "Engine failure at 33 seconds",
            "flight_number": 1,
            "upcoming": False,
        }

        launch = Launch(**launch_data)

        assert launch.id == "5eb87cd9ffd86e000604b32a"
        assert launch.name == "FalconSat"
        assert isinstance(launch.date_utc, datetime)
        assert launch.success is False
        assert launch.flight_number == 1
        assert launch.upcoming is False

    def test_launch_model_optional_fields(self) -> None:
        """Test Launch model handles optional fields."""
        launch_data = {
            "id": "test-id",
            "name": "Test Launch",
            "date_utc": "2024-01-01T00:00:00.000Z",
            "date_local": "2024-01-01T00:00:00",
            "success": None,
            "rocket": "rocket-id",
            "launchpad": "pad-id",
            "details": None,
            "flight_number": 100,
            "upcoming": True,
        }

        launch = Launch(**launch_data)

        assert launch.success is None
        assert launch.details is None

    def test_rocket_model_parsing(self) -> None:
        """Test Rocket model parses valid JSON."""
        rocket_data = {
            "id": "5e9d0d95eda69955f709d1eb",
            "name": "Falcon 1",
            "type": "rocket",
            "active": False,
            "stages": 2,
            "boosters": 0,
            "cost_per_launch": 6700000,
            "success_rate_pct": 40.0,
            "first_flight": "2006-03-24",
            "description": "The Falcon 1 was an expendable launch system.",
        }

        rocket = Rocket(**rocket_data)

        assert rocket.id == "5e9d0d95eda69955f709d1eb"
        assert rocket.name == "Falcon 1"
        assert rocket.active is False
        assert rocket.success_rate_pct == 40.0

    def test_launchpad_model_parsing(self) -> None:
        """Test Launchpad model parses valid JSON."""
        launchpad_data = {
            "id": "5e9e4502f5090995de566f86",
            "name": "VAFB SLC 3W",
            "full_name": "Vandenberg Air Force Base Space Launch Complex 3W",
            "locality": "Vandenberg",
            "region": "California",
            "latitude": 34.6440904,
            "longitude": -120.5931438,
            "launch_attempts": 4,
            "launch_successes": 0,
        }

        launchpad = Launchpad(**launchpad_data)

        assert launchpad.id == "5e9e4502f5090995de566f86"
        assert launchpad.name == "VAFB SLC 3W"
        assert launchpad.latitude == 34.6440904
        assert launchpad.launch_successes == 0


class TestQueryBuilder:
    """Test query builder produces correct queries."""

    def test_empty_query(self) -> None:
        """Test builder with no filters."""
        builder = LaunchQueryBuilder()
        query, options = builder.build()

        assert query == {}
        assert options == {"sort": {"date_utc": "desc"}}

    def test_upcoming_filter(self) -> None:
        """Test upcoming filter."""
        builder = LaunchQueryBuilder()
        query, options = builder.upcoming(True).build()

        assert query == {"upcoming": True}

    def test_successful_filter(self) -> None:
        """Test successful filter."""
        builder = LaunchQueryBuilder()
        query, options = builder.successful().build()

        assert query == {"success": True}

    def test_rocket_filter(self) -> None:
        """Test rocket ID filter."""
        builder = LaunchQueryBuilder()
        query, options = builder.by_rocket("5e9d0d95eda69955f709d1eb").build()

        assert query == {"rocket": "5e9d0d95eda69955f709d1eb"}

    def test_date_range_filter(self) -> None:
        """Test date range filter."""
        builder = LaunchQueryBuilder()
        query, options = builder.date_range(
            "2020-01-01T00:00:00.000Z", "2020-12-31T23:59:59.999Z"
        ).build()

        assert query == {
            "date_utc": {
                "$gte": "2020-01-01T00:00:00.000Z",
                "$lte": "2020-12-31T23:59:59.999Z",
            }
        }

    def test_limit_option(self) -> None:
        """Test limit option."""
        builder = LaunchQueryBuilder()
        query, options = builder.limit(10).build()

        assert options["limit"] == 10

    def test_chained_filters(self) -> None:
        """Test method chaining with multiple filters."""
        builder = LaunchQueryBuilder()
        query, options = (
            builder.upcoming(False)
            .successful()
            .by_rocket("5e9d0d95eda69955f709d1eb")
            .limit(5)
            .build()
        )

        assert query == {
            "upcoming": False,
            "success": True,
            "rocket": "5e9d0d95eda69955f709d1eb",
        }
        assert options["limit"] == 5
        assert options["sort"] == {"date_utc": "desc"}


class TestSpaceXClient:
    """Test SpaceX client error handling with mocked responses."""

    @pytest.mark.asyncio
    async def test_rate_limit_error(self) -> None:
        """Test rate limit error handling."""
        client = SpaceXClient()

        # Mock the httpx response
        mock_response = MagicMock()
        mock_response.status_code = 429
        mock_response.text = "Rate limit exceeded"

        with patch.object(
            client.client, "request", new_callable=AsyncMock
        ) as mock_request:
            mock_request.return_value = mock_response

            # Should raise RateLimitError after retries
            with pytest.raises(RateLimitError, match="Rate limit exceeded"):
                await client._request("GET", "launches")

        await client.close()

    @pytest.mark.asyncio
    async def test_not_found_error(self) -> None:
        """Test not found error handling."""
        client = SpaceXClient()

        mock_response = MagicMock()
        mock_response.status_code = 404
        mock_response.text = "Not found"

        with patch.object(
            client.client, "request", new_callable=AsyncMock
        ) as mock_request:
            mock_request.return_value = mock_response

            with pytest.raises(NotFoundError, match="Resource not found"):
                await client._request("GET", "launches/invalid-id")

        await client.close()

    @pytest.mark.asyncio
    async def test_generic_api_error(self) -> None:
        """Test generic API error handling."""
        client = SpaceXClient()

        mock_response = MagicMock()
        mock_response.status_code = 500
        mock_response.text = "Internal server error"

        with patch.object(
            client.client, "request", new_callable=AsyncMock
        ) as mock_request:
            mock_request.return_value = mock_response

            with pytest.raises(SpaceXAPIError, match="API error 500"):
                await client._request("GET", "launches")

        await client.close()

    @pytest.mark.asyncio
    async def test_get_launches_success(self) -> None:
        """Test successful launches fetch."""
        client = SpaceXClient()

        mock_launches = [
            {
                "id": "1",
                "name": "Launch 1",
                "date_utc": "2024-01-01T00:00:00.000Z",
                "date_local": "2024-01-01T00:00:00",
                "success": True,
                "rocket": "r1",
                "launchpad": "p1",
                "details": "Test",
                "flight_number": 1,
                "upcoming": False,
            }
        ]

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = mock_launches

        with patch.object(
            client.client, "request", new_callable=AsyncMock
        ) as mock_request:
            mock_request.return_value = mock_response

            launches = await client.get_launches()

            assert len(launches) == 1
            assert isinstance(launches[0], Launch)
            assert launches[0].name == "Launch 1"

        await client.close()

    @pytest.mark.asyncio
    async def test_get_launch_by_id_success(self) -> None:
        """Test successful single launch fetch."""
        client = SpaceXClient()

        mock_launch = {
            "id": "1",
            "name": "Launch 1",
            "date_utc": "2024-01-01T00:00:00.000Z",
            "date_local": "2024-01-01T00:00:00",
            "success": True,
            "rocket": "r1",
            "launchpad": "p1",
            "details": "Test",
            "flight_number": 1,
            "upcoming": False,
        }

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = mock_launch

        with patch.object(
            client.client, "request", new_callable=AsyncMock
        ) as mock_request:
            mock_request.return_value = mock_response

            launch = await client.get_launch_by_id("1")

            assert isinstance(launch, Launch)
            assert launch.id == "1"
            assert launch.name == "Launch 1"

        await client.close()

    @pytest.mark.asyncio
    async def test_query_launches_with_docs(self) -> None:
        """Test query launches endpoint with docs format."""
        client = SpaceXClient()

        mock_response_data = {
            "docs": [
                {
                    "id": "1",
                    "name": "Launch 1",
                    "date_utc": "2024-01-01T00:00:00.000Z",
                    "date_local": "2024-01-01T00:00:00",
                    "success": True,
                    "rocket": "r1",
                    "launchpad": "p1",
                    "details": "Test",
                    "flight_number": 1,
                    "upcoming": False,
                }
            ],
            "totalDocs": 1,
            "limit": 10,
        }

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = mock_response_data

        with patch.object(
            client.client, "request", new_callable=AsyncMock
        ) as mock_request:
            mock_request.return_value = mock_response

            launches = await client.query_launches(
                {"upcoming": True}, {"limit": 10}
            )

            assert len(launches) == 1
            assert isinstance(launches[0], Launch)

        await client.close()

    @pytest.mark.asyncio
    async def test_context_manager(self) -> None:
        """Test client works as async context manager."""
        async with SpaceXClient() as client:
            assert client.client is not None

        # Client should be closed after context exit
        # We can't easily test this without accessing internal state
