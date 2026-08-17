"""App version, read from the VERSION file shared with the installer."""

from __future__ import annotations

from app.paths import app_dir, bundle_dir

FALLBACK_VERSION = "1.0.0"


def _version_candidates():
    bundled = bundle_dir()
    if bundled:
        yield bundled / "VERSION"
    yield app_dir() / "VERSION"


def get_version() -> str:
    for candidate in _version_candidates():
        try:
            text = candidate.read_text(encoding="utf-8").strip()
        except OSError:
            continue
        if text:
            return text
    return FALLBACK_VERSION


def parse_version(value: str) -> tuple[int, ...]:
    """Turn '1.2.3' or 'v1.2' into a comparable tuple; unknown parts become 0."""
    cleaned = value.strip().lstrip("vV")
    parts: list[int] = []
    for chunk in cleaned.split("."):
        digits = ""
        for char in chunk:
            if not char.isdigit():
                break
            digits += char
        parts.append(int(digits) if digits else 0)

    while len(parts) < 3:
        parts.append(0)
    return tuple(parts)


def is_newer(candidate: str, current: str) -> bool:
    return parse_version(candidate) > parse_version(current)
