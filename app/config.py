"""Load and save app configuration from config.json."""

from __future__ import annotations

import json
from copy import deepcopy

from app.paths import ensure_config_file

DEFAULT_CONFIG = {
    "hardware_refresh_seconds": 5,
    "always_on_top": True,
    "frameless": True,
    "locked": False,
    "size_locked": False,
    "date_format": "mdy",
    "temperature_unit": "celsius",
    "update_url": "https://api.github.com/repos/batmay29-sudo/pc-info-widget/releases/latest",
    "auto_check_updates": True,
    "auto_height": True,
    "window_width": 320,
    "window_height": 200,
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

    return config


def save_config(config: dict) -> None:
    path = config_path()
    merged = deepcopy(DEFAULT_CONFIG)
    merged.update(config)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(merged, handle, indent=2)
        handle.write("\n")
