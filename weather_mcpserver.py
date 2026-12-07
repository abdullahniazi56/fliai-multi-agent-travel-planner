"""Custom MCP server that exposes OpenWeather current weather and forecast as tools."""

from mcp.server.fastmcp import FastMCP

import requests
import os

from dotenv import load_dotenv

load_dotenv()

mcp = FastMCP("weather Server")

OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY")

@mcp.tool() 
def get_current_weather(city: str):
    """Get the current weather for a city."""  # the docstring becomes the tool description

    response = requests.get(
        "https://api.openweathermap.org/data/2.5/weather",
        params={
            "q": city,
            "appid": OPENWEATHER_API_KEY,
            "units": "metric"
        }
    )

    data = response.json()

    # Return OpenWeather's error payload as-is so the client can report it
    if response.status_code != 200:
        return data

    return {
        "city": data["name"],
        "temperature_c" : data["main"]["temp"],
        "feels_like_c": data["main"]["feels_like"],
        "humidity": data["main"]["humidity"],
        "condition": data["weather"][0]["description"],
        "wind_speed": data["wind"]["speed"]
    }


@mcp.tool()
def get_forecast(city : str):
    """Get the upcoming forecast for a city in 3-hour steps."""

    url = (
        "https://api.openweathermap.org/data/2.5/forecast"
    )

    params = {
        "q" : city,
        "appid" : OPENWEATHER_API_KEY,
        "units": "metric"
    }

    response = requests.get(
        url,
        params=params

    )

    data = response.json()

    forecast = []


    # Keep only the next 5 entries (about 15 hours)
    for item in data["list"][:5]:

        forecast.append(
            {
            "datetime": item["dt_txt"],
            "temperature": item["main"]["temp"],
            "weather": item["weather"][0]["description"]
            }
        )
    return {
        "city": city,
        "forecast": forecast
    }

if __name__ == "__main__":
    mcp.run()
    