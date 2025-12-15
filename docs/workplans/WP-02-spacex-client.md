# WP-02: SpaceX API Client

## Metadata
- **Dependencies:** None
- **Parallelizable With:** WP-01
- **Estimated Complexity:** Medium
- **Output:** Async HTTP client for SpaceX API with typed responses

## Objective
Build a robust async HTTP client for the SpaceX API with proper error handling, retries, and typed response models.

## Reference
- SpaceX API v4 Docs: https://github.com/r-spacex/SpaceX-API
- Base URL: `https://api.spacexdata.com/v4`

## Tasks

### 1. Response Models
- [x] Create `src/tools/models.py` with Pydantic models:
  ```python
  from pydantic import BaseModel
  from datetime import datetime
  from typing import Optional

  class Launch(BaseModel):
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
      id: str
      name: str
      full_name: str
      locality: str
      region: str
      latitude: float
      longitude: float
      launch_attempts: int
      launch_successes: int
  ```

### 2. HTTP Client
- [x] Create `src/tools/spacex_client.py`:
  ```python
  import httpx
  from typing import Optional
  from tenacity import retry, stop_after_attempt, wait_exponential

  class SpaceXClient:
      def __init__(self, base_url: str = "https://api.spacexdata.com/v4"):
          self.base_url = base_url
          self.client = httpx.AsyncClient(timeout=30.0)

      @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=10))
      async def _request(self, method: str, endpoint: str, **kwargs) -> dict:
          """Make HTTP request with retry logic."""
          ...

      async def get_launches(self, query: Optional[dict] = None) -> list[Launch]:
          """Fetch launches, optionally filtered by query."""
          ...

      async def get_launch_by_id(self, launch_id: str) -> Launch:
          ...

      async def get_rockets(self) -> list[Rocket]:
          ...

      async def get_rocket_by_id(self, rocket_id: str) -> Rocket:
          ...

      async def get_launchpads(self) -> list[Launchpad]:
          ...

      async def query_launches(self, query: dict, options: dict = None) -> list[Launch]:
          """Use SpaceX query endpoint for complex filters."""
          # POST to /launches/query with MongoDB-style queries
          ...
  ```

### 3. Query Builder
- [x] Create `src/tools/query_builder.py` for constructing SpaceX API queries:
  ```python
  class LaunchQueryBuilder:
      def __init__(self):
          self.query = {}
          self.options = {"sort": {"date_utc": "desc"}}

      def upcoming(self, value: bool = True) -> "LaunchQueryBuilder":
          self.query["upcoming"] = value
          return self

      def successful(self) -> "LaunchQueryBuilder":
          self.query["success"] = True
          return self

      def by_rocket(self, rocket_id: str) -> "LaunchQueryBuilder":
          self.query["rocket"] = rocket_id
          return self

      def date_range(self, start: str, end: str) -> "LaunchQueryBuilder":
          self.query["date_utc"] = {"$gte": start, "$lte": end}
          return self

      def limit(self, n: int) -> "LaunchQueryBuilder":
          self.options["limit"] = n
          return self

      def build(self) -> tuple[dict, dict]:
          return self.query, self.options
  ```

### 4. Error Handling
- [x] Create custom exceptions in `src/tools/exceptions.py`:
  ```python
  class SpaceXAPIError(Exception):
      """Base exception for SpaceX API errors."""

  class RateLimitError(SpaceXAPIError):
      """Rate limit exceeded."""

  class NotFoundError(SpaceXAPIError):
      """Resource not found."""
  ```

### 5. Unit Tests
- [x] Create `tests/unit/test_spacex_client.py`:
  - [x] Test model parsing from sample JSON
  - [x] Test query builder produces correct queries
  - [x] Test error handling with mocked responses

## Acceptance Criteria
- [x] Client can fetch launches, rockets, launchpads
- [x] Query builder produces valid MongoDB-style queries
- [x] Retry logic handles transient failures
- [x] All response types are properly typed with Pydantic
- [x] Unit tests pass

## Files to Create
- `src/tools/models.py`
- `src/tools/spacex_client.py`
- `src/tools/query_builder.py`
- `src/tools/exceptions.py`
- `tests/unit/test_spacex_client.py`
