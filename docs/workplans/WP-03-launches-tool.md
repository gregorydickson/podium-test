# WP-03: Launches Tool

## Metadata
- **Dependencies:** WP-02 (SpaceX API Client)
- **Parallelizable With:** WP-04, WP-05
- **Estimated Complexity:** Medium
- **Output:** OpenAI function-callable tool for launch queries

## Objective
Create an OpenAI-compatible tool that handles all launch-related queries with proper schema definition.

## Tasks

### 1. Tool Schema Definition
- [x] Create `src/tools/launches.py` with OpenAI function schema:
  ```python
  LAUNCHES_TOOL_SCHEMA = {
      "type": "function",
      "function": {
          "name": "search_launches",
          "description": "Search SpaceX launches by various criteria. Use this to answer questions about past or upcoming launches, launch dates, success rates, and mission details.",
          "parameters": {
              "type": "object",
              "properties": {
                  "query_type": {
                      "type": "string",
                      "enum": ["latest", "next", "by_date_range", "by_rocket", "by_name", "by_launchpad", "all_upcoming", "all_past"],
                      "description": "Type of launch query to perform"
                  },
                  "rocket_name": {
                      "type": "string",
                      "description": "Filter by rocket name (e.g., 'Falcon 9', 'Falcon Heavy', 'Starship')"
                  },
                  "mission_name": {
                      "type": "string",
                      "description": "Search for launches by mission name (partial match supported)"
                  },
                  "year": {
                      "type": "integer",
                      "description": "Filter launches by year"
                  },
                  "success_only": {
                      "type": "boolean",
                      "description": "If true, only return successful launches"
                  },
                  "launchpad_name": {
                      "type": "string",
                      "description": "Filter by launch site (e.g., 'Vandenberg', 'Kennedy', 'Cape Canaveral')"
                  },
                  "limit": {
                      "type": "integer",
                      "description": "Maximum number of results to return (default 10)"
                  }
              },
              "required": ["query_type"]
          }
      }
  }
  ```

### 2. Tool Implementation
- [x] Implement `LaunchesTool` class:
  ```python
  class LaunchesTool:
      def __init__(self, client: SpaceXClient):
          self.client = client
          self._rockets_cache: dict[str, Rocket] = {}
          self._launchpads_cache: dict[str, Launchpad] = {}

      async def execute(self, **params) -> str:
          """Execute the tool and return formatted string result."""
          query_type = params["query_type"]

          match query_type:
              case "latest":
                  return await self._get_latest_launch()
              case "next":
                  return await self._get_next_launch()
              case "by_date_range":
                  return await self._get_by_date_range(params)
              # ... etc

      async def _get_latest_launch(self) -> str:
          """Get the most recent past launch."""
          ...

      async def _enrich_launch(self, launch: Launch) -> dict:
          """Add rocket and launchpad names to launch data."""
          ...

      def _format_launch(self, launch: dict) -> str:
          """Format launch for LLM consumption."""
          ...
  ```

### 3. Response Formatting
- [x] Create clear, structured output format:
  ```python
  def _format_launch(self, launch: dict) -> str:
      return f"""
  Mission: {launch['name']}
  Date: {launch['date_local']}
  Rocket: {launch['rocket_name']}
  Launch Site: {launch['launchpad_name']}
  Status: {'Successful' if launch['success'] else 'Failed' if launch['success'] is False else 'Upcoming'}
  Details: {launch.get('details', 'No details available')}
  """
  ```

### 4. Caching Strategy
- [x] Cache rocket and launchpad lookups (they rarely change)
- [x] Implement cache warming on tool initialization:
  ```python
  async def warm_cache(self):
      rockets = await self.client.get_rockets()
      self._rockets_cache = {r.id: r for r in rockets}
      launchpads = await self.client.get_launchpads()
      self._launchpads_cache = {lp.id: lp for lp in launchpads}
  ```

### 5. Unit Tests
- [x] Create `tests/unit/test_launches_tool.py`:
  - [x] Test each query type returns expected format
  - [x] Test parameter validation
  - [x] Test cache behavior
  - [x] Test error handling for API failures

## Acceptance Criteria
- [x] Tool schema is valid OpenAI function format
- [x] All query types work correctly
- [x] Responses are well-formatted for LLM consumption
- [x] Rocket/launchpad names are resolved (not just IDs)
- [x] Unit tests pass

## Files to Create
- `src/tools/launches.py`
- `tests/unit/test_launches_tool.py`

## Example Tool Calls
```python
# "When was the last SpaceX launch?"
await tool.execute(query_type="latest")

# "How many launches did SpaceX complete in 2024?"
await tool.execute(query_type="by_date_range", year=2024)

# "Show me all successful Falcon 9 launches"
await tool.execute(query_type="by_rocket", rocket_name="Falcon 9", success_only=True)

# "Tell me about the most recent launch from Vandenberg"
await tool.execute(query_type="by_launchpad", launchpad_name="Vandenberg", limit=1)
```
