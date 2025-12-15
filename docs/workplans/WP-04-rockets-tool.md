# WP-04: Rockets Tool

## Metadata
- **Dependencies:** WP-02 (SpaceX API Client)
- **Parallelizable With:** WP-03, WP-05
- **Estimated Complexity:** Low-Medium
- **Output:** OpenAI function-callable tool for rocket queries and comparisons

## Objective
Create an OpenAI-compatible tool for rocket information and comparisons.

## Tasks

### 1. Tool Schema Definition
- [x] Create `src/tools/rockets.py` with OpenAI function schema:
  ```python
  ROCKETS_TOOL_SCHEMA = {
      "type": "function",
      "function": {
          "name": "get_rocket_info",
          "description": "Get information about SpaceX rockets. Use this to answer questions about rocket specifications, capabilities, and comparisons.",
          "parameters": {
              "type": "object",
              "properties": {
                  "query_type": {
                      "type": "string",
                      "enum": ["single", "compare", "list_all", "active_only"],
                      "description": "Type of rocket query"
                  },
                  "rocket_name": {
                      "type": "string",
                      "description": "Name of rocket (e.g., 'Falcon 9', 'Falcon Heavy', 'Starship')"
                  },
                  "compare_rockets": {
                      "type": "array",
                      "items": {"type": "string"},
                      "description": "List of rocket names to compare (for query_type='compare')"
                  }
              },
              "required": ["query_type"]
          }
      }
  }
  ```

### 2. Tool Implementation
- [x] Implement `RocketsTool` class:
  ```python
  class RocketsTool:
      def __init__(self, client: SpaceXClient):
          self.client = client
          self._rockets: list[Rocket] = []

      async def execute(self, **params) -> str:
          query_type = params["query_type"]

          match query_type:
              case "single":
                  return await self._get_single_rocket(params["rocket_name"])
              case "compare":
                  return await self._compare_rockets(params["compare_rockets"])
              case "list_all":
                  return await self._list_all_rockets()
              case "active_only":
                  return await self._list_active_rockets()

      async def _get_single_rocket(self, name: str) -> str:
          """Get details about a specific rocket."""
          ...

      async def _compare_rockets(self, names: list[str]) -> str:
          """Compare multiple rockets side-by-side."""
          ...

      def _find_rocket_by_name(self, name: str) -> Rocket | None:
          """Fuzzy match rocket by name."""
          name_lower = name.lower()
          for rocket in self._rockets:
              if name_lower in rocket.name.lower():
                  return rocket
          return None
  ```

### 3. Comparison Formatting
- [x] Create side-by-side comparison output:
  ```python
  def _format_comparison(self, rockets: list[Rocket]) -> str:
      headers = ["Attribute"] + [r.name for r in rockets]
      rows = [
          ["Type"] + [r.type for r in rockets],
          ["Active"] + ["Yes" if r.active else "No" for r in rockets],
          ["Stages"] + [str(r.stages) for r in rockets],
          ["Cost/Launch"] + [f"${r.cost_per_launch:,}" for r in rockets],
          ["Success Rate"] + [f"{r.success_rate_pct}%" for r in rockets],
          ["First Flight"] + [r.first_flight for r in rockets],
      ]
      # Format as aligned table
      ...
  ```

### 4. Single Rocket Format
- [x] Create detailed single rocket output:
  ```python
  def _format_rocket(self, rocket: Rocket) -> str:
      return f"""
  Rocket: {rocket.name}
  Type: {rocket.type}
  Status: {'Active' if rocket.active else 'Retired'}
  Stages: {rocket.stages}
  Boosters: {rocket.boosters}
  Cost per Launch: ${rocket.cost_per_launch:,}
  Success Rate: {rocket.success_rate_pct}%
  First Flight: {rocket.first_flight}

  Description: {rocket.description}
  """
  ```

### 5. Unit Tests
- [x] Create `tests/unit/test_rockets_tool.py`:
  - [x] Test single rocket lookup
  - [x] Test fuzzy name matching
  - [x] Test comparison formatting
  - [x] Test handling of unknown rocket names

## Acceptance Criteria
- [x] Tool schema is valid OpenAI function format
- [x] Single rocket queries return detailed info
- [x] Comparisons show side-by-side data
- [x] Fuzzy name matching works (e.g., "falcon" matches "Falcon 9")
- [x] Unit tests pass

## Files to Create
- `src/tools/rockets.py`
- `tests/unit/test_rockets_tool.py`

## Example Tool Calls
```python
# "Which rocket was used for the Starlink 9-1 mission?"
# (This would be answered by launches tool, but might need rocket details)
await tool.execute(query_type="single", rocket_name="Falcon 9")

# "Compare Falcon 9 and Falcon Heavy"
await tool.execute(query_type="compare", compare_rockets=["Falcon 9", "Falcon Heavy"])

# "What rockets does SpaceX have?"
await tool.execute(query_type="list_all")
```
