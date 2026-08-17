"""Auto-detect location from public IP geolocation services."""

from __future__ import annotations

from dataclasses import dataclass

import requests

GEO_PROVIDERS = (
    "https://ipwho.is/",
    "http://ip-api.com/json/?fields=status,message,city,region,regionName,lat,lon",
)

US_STATE_ABBREVIATIONS = {
    "alabama": "AL",
    "alaska": "AK",
    "arizona": "AZ",
    "arkansas": "AR",
    "california": "CA",
    "colorado": "CO",
    "connecticut": "CT",
    "delaware": "DE",
    "district of columbia": "DC",
    "florida": "FL",
    "georgia": "GA",
    "hawaii": "HI",
    "idaho": "ID",
    "illinois": "IL",
    "indiana": "IN",
    "iowa": "IA",
    "kansas": "KS",
    "kentucky": "KY",
    "louisiana": "LA",
    "maine": "ME",
    "maryland": "MD",
    "massachusetts": "MA",
    "michigan": "MI",
    "minnesota": "MN",
    "mississippi": "MS",
    "missouri": "MO",
    "montana": "MT",
    "nebraska": "NE",
    "nevada": "NV",
    "new hampshire": "NH",
    "new jersey": "NJ",
    "new mexico": "NM",
    "new york": "NY",
    "north carolina": "NC",
    "north dakota": "ND",
    "ohio": "OH",
    "oklahoma": "OK",
    "oregon": "OR",
    "pennsylvania": "PA",
    "puerto rico": "PR",
    "rhode island": "RI",
    "south carolina": "SC",
    "south dakota": "SD",
    "tennessee": "TN",
    "texas": "TX",
    "utah": "UT",
    "vermont": "VT",
    "virginia": "VA",
    "washington": "WA",
    "west virginia": "WV",
    "wisconsin": "WI",
    "wyoming": "WY",
}


@dataclass
class GeoLocation:
    latitude: float
    longitude: float
    city_label: str


def abbreviate_region(name: str, code: str = "") -> str:
    """Prefer a short region code so labels stay compact, e.g. 'Kansas' -> 'KS'."""
    code = code.strip()
    if 1 <= len(code) <= 3:
        return code.upper()

    name = name.strip()
    abbreviation = US_STATE_ABBREVIATIONS.get(name.lower())
    if abbreviation:
        return abbreviation

    return name


def _label_from_payload(payload: dict) -> str | None:
    city = str(payload.get("city") or "").strip()
    region_name = str(payload.get("region") or payload.get("regionName") or "").strip()
    region_code = str(payload.get("region_code") or "").strip()

    # ip-api.com returns the short code in "region" and the full name in "regionName".
    if payload.get("regionName") and payload.get("region"):
        region_code = str(payload["region"]).strip()
        region_name = str(payload["regionName"]).strip()

    region = abbreviate_region(region_name, region_code)

    if city and region:
        return f"{city}, {region}"
    if city:
        return city
    if region:
        return region
    return None


def _parse_provider(url: str, payload: dict) -> GeoLocation | None:
    if "ipwho.is" in url:
        if not payload.get("success", True):
            return None
        lat = payload.get("latitude")
        lon = payload.get("longitude")
    else:
        if payload.get("status") != "success":
            return None
        lat = payload.get("lat")
        lon = payload.get("lon")

    label = _label_from_payload(payload)
    if lat is None or lon is None or not label:
        return None

    return GeoLocation(latitude=float(lat), longitude=float(lon), city_label=label)


def detect_location() -> GeoLocation | None:
    for url in GEO_PROVIDERS:
        try:
            response = requests.get(url, timeout=8)
            response.raise_for_status()
            location = _parse_provider(url, response.json())
            if location:
                return location
        except (requests.RequestException, TypeError, ValueError):
            continue
    return None
