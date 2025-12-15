"""Example usage of the SpaceX API client.

This demonstrates how to use the SpaceX client to fetch launch data,
use the query builder, and handle errors.
"""

import asyncio
from datetime import datetime

from src.tools.spacex_client import SpaceXClient
from src.tools.query_builder import LaunchQueryBuilder
from src.tools.exceptions import NotFoundError, SpaceXAPIError


async def basic_usage() -> None:
    """Demonstrate basic client usage."""
    async with SpaceXClient() as client:
        # Fetch all launches
        print("Fetching all launches...")
        launches = await client.get_launches()
        print(f"Found {len(launches)} launches")

        # Get a specific launch
        if launches:
            first_launch = launches[0]
            print(f"\nFirst launch: {first_launch.name}")
            print(f"Date: {first_launch.date_utc}")
            print(f"Success: {first_launch.success}")

        # Fetch all rockets
        print("\nFetching all rockets...")
        rockets = await client.get_rockets()
        for rocket in rockets:
            print(f"- {rocket.name} (Active: {rocket.active})")

        # Fetch all launchpads
        print("\nFetching all launchpads...")
        launchpads = await client.get_launchpads()
        for pad in launchpads:
            print(
                f"- {pad.name}: {pad.launch_successes}/{pad.launch_attempts} successful"
            )


async def query_builder_usage() -> None:
    """Demonstrate query builder usage."""
    async with SpaceXClient() as client:
        # Build a complex query for upcoming successful Falcon 9 launches
        print("\nQuerying upcoming launches...")
        query, options = (
            LaunchQueryBuilder()
            .upcoming(True)
            .limit(5)
            .build()
        )

        upcoming_launches = await client.query_launches(query, options)
        print(f"Found {len(upcoming_launches)} upcoming launches")
        for launch in upcoming_launches:
            print(f"- {launch.name} on {launch.date_utc}")

        # Query successful launches in 2020
        print("\nQuerying successful 2020 launches...")
        query, options = (
            LaunchQueryBuilder()
            .successful()
            .date_range("2020-01-01T00:00:00.000Z", "2020-12-31T23:59:59.999Z")
            .limit(10)
            .build()
        )

        launches_2020 = await client.query_launches(query, options)
        print(f"Found {len(launches_2020)} successful launches in 2020")


async def error_handling() -> None:
    """Demonstrate error handling."""
    async with SpaceXClient() as client:
        try:
            # Try to fetch a non-existent launch
            await client.get_launch_by_id("invalid-id-12345")
        except NotFoundError as e:
            print(f"\nExpected error caught: {e}")
        except SpaceXAPIError as e:
            print(f"\nAPI error: {e}")


async def main() -> None:
    """Run all examples."""
    print("=" * 60)
    print("SpaceX API Client Examples")
    print("=" * 60)

    await basic_usage()
    await query_builder_usage()
    await error_handling()

    print("\n" + "=" * 60)
    print("Examples completed!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
