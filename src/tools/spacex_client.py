"""Async HTTP client for SpaceX API."""

import asyncio
import logging
from typing import Any, Optional

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential, before_sleep_log, retry_if_exception_type

from src.logging_config import get_logger

from .exceptions import NotFoundError, RateLimitError, SpaceXAPIError
from .models import Launch, Launchpad, Rocket

logger = get_logger(__name__)


class SpaceXClient:
    """Async client for SpaceX API v4."""

    def __init__(self, base_url: str = "https://api.spacexdata.com/v4") -> None:
        """Initialize SpaceX API client.

        Args:
            base_url: Base URL for SpaceX API (default: v4 endpoint)
        """
        self.base_url = base_url
        self.client = httpx.AsyncClient(timeout=30.0)

    async def __aenter__(self) -> "SpaceXClient":
        """Async context manager entry."""
        return self

    async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Async context manager exit."""
        await self.close()

    async def close(self) -> None:
        """Close the HTTP client."""
        await self.client.aclose()

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(min=1, max=10),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        retry=retry_if_exception_type((RateLimitError, SpaceXAPIError, asyncio.TimeoutError)),
        reraise=True
    )
    async def _request(
        self, method: str, endpoint: str, **kwargs: Any
    ) -> dict | list:
        """Make HTTP request with retry logic.

        Args:
            method: HTTP method (GET, POST, etc.)
            endpoint: API endpoint path
            **kwargs: Additional arguments passed to httpx request

        Returns:
            JSON response as dict or list

        Raises:
            RateLimitError: If rate limit is exceeded
            NotFoundError: If resource is not found
            SpaceXAPIError: For other API errors
        """
        url = f"{self.base_url}/{endpoint}"
        logger.info("Sending API request", extra={"method": method, "endpoint": endpoint})

        try:
            async with asyncio.timeout(30):
                response = await self.client.request(method, url, **kwargs)
        except asyncio.TimeoutError:
            logger.error("API request timeout", extra={"method": method, "endpoint": endpoint})
            raise

        if response.status_code == 429:
            logger.warning("Rate limit exceeded", extra={"endpoint": endpoint})
            raise RateLimitError("Rate limit exceeded")
        elif response.status_code == 404:
            logger.warning("Resource not found", extra={"endpoint": endpoint})
            raise NotFoundError(f"Resource not found: {endpoint}")
        elif response.status_code >= 400:
            logger.error("API error", extra={"status_code": response.status_code, "endpoint": endpoint})
            raise SpaceXAPIError(
                f"API error {response.status_code}: {response.text}"
            )

        logger.debug("API request successful", extra={"endpoint": endpoint, "status_code": response.status_code})
        return response.json()

    async def get_launches(self, query: Optional[dict] = None) -> list[Launch]:
        """Fetch launches, optionally filtered by query.

        Args:
            query: Optional query parameters

        Returns:
            List of Launch objects
        """
        params = query or {}
        data = await self._request("GET", "launches", params=params)
        if not isinstance(data, list):
            raise SpaceXAPIError("Expected list response from /launches")
        return [Launch(**item) for item in data]

    async def get_launch_by_id(self, launch_id: str) -> Launch:
        """Get a specific launch by ID.

        Args:
            launch_id: Launch ID

        Returns:
            Launch object

        Raises:
            NotFoundError: If launch not found
        """
        data = await self._request("GET", f"launches/{launch_id}")
        if not isinstance(data, dict):
            raise SpaceXAPIError("Expected dict response from /launches/{id}")
        return Launch(**data)

    async def get_rockets(self) -> list[Rocket]:
        """Fetch all rockets.

        Returns:
            List of Rocket objects
        """
        data = await self._request("GET", "rockets")
        if not isinstance(data, list):
            raise SpaceXAPIError("Expected list response from /rockets")
        return [Rocket(**item) for item in data]

    async def get_rocket_by_id(self, rocket_id: str) -> Rocket:
        """Get a specific rocket by ID.

        Args:
            rocket_id: Rocket ID

        Returns:
            Rocket object

        Raises:
            NotFoundError: If rocket not found
        """
        data = await self._request("GET", f"rockets/{rocket_id}")
        if not isinstance(data, dict):
            raise SpaceXAPIError("Expected dict response from /rockets/{id}")
        return Rocket(**data)

    async def get_launchpads(self) -> list[Launchpad]:
        """Fetch all launchpads.

        Returns:
            List of Launchpad objects
        """
        data = await self._request("GET", "launchpads")
        if not isinstance(data, list):
            raise SpaceXAPIError("Expected list response from /launchpads")
        return [Launchpad(**item) for item in data]

    async def query_launches(
        self, query: dict, options: Optional[dict] = None
    ) -> list[Launch]:
        """Use SpaceX query endpoint for complex filters.

        Args:
            query: MongoDB-style query dict
            options: Query options (sort, limit, etc.)

        Returns:
            List of Launch objects matching the query
        """
        payload = {"query": query, "options": options or {}}
        data = await self._request("POST", "launches/query", json=payload)

        # The query endpoint returns a dict with 'docs' key containing results
        if isinstance(data, dict) and "docs" in data:
            return [Launch(**item) for item in data["docs"]]
        elif isinstance(data, list):
            return [Launch(**item) for item in data]
        else:
            raise SpaceXAPIError("Unexpected response format from /launches/query")
