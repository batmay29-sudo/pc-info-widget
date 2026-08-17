"""Resolve app directories for dev and PyInstaller builds."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path


def is_frozen() -> bool:
    return getattr(sys, "frozen", False)


def app_dir() -> Path:
    """Directory where config.json should live (folder containing the exe)."""
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def bundle_dir() -> Path | None:
    """PyInstaller extraction directory, when running as one-file exe."""
    if is_frozen() and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return None


def ensure_config_file() -> Path:
    """Create config.json beside the exe on first run."""
    config = app_dir() / "config.json"
    if config.exists():
        return config

    candidates = [
        app_dir() / "config.example.json",
    ]
    bundled = bundle_dir()
    if bundled:
        candidates.append(bundled / "config.example.json")

    for candidate in candidates:
        if candidate.exists():
            shutil.copy2(candidate, config)
            return config

    config.write_text("{}\n", encoding="utf-8")
    return config
