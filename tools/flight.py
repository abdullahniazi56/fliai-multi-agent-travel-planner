
import os
import requests
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("AVIATIONSTACK_API_KEY")


def searchflights(query: str) -> str:
    if not API_KEY:
        return "AVIATIONSTACK_API_KEY is missing."

    url = "https://api.aviationstack.com/v1/flights"

    params = {
        "access_key": API_KEY,
        "limit": 5
    }

    try:
        response = requests.get(
            url,
            params=params,
            timeout=30
        )
        response.raise_for_status()
        data = response.json()

        if "error" in data:
            return f"Aviationstack API error: {data['error']}"

        flights = []

        for flight in data.get("data", [])[:5]:
            airline = flight.get("airline") or {}
            departure = flight.get("departure") or {}
            arrival = flight.get("arrival") or {}

            flights.append(
                f"Airline: {airline.get('name', 'Unknown')}\n"
                f"Departure: {departure.get('airport', 'Unknown')}\n"
                f"Arrival: {arrival.get('airport', 'Unknown')}\n"
                f"Status: {flight.get('flight_status', 'Unknown')}"
            )

        return "\n\n".join(flights) or "No flight results found."

    except requests.RequestException as error:
        return f"Flight API request failed: {error}"
