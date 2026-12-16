"""
Fliai - a multi-agent travel planner built with LangGraph.

Graph flow:
    START -> guardrail -> destination -> supervisor
          -> flight -> hotel -> weather   (only the agents the supervisor selected)
          -> itinerary -> END

A request blocked by the guardrail ends right after the guardrail node.
"""

from dotenv import load_dotenv
import os
import re
import json
import operator
import psycopg
import asyncio

from typing import TypedDict, Annotated

from psycopg.rows import dict_row
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.graph import StateGraph, END, START
from langchain_core.messages import AnyMessage, AIMessage, HumanMessage, SystemMessage
from langchain_groq import ChatGroq

from mcp_client import (
    tavily_mcp_search,
    aviation_mcp_call,
    extract_destination,
    forecast_mcp_search,
    weather_mcp_search,
    tool_text
)

load_dotenv()

llm = ChatGroq(
    model="openai/gpt-oss-120b",
    temperature=0
)

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise ValueError("DATABASE_URL is missing from .env")


# Shared state passed between nodes. Each node returns only the keys it updates.
class TravelState(TypedDict):
    user_query: str
    messages: Annotated[list[AnyMessage], operator.add]  # operator.add appends instead of overwriting
    flights_result: str
    hotel_result: str
    weather_result: str
    itinerary: str
    llm_calls: int
    destination: str
    allowed: bool
    guardrail_reason: str
    selected_agents: list[str]
    supervisor_reasoning: str


# Prompts are filled with str.format(), so literal JSON braces are escaped as {{ }}.
GUARDRAIL_PROMPT = """
You are an input guardrail for a travel planning app.

Allow the request ONLY if it is about travel: trips, destinations, flights,
hotels, weather at a destination, itineraries, or travel budget.

Reject it if it is not about travel, is harmful, or is gibberish.

Return ONLY JSON in this exact format, nothing else:
{{"allowed": true, "reason": ""}}

If rejected, write a short friendly reason in "reason".

User request:
{query}
"""


SUPERVISOR_PROMPT = """
You are the supervisor of a multi-agent travel planning system.

Decide which specialist agents are needed for the user's request.

Available agents:
- flight_agent: flights, airports, airlines, routes, airfare
- hotel_agent: hotels, stays, accommodation, where to stay
- weather_agent: weather, climate, forecast, what to pack

Rules:
- Choose ONLY the agents the request really needs.
- If the user asks for a full trip plan, choose all three.
- Do not include itinerary_agent; it always runs at the end.

Return ONLY JSON in this exact format, nothing else:
{{"selected_agents": ["flight_agent", "hotel_agent", "weather_agent"], "reasoning": ""}}

User request:
{query}
"""


FLIGHT_AGENT_PROMPT = """
You are a travel flight expert.

User Query:
{query}

Destination:
{destination}

Airport Information:
{airport_data}

Airline Information:
{airline_data}

Rules:
- The destination is ALWAYS: {destination}. Never change it.
- If the user gave only one city, treat it as the destination.
- If the departure city is not mentioned, write "Departure city not provided"
  and do NOT invent one.
- Do not suggest any other city or country.

Generate:

1. Departure airport (only if the user mentioned a departure city)
2. Arrival airport in {destination}
3. Airlines serving this route
4. Typical flight duration
5. Estimated airfare range
6. Peak season pricing warning
7. Booking advice

Return concise travel guidance.
"""



def guardrail_agent(state: TravelState):
    query = state["user_query"].strip()

    # Cheap pre-check that needs no LLM call
    if len(query) < 3:
        return {
            "allowed": False,
            "guardrail_reason": "Please tell me about the trip you want to plan.",
            "messages": [AIMessage(content="Guardrail: request too short.")]
        }

    # The model may wrap the JSON in extra text, so slice from the first '{' to the last '}'
    try:
        response = llm.invoke([
            SystemMessage(content="You are a strict input validator. Return JSON only."),
            HumanMessage(content=GUARDRAIL_PROMPT.format(query=query))
        ])

        text = response.content
        json_text = text[text.index("{"): text.rindex("}") + 1]
        result = json.loads(json_text)

        allowed = bool(result.get("allowed", False))
        reason = result.get("reason", "")

    except Exception as e:
        # Fail closed: if validation itself fails, block the request rather than let it through
        allowed = False
        reason = f"Could not validate the request: {e}"

    return {
        "allowed": allowed,
        "guardrail_reason": reason,
        "messages": [AIMessage(content=f"Guardrail: {'allowed' if allowed else 'blocked'}")],
        "llm_calls": state.get("llm_calls", 0) + 1
    }


def route_after_guardrail(state: TravelState):
    # Conditional edge: blocked requests end the graph here
    if state.get("allowed"):
        return "destination_agent"
    return END


# Specialists always run in this order, whatever order the LLM returns them in
AGENT_ORDER = ["flight_agent", "hotel_agent", "weather_agent"]


def supervisor_agent(state: TravelState):
    try:
        response = llm.invoke([
            SystemMessage(content="You route work to specialist agents. Return JSON only."),
            HumanMessage(content=SUPERVISOR_PROMPT.format(query=state["user_query"]))
        ])

        text = response.content
        result = json.loads(text[text.index("{"): text.rindex("}") + 1])

        # Drop any agent names the LLM made up
        selected = [a for a in result.get("selected_agents", []) if a in AGENT_ORDER]
        reasoning = result.get("reasoning", "")

    except Exception as e:
        # Fail open: running every agent is safe, just slower
        selected = AGENT_ORDER
        reasoning = f"Supervisor failed, running all agents: {e}"

    return {
        "selected_agents": selected,
        "supervisor_reasoning": reasoning,
        "messages": [AIMessage(content=f"Supervisor chose: {selected or 'only itinerary'}")],
        "llm_calls": state.get("llm_calls", 0) + 1
    }


def next_agent(state: TravelState, after: str = None):
    """Return the next selected specialist after `after`, or itinerary_agent if none is left."""
    selected = state.get("selected_agents", [])

    if after is None:
        start = 0                              # called right after the supervisor
    else:
        start = AGENT_ORDER.index(after) + 1   # continue after the agent that just ran

    for agent in AGENT_ORDER[start:]:
        if agent in selected:
            return agent

    return "itinerary_agent"


def route_from_supervisor(state: TravelState):
    return next_agent(state)


def route_after(agent_name: str):
    # Closure: each router remembers which agent it runs after
    def route(state: TravelState):
        return next_agent(state, after=agent_name)
    return route


def destination_agent(state: TravelState):
    # Extract the destination once so every agent works on the same city
    city = extract_destination(state["user_query"])

    return {
        "destination": city,
        "messages": [AIMessage(content=f"Destination: {city}")]
    }


def flight_agent(state: TravelState):
    query = state["user_query"]

    try:
        # Nodes are synchronous, so each async MCP call runs in its own event loop
        airports = asyncio.run(
            aviation_mcp_call("list_airports")
        )

        airlines = asyncio.run(
            aviation_mcp_call("list_airlines")
        )

        prompt = FLIGHT_AGENT_PROMPT.format(
            query=query,
            destination=state["destination"],
            # Truncate tool output to keep the prompt small
            airport_data=str(airports)[:3000],
            airline_data=str(airlines)[:3000]
        )

        response = llm.invoke([
            SystemMessage(
                content="You are an expert travel flight planner."
            ),
            HumanMessage(content=prompt)
        ])

        flight_data = response.content

    except Exception as e:
        flight_data = f"Flight info unavailable: {str(e)}"

    return {
        "flights_result": flight_data,
        "messages": [AIMessage(content="Flight results fetched.")],
        "llm_calls": state.get("llm_calls", 0) + 1
    }


def hotel_agent(state: TravelState):
    query = f"Best hotels for {state['destination']}"

    try:
        raw = asyncio.run(tavily_mcp_search(query))

        text = tool_text(raw)
        data = json.loads(text)

        # Top 5 results as Markdown links, rendered by the frontend
        lines = []

        for item in data.get("results", [])[:5]:
            # Strip brackets from the title so the Markdown link doesn't break
            title = re.sub(r"[\[\]]", "", item.get("title", "Hotel"))
            url = item.get("url", "")
            # Web snippets contain their own Markdown (#, |, *); remove it so a snippet
            # can't turn into a huge heading or a broken table inside the list
            content = re.sub(r"[#*_`>|\[\]]", " ", item.get("content", ""))
            content = " ".join(content.split())[:200]

            lines.append(f"- **[{title}]({url})**")
            lines.append(f"  {content}...")

        hotel_data = "\n".join(lines) or "No hotel results found."

    except Exception as e:
        hotel_data = f"Hotel info unavailable: {str(e)}"

    return {
        "hotel_result": hotel_data,
        "messages": [AIMessage(content="Hotel results fetched.")]
    }


def weather_agent(state: TravelState):

    try:
        city = state["destination"]

        weather_data = asyncio.run(
            weather_mcp_search(city)
        )

        forecast_data = asyncio.run(
            forecast_mcp_search(city)
        )

        # MCP tools return a list of content blocks; extract the text, then parse the JSON
        current = json.loads(tool_text(weather_data))
        forecast = json.loads(tool_text(forecast_data))

        # For an unknown city the server returns OpenWeather's error payload instead
        if "temperature_c" not in current:
            raise ValueError(current.get("message", "weather not found"))

        lines = [
            f"**{current['city']}**",
            "",
            f"🌡 {current['temperature_c']}°C (feels like {current['feels_like_c']}°C), "
            f"{current['condition']}, humidity {current['humidity']}%, "
            f"wind {current['wind_speed']} m/s",
            "",
            "**Forecast:**",
        ]

        for item in forecast.get("forecast", []):
            lines.append(
                f"- {item['datetime']}: {item['temperature']}°C, {item['weather']}"
            )

        weather_text = "\n".join(lines)

    except Exception as e:
        weather_text = f"Weather info unavailable: {str(e)}"

    return {
        "weather_result": weather_text,
        "messages": [
            AIMessage(content="Weather information fetched.")
        ]
    }


def itinerary_agent(state: TravelState):

    prompt = f"""
    Create a travel itinerary.

    Destination:
    {state['destination']}

    User Query:
    {state['user_query']}

    Flight Results:
    {state.get('flights_result', '')}

    Hotel Results:
    {state.get('hotel_result', '')}

    Weather Information:
    {state.get('weather_result', '')}

    Rules:
    - Plan ONLY for {state['destination']}.
    - Use the hotel and weather data given above. Do not make up other cities.
    - If some data says "unavailable", mention it briefly and continue.
    - Answer what the user actually asked. If they only asked about weather
      (or only hotels / only flights), give a short focused answer, not a full trip plan.
    - Ignore sections that are empty.
    """

    response = llm.invoke([
        SystemMessage(
            content="You are an expert travel planner."
        ),
        HumanMessage(content=prompt)
    ])

    return {
        "itinerary": response.content,
        "messages": [response],
        "llm_calls": state.get("llm_calls", 0) + 1
    }


graph = StateGraph(TravelState)

graph.add_node("guardrail_agent", guardrail_agent)
graph.add_node("destination_agent", destination_agent)
graph.add_node("supervisor_agent", supervisor_agent)
graph.add_node("flight_agent", flight_agent)
graph.add_node("hotel_agent", hotel_agent)
graph.add_node("weather_agent", weather_agent)
graph.add_node("itinerary_agent", itinerary_agent)

graph.add_edge(START, "guardrail_agent")
graph.add_conditional_edges(
    "guardrail_agent",
    route_after_guardrail,
    {"destination_agent": "destination_agent", END: END}
)
graph.add_edge("destination_agent", "supervisor_agent")

# Every router can return any of these node names
ROUTE_MAP = {
    "flight_agent": "flight_agent",
    "hotel_agent": "hotel_agent",
    "weather_agent": "weather_agent",
    "itinerary_agent": "itinerary_agent",
}

graph.add_conditional_edges("supervisor_agent", route_from_supervisor, ROUTE_MAP)
graph.add_conditional_edges("flight_agent", route_after("flight_agent"), ROUTE_MAP)
graph.add_conditional_edges("hotel_agent", route_after("hotel_agent"), ROUTE_MAP)
graph.add_conditional_edges("weather_agent", route_after("weather_agent"), ROUTE_MAP)

graph.add_edge("itinerary_agent", END)


# Checkpointer settings required by PostgresSaver: autocommit so setup() commits its tables,
# dict_row because rows are read by column name, and no prepared statements
_conn = psycopg.connect(
    DATABASE_URL,
    autocommit=True,
    prepare_threshold=0,
    row_factory=dict_row
)
checkpointer = PostgresSaver(_conn)
checkpointer.setup()

app = graph.compile(checkpointer=checkpointer)


if __name__ == "__main__":
    import uuid

    # A new thread_id per run, so every request starts with empty memory
    config = {
        "configurable": {
            "thread_id": str(uuid.uuid4())
        }
    }

    user_input = input("Enter travel request: ")

    result = app.invoke(
        {
            "messages": [HumanMessage(content=user_input)],
            "user_query": user_input,
            "destination": "",
            "flights_result": "",
            "hotel_result": "",
            "weather_result": "",
            "itinerary": "",
            "llm_calls": 0,
            "allowed": False,
            "guardrail_reason": "",
            "selected_agents": [],
            "supervisor_reasoning": ""
        },
        config=config
    )

    print("\n===== STEPS =====\n")
    for msg in result["messages"][:-1]:
        print("-", msg.content)

    if not result.get("allowed"):
        print("\n🚫 Request blocked:", result.get("guardrail_reason"))
    else:
        print("\nSupervisor:", result.get("selected_agents"), "-", result.get("supervisor_reasoning"))
        print("\n===== FINAL ITINERARY =====\n")
        print(result["itinerary"])

    print(f"\n(LLM calls: {result.get('llm_calls', 0)})")
