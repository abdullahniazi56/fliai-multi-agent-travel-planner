"""FastAPI layer that exposes the LangGraph travel planner to the React frontend."""

import uuid

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from langchain_core.messages import HumanMessage

from main import app as travel_graph  # renamed to avoid confusion with the FastAPI app


api = FastAPI(title="Fliai API")

# Let the Vite dev server call this API from the browser
api.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class TripRequest(BaseModel):
    query: str


@api.get("/api/health")
def health():
    return {"status": "ok"}



# A plain `def` on purpose: FastAPI runs it in a worker thread, where the
# agents' asyncio.run() calls work. An `async def` would already be inside a running loop.
@api.post("/api/plan")
def plan_trip(request: TripRequest):
    config = {
        "configurable": {
            "thread_id": str(uuid.uuid4())
        }
    }

    result = travel_graph.invoke(
        {
            "messages": [HumanMessage(content=request.query)],
            "user_query": request.query,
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

    # Use .get(): a request blocked by the guardrail never fills the agent keys
    return {
        "allowed": result.get("allowed", False),
        "guardrail_reason": result.get("guardrail_reason", ""),
        "destination": result.get("destination", ""),
        "flights_result": result.get("flights_result", ""),
        "hotel_result": result.get("hotel_result", ""),
        "weather_result": result.get("weather_result", ""),
        "itinerary": result.get("itinerary", ""),
        "selected_agents": result.get("selected_agents", []),
        "supervisor_reasoning": result.get("supervisor_reasoning", ""),
    }