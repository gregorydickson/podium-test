"""Application configuration using Pydantic settings."""

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    openai_api_key: str = Field(..., description="OpenAI API key for LLM calls")
    spacex_api_base_url: str = Field(
        default="https://api.spacexdata.com/v4",
        description="Base URL for SpaceX API",
    )
    model_simple: str = Field(
        default="gpt-4o-mini",
        description="Fast model for simple queries",
    )
    model_complex: str = Field(
        default="gpt-4o",
        description="Capable model for complex queries",
    )
    log_level: str = Field(
        default="INFO",
        description="Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)",
    )
    model_pricing: dict[str, dict[str, float]] = Field(
        default={
            "gpt-4o-mini": {"input": 0.15, "output": 0.60},
            "gpt-4o": {"input": 2.50, "output": 10.00},
            "text-embedding-3-small": {"input": 0.02, "output": 0.0},
        },
        description="Model pricing per 1M tokens (USD)",
    )
    cache_enabled: bool = Field(
        default=True,
        description="Enable semantic caching",
    )
    cache_similarity_threshold: float = Field(
        default=0.92,
        description="Cosine similarity threshold for cache hits",
    )
    cache_ttl_seconds: int = Field(
        default=3600,
        description="Cache TTL in seconds",
    )
    cache_max_size: int = Field(
        default=1000,
        description="Maximum cache entries",
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",  # Ignore unknown env vars for backwards compatibility
    )


settings = Settings()
