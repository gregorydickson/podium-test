"""Custom exceptions for SpaceX API client."""


class SpaceXAPIError(Exception):
    """Base exception for SpaceX API errors."""

    pass


class RateLimitError(SpaceXAPIError):
    """Rate limit exceeded."""

    pass


class NotFoundError(SpaceXAPIError):
    """Resource not found."""

    pass
