"""Weather data via Open-Meteo (no API key required)."""

from __future__ import annotations

from dataclasses import dataclass

import requests

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"


@dataclass
class WeatherSnapshot:
    """Temperature is stored in Celsius so the display unit can change freely."""

    temperature_c: float | None
    condition: str
    location: str


def _weather_code_label(code: int | None) -> str:
    labels = {
        0: "Clear",
        1: "Mostly clear",
        2: "Partly cloudy",
        3: "Overcast",
        45: "Foggy",
        48: "Rime fog",
        51: "Light drizzle",
        53: "Drizzle",
        55: "Heavy drizzle",
        61: "Light rain",
        63: "Rain",
        65: "Heavy rain",
        71: "Light snow",
        73: "Snow",
        75: "Heavy snow",
        80: "Rain showers",
        81: "Heavy showers",
        95: "Thunderstorm",
    }
    if code is None:
        return "Unavailable"
    return labels.get(code, "Mixed conditions")


def fetch_weather(latitude: float, longitude: float, location: str) -> WeatherSnapshot:
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "current": "temperature_2m,weather_code",
        "temperature_unit": "celsius",
        "timezone": "auto",
    }

    try:
        response = requests.get(OPEN_METEO_URL, params=params, timeout=10)
        response.raise_for_status()
        current = response.json().get("current", {})
        temp = current.get("temperature_2m")
        code = current.get("weather_code")
        return WeatherSnapshot(
            temperature_c=float(temp) if temp is not None else None,
            condition=_weather_code_label(code),
            location=location,
        )
    except (requests.RequestException, TypeError, ValueError):
        return WeatherSnapshot(temperature_c=None, condition="Unavailable", location=location)
