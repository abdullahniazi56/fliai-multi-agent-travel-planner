
"""
MCP client: connects to the Tavily, Aviationstack and custom weather MCP servers
and exposes their tools as plain async functions for the agents.
"""

import os
import sys
import json

from dotenv import load_dotenv
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_groq import ChatGroq


load_dotenv()

TAVILY_API = os.getenv("TAVILY_API_KEY")
AVIATIONSTACK_API = os.getenv("AVIATIONSTACK_API_KEY")
OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY")


# Tavily is a remote server (HTTP). Aviationstack and weather are local servers that the
# client starts as subprocesses and talks to over stdio.
client = MultiServerMCPClient(
    {
        "tavily": {
            "transport": "streamable_http",
            "url": (
                f"https://mcp.tavily.com/mcp/"
                f"?tavilyApiKey={TAVILY_API}"
            )
        },

        "aviationstack": {
            "transport": "stdio",
            # Aviationstack has its own virtual environment, so use that Python
            "command": r"C:\Users\user\Documents\fliai\aviationstack-mcp\.venv\Scripts\python.exe",
            "args": [
                "-m",
                "aviationstack_mcp",
                "mcp",
                "run"
            ],
            "env": {
                "AVIATION_STACK_API_KEY": AVIATIONSTACK_API
            }
        },

        "weather": {
            "transport": "stdio",
            "command": sys.executable,
            "args": [
                r"C:\Users\user\Documents\fliai\weather_mcpserver.py"
            ],
            "env": {
                "OPENWEATHER_API_KEY": OPENWEATHER_API_KEY
            }
        }
    }
)


search_tool = None
aviation_tool = {}
weather_tool = None
forecast_tool = None
all_tools = {}


async def initialize_mcp():
    """Load the tools from all servers once and cache them (get_tools() starts every server)."""

    global search_tool, aviation_tool
    global weather_tool, forecast_tool, all_tools

    if all_tools:
        return

    tools = await client.get_tools()

    print("\nAvailable MCP Tools:\n")

    for tool in tools:
        print(tool.name)

    all_tools = {
        tool.name: tool
        for tool in tools
    }

    search_tool = all_tools.get("tavily_search")

    aviation_tool = {
        tool.name: tool
        for tool in tools
        if tool.name in {
            "list_airports",
            "list_airlines"
        }
    }

    weather_tool = all_tools.get("get_current_weather")
    forecast_tool = all_tools.get("get_forecast")


async def tavily_mcp_search(query: str):

    await initialize_mcp()

    if search_tool is None:
        return "Tavily search tool unavailable"

    result = await search_tool.ainvoke(
        {
            "query": query
        }
    )

    return result


async def aviation_mcp_call(
    tool_name: str,
    tool_args: dict = None
):

    await initialize_mcp()

    tool = aviation_tool.get(tool_name)

    if tool is None:
        return f"Aviation tool '{tool_name}' unavailable"

    result = await tool.ainvoke(
        tool_args or {}
    )

    return result


async def get_airports():

    return await aviation_mcp_call("list_airports")


async def get_airlines():

    return await aviation_mcp_call("list_airlines")


async def initialize_weather_tools():

    await initialize_mcp()

    if weather_tool is None:
        raise RuntimeError("Current weather tool unavailable")

    if forecast_tool is None:
        raise RuntimeError("Forecast tool unavailable")


async def weather_mcp_search(city: str):

    await initialize_weather_tools()

    return await weather_tool.ainvoke(
        {
            "city": city
        }
    )


async def forecast_mcp_search(city: str):

    await initialize_weather_tools()

    return await forecast_tool.ainvoke(
        {
            "city": city
        }
    )


llm = ChatGroq(
    model="openai/gpt-oss-120b",
    temperature=0
)


def extract_destination(query: str):
    """Ask the LLM for the destination city or country in the user's request."""

    prompt = f"""
    Extract only the destination city or country.

    Query:
    {query}

    Return only destination name.
    Do not provide any explanation.
    """

    response = llm.invoke(prompt)

    return response.content.strip()


def tool_text(result):
    """MCP tools return a list of content blocks; join their text parts into one string."""
    if isinstance(result, list):
        return "\n".join(
            block.get("text", "") for block in result if isinstance(block, dict)
        )
    return str(result)

    