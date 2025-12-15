"""Pydantic models for SpaceX API responses."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class Launch(BaseModel):
    """Model for SpaceX launch data."""

    id: str
    name: str
    date_utc: datetime
    date_local: str
    success: Optional[bool]
    rocket: str  # rocket ID
    launchpad: str  # launchpad ID
    details: Optional[str]
    flight_number: int
    upcoming: bool


class Rocket(BaseModel):
    """Model for SpaceX rocket data."""

    id: str
    name: str
    type: str
    active: bool
    stages: int
    boosters: int
    cost_per_launch: int
    success_rate_pct: float
    first_flight: str
    description: str


class Launchpad(BaseModel):
    """Model for SpaceX launchpad data."""

    id: str
    name: str
    full_name: str
    locality: str
    region: str
    latitude: float
    longitude: float
    launch_attempts: int
    launch_successes: int
