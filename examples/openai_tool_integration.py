"""Example showing how the launches tool integrates with OpenAI function calling."""

import asyncio
import json
from src.tools.spacex_client import SpaceXClient
from src.tools.launches import LaunchesTool, LAUNCHES_TOOL_SCHEMA


async def simulate_openai_tool_call(tool: LaunchesTool, function_call: dict) -> str:
    """Simulate an OpenAI tool call.

    Args:
        tool: The LaunchesTool instance
        function_call: The function call dict from OpenAI with 'name' and 'arguments'

    Returns:
        The tool execution result as a string
    """
    # Parse the arguments (in real OpenAI integration, this comes as a JSON string)
    if isinstance(function_call["arguments"], str):
        arguments = json.loads(function_call["arguments"])
    else:
        arguments = function_call["arguments"]

    # Execute the tool
    result = await tool.execute(**arguments)
    return result


async def main():
    """Demonstrate OpenAI-style tool calling integration."""

    async with SpaceXClient() as client:
        tool = LaunchesTool(client)
        await tool.warm_cache()

        print("=" * 70)
        print("OpenAI Function Calling Integration Demo")
        print("=" * 70)
        print()

        # Scenario 1: User asks "When was the last SpaceX launch?"
        print("User: When was the last SpaceX launch?")
        print()
        print("OpenAI would generate this function call:")
        function_call_1 = {
            "name": "search_launches",
            "arguments": {
                "query_type": "latest"
            }
        }
        print(json.dumps(function_call_1, indent=2))
        print()

        result_1 = await simulate_openai_tool_call(tool, function_call_1)
        print("Tool Response:")
        print(result_1)
        print("\n" + "=" * 70 + "\n")

        # Scenario 2: User asks "Show me successful Falcon 9 launches from 2024"
        print("User: Show me successful Falcon 9 launches from 2024")
        print()
        print("OpenAI would generate this function call:")
        function_call_2 = {
            "name": "search_launches",
            "arguments": {
                "query_type": "by_rocket",
                "rocket_name": "Falcon 9",
                "year": 2024,
                "success_only": True,
                "limit": 5
            }
        }
        print(json.dumps(function_call_2, indent=2))
        print()

        result_2 = await simulate_openai_tool_call(tool, function_call_2)
        print("Tool Response:")
        print(result_2)
        print("\n" + "=" * 70 + "\n")

        # Scenario 3: User asks "What launches are coming up next?"
        print("User: What launches are coming up next?")
        print()
        print("OpenAI would generate this function call:")
        function_call_3 = {
            "name": "search_launches",
            "arguments": {
                "query_type": "all_upcoming",
                "limit": 3
            }
        }
        print(json.dumps(function_call_3, indent=2))
        print()

        result_3 = await simulate_openai_tool_call(tool, function_call_3)
        print("Tool Response:")
        print(result_3)
        print("\n" + "=" * 70 + "\n")

        # Show the complete tool schema for OpenAI
        print("Complete Tool Schema for OpenAI API:")
        print(json.dumps(LAUNCHES_TOOL_SCHEMA, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
