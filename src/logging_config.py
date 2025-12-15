"""Structured logging configuration for the application."""

import logging
import sys

from src.config import settings


class StructuredFormatter(logging.Formatter):
    """Custom formatter that adds structured context to log messages."""

    def format(self, record: logging.LogRecord) -> str:
        """Format log record with structured fields."""
        # Add custom fields to the record
        if not hasattr(record, "trace_id"):
            record.trace_id = "n/a"

        # Use standard formatting
        return super().format(record)


def setup_logging() -> None:
    """Configure application logging with structured format."""
    log_level = getattr(logging, settings.log_level.upper(), logging.INFO)

    # Create handler
    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(log_level)

    # Create formatter
    formatter = StructuredFormatter(
        fmt="%(asctime)s - %(name)s - %(levelname)s - [trace_id=%(trace_id)s] - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    handler.setFormatter(formatter)

    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)
    root_logger.addHandler(handler)

    # Reduce noise from external libraries
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("openai").setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    """Get a logger instance with the given name.

    Args:
        name: Name for the logger (typically __name__)

    Returns:
        Configured logger instance
    """
    return logging.getLogger(name)
