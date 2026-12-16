# ✈️ Fliai – Multi-Agent AI Travel Planner

Fliai plans trips with a team of AI agents. You type a request such as *"Lahore to Dubai, 3 day trip"*, and the agents look up real flight, hotel and weather data, then write a day-by-day itinerary.

It is built with **LangGraph** for the agent workflow, **MCP servers** for the data sources, a **FastAPI** backend and a **React** frontend.

## Demo

https://github.com/user-attachments/assets/d2f24152-cb7d-4ef0-8e58-f1db57c11cd1

---

## Features

- **Supervisor agent with dynamic routing.** An LLM supervisor reads the request and runs only the agents it needs. A weather question runs only the weather agent, while a full trip request runs all of them.
- **Input guardrail.** Requests that are not about travel are rejected before any other agent or API is called.
- **Three MCP servers:**
  - **Tavily**: web search for hotels (remote, over HTTP)
  - **Aviationstack**: airports and airlines (local, over stdio)
  - **Weather**: a custom MCP server built for this project on top of the OpenWeather API (local, over stdio)
- **Persistent state.** Every graph step is checkpointed in PostgreSQL with LangGraph's `PostgresSaver`.
- **Web UI.** A React frontend shows the itinerary, flight, hotel and weather results as cards, with Markdown rendering and clickable hotel links.

---

## Architecture

```mermaid
flowchart LR
    UI[React frontend] -->|POST /api/plan| API[FastAPI]
    API --> G

    subgraph G[LangGraph workflow]
        direction LR
        GR[Guardrail] -->|allowed| D[Destination]
        GR -->|blocked| E1((END))
        D --> S[Supervisor]
        S --> F[Flight agent]
        S --> H[Hotel agent]
        S --> W[Weather agent]
        S --> I[Itinerary agent]
        F --> I
        H --> I
        W --> I
        I --> E2((END))
    end

    F -.-> AV[(Aviationstack MCP)]
    H -.-> TV[(Tavily MCP)]
    W -.-> WE[(Weather MCP)]
    G -.-> PG[(PostgreSQL)]
```

The supervisor picks any subset of the flight, hotel and weather agents. They always run in that fixed order, and the itinerary agent always runs last to write the final answer.

| Node | What it does |
|---|---|
| `guardrail_agent` | Lets only travel requests through. It *fails closed*: if validation itself fails, the request is blocked. |
| `destination_agent` | Extracts the destination once, so every agent works on the same city. |
| `supervisor_agent` | Chooses the specialist agents. It *fails open*: if it fails, all agents run. |
| `flight_agent` | Airport and airline data from Aviationstack, summarised by the LLM. |
| `hotel_agent` | Top hotel results from Tavily, as Markdown links. |
| `weather_agent` | Current weather and a short forecast from the custom weather server. |
| `itinerary_agent` | Combines everything into the final answer. |

---

## Tech stack

| Layer | Tools |
|---|---|
| Agents | LangGraph, LangChain, Groq (`openai/gpt-oss-120b`) |
| Tools | MCP (`langchain-mcp-adapters`, FastMCP), Tavily, Aviationstack, OpenWeather |
| Backend | FastAPI, Uvicorn |
| Database | PostgreSQL (`langgraph-checkpoint-postgres`, psycopg 3) |
| Frontend | React 19, Vite, react-markdown, lucide-react |

---

## Project structure

```
fliai/
├── main.py               # LangGraph state, agents, routing and graph (also a CLI)
├── api.py                # FastAPI endpoints used by the frontend
├── mcp_client.py         # Connects to the three MCP servers
├── weather_mcpserver.py  # Custom OpenWeather MCP server
├── requirements.txt
├── .env.example          # Environment variables to fill in
└── frontend/             # React + Vite app
    └── src/App.jsx
```

---

## Running it locally

### 1. Prerequisites
- Python 3.13 or newer
- Node.js 20 or newer
- PostgreSQL, running locally
- API keys for [Groq](https://console.groq.com), [Tavily](https://app.tavily.com), [Aviationstack](https://aviationstack.com) and [OpenWeather](https://openweathermap.org/api)

### 2. Backend
```bash
git clone https://github.com/abdullahniazi56/fliai-multi-agent-travel-planner.git
cd fliai-multi-agent-travel-planner

python -m venv fliaienv
fliaienv\Scripts\activate            # macOS/Linux: source fliaienv/bin/activate
pip install -r requirements.txt
```

### 3. Aviationstack MCP server
This project uses the open-source [aviationstack-mcp](https://github.com/Pradumnasaraf/aviationstack-mcp) server. Clone it inside the project folder and set it up by following its README:
```bash
git clone https://github.com/Pradumnasaraf/aviationstack-mcp.git
```

### 4. Environment variables
Copy `.env.example` to `.env` and fill in your keys and database URL.

### 5. Paths
`mcp_client.py` holds the full paths to the Aviationstack Python executable and to `weather_mcpserver.py`. Change them to match where you cloned the project.

### 6. Run
```bash
# Terminal 1: backend (http://localhost:8000, API docs at /docs)
uvicorn api:api --reload --port 8000

# Terminal 2: frontend (http://localhost:5173)
cd frontend
npm install
npm run dev
```

You can also run the graph in the terminal without the web UI:
```bash
python main.py
```

---

## Example requests

| Request | Agents that run |
|---|---|
| `Lahore to Dubai 3 day trip` | flight → hotel → weather → itinerary |
| `weather in Istanbul tomorrow` | weather → itinerary |
| `best hotels in Jeddah` | hotel → itinerary |
| `teach me python` | blocked by the guardrail |

---

## Acknowledgements

The project started from the *Multi-Agent AI Systems with LangGraph* series by [Code With Aarohi](https://www.youtube.com/playlist?list=PLEQRwDHq07hk). On top of the series, this version adds a FastAPI + React frontend, a separate destination node, a guardrail that ends the graph through a conditional edge, and formatted tool output.
