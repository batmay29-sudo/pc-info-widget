"""Load and save app configuration from config.json."""

from __future__ import annotations

import json
from copy import deepcopy

from app.geolocation import detect_location
from app.paths import ensure_config_file

DEFAULT_CONFIG = {
    "latitude": 40.7128,
    "longitude": -74.0060,
    "city_label": "Local",
    "auto_location": True,
    "weather_refresh_seconds": 600,
    "hardware_refresh_seconds": 5,
    "always_on_top": True,
    "frameless": True,
    "locked": False,
    "size_locked": False,
    "date_format": "mdy",
    "temperature_unit": "celsius",
    "weather_unit": "fahrenheit",
    "update_url": "",
    "auto_check_updates": True,
    "auto_height": True,
    "window_width": 320,
    "window_height": 280,
    "window_x": 80,
    "window_y": 80,
}


def config_path():
    return ensure_config_file()


def load_config() -> dict:
    path = config_path()
    config = deepcopy(DEFAULT_CONFIG)

    with path.open(encoding="utf-8") as handle:
        loaded = json.load(handle)
        if loaded:
            config.update(loaded)

    if config.get("auto_location", True):
        config = apply_auto_location(config)

    return config


def apply_auto_location(config: dict) -> dict:
    location = detect_location()
    if location is None:
        return config

    config["latitude"] = location.latitude
    config["longitude"] = location.longitude
    config["city_label"] = location.city_label
    save_config(config)
    return config


def save_config(config: dict) -> None:
    path = config_path()
    merged = deepcopy(DEFAULT_CONFIG)
    merged.update(config)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(merged, handle, indent=2)
        handle.write("\n")
