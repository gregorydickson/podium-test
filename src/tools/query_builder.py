"""Query builder for SpaceX API MongoDB-style queries."""


class LaunchQueryBuilder:
    """Builder for constructing SpaceX API launch queries."""

    def __init__(self) -> None:
        """Initialize query builder with default sorting."""
        self.query: dict = {}
        self.options: dict = {"sort": {"date_utc": "desc"}}

    def upcoming(self, value: bool = True) -> "LaunchQueryBuilder":
        """Filter by upcoming status.

        Args:
            value: True for upcoming launches, False for past launches

        Returns:
            Self for method chaining
        """
        self.query["upcoming"] = value
        return self

    def successful(self) -> "LaunchQueryBuilder":
        """Filter for successful launches only.

        Returns:
            Self for method chaining
        """
        self.query["success"] = True
        return self

    def by_rocket(self, rocket_id: str) -> "LaunchQueryBuilder":
        """Filter by rocket ID.

        Args:
            rocket_id: The SpaceX rocket ID

        Returns:
            Self for method chaining
        """
        self.query["rocket"] = rocket_id
        return self

    def date_range(self, start: str, end: str) -> "LaunchQueryBuilder":
        """Filter by date range.

        Args:
            start: ISO format start date
            end: ISO format end date

        Returns:
            Self for method chaining
        """
        self.query["date_utc"] = {"$gte": start, "$lte": end}
        return self

    def limit(self, n: int) -> "LaunchQueryBuilder":
        """Limit number of results.

        Args:
            n: Maximum number of results to return

        Returns:
            Self for method chaining
        """
        self.options["limit"] = n
        return self

    def sort_ascending(self) -> "LaunchQueryBuilder":
        """Sort results by date ascending (oldest first).

        Returns:
            Self for method chaining
        """
        self.options["sort"] = {"date_utc": "asc"}
        return self

    def build(self) -> tuple[dict, dict]:
        """Build and return the query and options.

        Returns:
            Tuple of (query dict, options dict)
        """
        return self.query, self.options
