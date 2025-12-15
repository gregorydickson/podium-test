"""Example usage of the LaunchesTool."""

import asyncio
from src.tools.spacex_client import SpaceXClient
from src.tools.launches import LaunchesTool, LAUNCHES_TOOL_SCHEMA


async def main():
    """Demonstrate launches tool usage."""

    # Initialize client and tool
    async with SpaceXClient() as client:
        tool = LaunchesTool(client)

        # Warm cache to load rockets and launchpads
        print("Warming cache...")
        await tool.warm_cache()
        print(f"Cached {len(tool._rockets_cache)} rockets")
        print(f"Cached {len(tool._launchpads_cache)} launchpads\n")

        # Example 1: Get latest launch
        print("=" * 60)
        print("Example 1: Latest launch")
        print("=" * 60)
        result = await tool.execute(query_type="latest")
        print(result)
        print()

        # Example 2: Get next upcoming launch
        print("=" * 60)
        print("Example 2: Next upcoming launch")
        print("=" * 60)
        result = await tool.execute(query_type="next")
        print(result)
        print()

        # Example 3: Launches in 2024
        print("=" * 60)
        print("Example 3: Launches in 2024 (limit 3)")
        print("=" * 60)
        result = await tool.execute(query_type="by_date_range", year=2024, limit=3)
        print(result)
        print()

        # Example 4: Falcon 9 launches
        print("=" * 60)
        print("Example 4: Successful Falcon 9 launches (limit 2)")
        print("=" * 60)
        result = await tool.execute(
            query_type="by_rocket",
            rocket_name="Falcon 9",
            success_only=True,
            limit=2
        )
        print(result)
        print()

        # Example 5: Search by mission name
        print("=" * 60)
        print("Example 5: Starlink missions (limit 2)")
        print("=" * 60)
        result = await tool.execute(
            query_type="by_name",
            mission_name="Starlink",
            limit=2
        )
        print(result)
        print()

        # Example 6: Launches from Vandenberg
        print("=" * 60)
        print("Example 6: Recent launch from Vandenberg")
        print("=" * 60)
        result = await tool.execute(
            query_type="by_launchpad",
            launchpad_name="Vandenberg",
            limit=1
        )
        print(result)
        print()

        # Display the OpenAI function schema
        print("=" * 60)
        print("OpenAI Function Schema")
        print("=" * 60)
        import json
        print(json.dumps(LAUNCHES_TOOL_SCHEMA, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
