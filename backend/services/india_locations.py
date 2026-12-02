"""
india_locations.py - India-only location, place, city, state, and coordinate search.
"""

import logging
import math
import re
from typing import Any

import httpx

logger = logging.getLogger(__name__)

# India bounding box (includes Andaman & Nicobar and Lakshadweep)
INDIA_LAT_MIN = 6.0
INDIA_LAT_MAX = 37.8
INDIA_LON_MIN = 68.0
INDIA_LON_MAX = 97.6

CURATED_INDIA_PLACES: list[dict[str, Any]] = [
    {"name": "New Delhi", "state": "Delhi", "district": "New Delhi", "region": "North", "lat": 28.6139, "lon": 77.2090, "elevation": 216},
    {"name": "Mumbai", "state": "Maharashtra", "district": "Mumbai", "region": "West", "lat": 19.0760, "lon": 72.8777, "elevation": 14},
    {"name": "Bengaluru", "state": "Karnataka", "district": "Bengaluru Urban", "region": "South", "lat": 12.9716, "lon": 77.5946, "elevation": 920},
    {"name": "Chennai", "state": "Tamil Nadu", "district": "Chennai", "region": "South", "lat": 13.0827, "lon": 80.2707, "elevation": 6},
    {"name": "Kolkata", "state": "West Bengal", "district": "Kolkata", "region": "East", "lat": 22.5726, "lon": 88.3639, "elevation": 9},
    {"name": "Hyderabad", "state": "Telangana", "district": "Hyderabad", "region": "South", "lat": 17.3850, "lon": 78.4867, "elevation": 505},
    {"name": "Pune", "state": "Maharashtra", "district": "Pune", "region": "West", "lat": 18.5204, "lon": 73.8567, "elevation": 560},
    {"name": "Ahmedabad", "state": "Gujarat", "district": "Ahmedabad", "region": "West", "lat": 23.0225, "lon": 72.5714, "elevation": 53},
    {"name": "Jaipur", "state": "Rajasthan", "district": "Jaipur", "region": "North", "lat": 26.9124, "lon": 75.7873, "elevation": 431},
    {"name": "Kochi", "state": "Kerala", "district": "Ernakulam", "region": "South", "lat": 9.9312, "lon": 76.2673, "elevation": 4},
    {"name": "Thiruvananthapuram", "state": "Kerala", "district": "Thiruvananthapuram", "region": "South", "lat": 8.5241, "lon": 76.9366, "elevation": 10},
    {"name": "Lucknow", "state": "Uttar Pradesh", "district": "Lucknow", "region": "North", "lat": 26.8467, "lon": 80.9462, "elevation": 123},
    {"name": "Varanasi", "state": "Uttar Pradesh", "district": "Varanasi", "region": "North", "lat": 25.3176, "lon": 82.9739, "elevation": 81},
    {"name": "Agra", "state": "Uttar Pradesh", "district": "Agra", "region": "North", "lat": 27.1767, "lon": 78.0081, "elevation": 171},
    {"name": "Chandigarh", "state": "Chandigarh", "district": "Chandigarh", "region": "North", "lat": 30.7333, "lon": 76.7794, "elevation": 321},
    {"name": "Amritsar", "state": "Punjab", "district": "Amritsar", "region": "North", "lat": 31.6340, "lon": 74.8723, "elevation": 234},
    {"name": "Shimla", "state": "Himachal Pradesh", "district": "Shimla", "region": "North", "lat": 31.1048, "lon": 77.1734, "elevation": 2206},
    {"name": "Manali", "state": "Himachal Pradesh", "district": "Kullu", "region": "North", "lat": 32.2432, "lon": 77.1892, "elevation": 2050},
    {"name": "Srinagar", "state": "Jammu and Kashmir", "district": "Srinagar", "region": "North", "lat": 34.0837, "lon": 74.7973, "elevation": 1585},
    {"name": "Leh", "state": "Ladakh", "district": "Leh", "region": "North", "lat": 34.1526, "lon": 77.5771, "elevation": 3500},
    {"name": "Dehradun", "state": "Uttarakhand", "district": "Dehradun", "region": "North", "lat": 30.3165, "lon": 78.0322, "elevation": 640},
    {"name": "Guwahati", "state": "Assam", "district": "Kamrup Metropolitan", "region": "Northeast", "lat": 26.1445, "lon": 91.7362, "elevation": 55},
    {"name": "Shillong", "state": "Meghalaya", "district": "East Khasi Hills", "region": "Northeast", "lat": 25.5788, "lon": 91.8933, "elevation": 1496},
    {"name": "Gangtok", "state": "Sikkim", "district": "Gangtok", "region": "Northeast", "lat": 27.3314, "lon": 88.6138, "elevation": 1650},
    {"name": "Imphal", "state": "Manipur", "district": "Imphal West", "region": "Northeast", "lat": 24.8170, "lon": 93.9368, "elevation": 786},
    {"name": "Patna", "state": "Bihar", "district": "Patna", "region": "East", "lat": 25.5941, "lon": 85.1376, "elevation": 53},
    {"name": "Bhubaneswar", "state": "Odisha", "district": "Khordha", "region": "East", "lat": 20.2961, "lon": 85.8245, "elevation": 45},
    {"name": "Ranchi", "state": "Jharkhand", "district": "Ranchi", "region": "East", "lat": 23.3441, "lon": 85.3096, "elevation": 651},
    {"name": "Darjeeling", "state": "West Bengal", "district": "Darjeeling", "region": "East", "lat": 27.0410, "lon": 88.2663, "elevation": 2042},
    {"name": "Bhopal", "state": "Madhya Pradesh", "district": "Bhopal", "region": "Central", "lat": 23.2599, "lon": 77.4126, "elevation": 527},
    {"name": "Indore", "state": "Madhya Pradesh", "district": "Indore", "region": "Central", "lat": 22.7196, "lon": 75.8577, "elevation": 553},
    {"name": "Raipur", "state": "Chhattisgarh", "district": "Raipur", "region": "Central", "lat": 21.2514, "lon": 81.6296, "elevation": 298},
    {"name": "Nagpur", "state": "Maharashtra", "district": "Nagpur", "region": "Central", "lat": 21.1458, "lon": 79.0882, "elevation": 310},
    {"name": "Surat", "state": "Gujarat", "district": "Surat", "region": "West", "lat": 21.1702, "lon": 72.8311, "elevation": 13},
    {"name": "Panaji", "state": "Goa", "district": "North Goa", "region": "West", "lat": 15.4909, "lon": 73.8278, "elevation": 7},
    {"name": "Udaipur", "state": "Rajasthan", "district": "Udaipur", "region": "West", "lat": 24.5854, "lon": 73.7125, "elevation": 598},
    {"name": "Jodhpur", "state": "Rajasthan", "district": "Jodhpur", "region": "West", "lat": 26.2389, "lon": 73.0243, "elevation": 231},
    {"name": "Visakhapatnam", "state": "Andhra Pradesh", "district": "Visakhapatnam", "region": "South", "lat": 17.6868, "lon": 83.2185, "elevation": 45},
    {"name": "Vijayawada", "state": "Andhra Pradesh", "district": "NTR", "region": "South", "lat": 16.5062, "lon": 80.6480, "elevation": 23},
    {"name": "Coimbatore", "state": "Tamil Nadu", "district": "Coimbatore", "region": "South", "lat": 11.0168, "lon": 76.9558, "elevation": 411},
    {"name": "Madurai", "state": "Tamil Nadu", "district": "Madurai", "region": "South", "lat": 9.9252, "lon": 78.1198, "elevation": 134},
    {"name": "Mysuru", "state": "Karnataka", "district": "Mysuru", "region": "South", "lat": 12.2958, "lon": 76.6394, "elevation": 763},
    {"name": "Munnar", "state": "Kerala", "district": "Idukki", "region": "South", "lat": 10.0889, "lon": 77.0595, "elevation": 1532},
    {"name": "Port Blair", "state": "Andaman and Nicobar Islands", "district": "South Andaman", "region": "Islands", "lat": 11.6234, "lon": 92.7265, "elevation": 16},
]


def is_in_india(lat: float, lon: float) -> bool:
    return INDIA_LAT_MIN <= lat <= INDIA_LAT_MAX and INDIA_LON_MIN <= lon <= INDIA_LON_MAX


def make_location_key(name: str, lat: float, lon: float) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") or "india_place"
    return f"{slug}_{round(lat, 2)}_{round(lon, 2)}"


def _normalize_place(raw: dict[str, Any]) -> dict[str, Any]:
    lat = float(raw["lat"])
    lon = float(raw["lon"])
    name = raw["name"].strip()
    state = (raw.get("state") or "").strip()
    district = (raw.get("district") or "").strip()
    label_parts = [name]
    if state and state.lower() != name.lower():
        label_parts.append(state)
    label_parts.append("India")
    return {
        "location_key": make_location_key(name, lat, lon),
        "name": name,
        "state": state,
        "district": district,
        "region": raw.get("region", "India"),
        "country": "India",
        "country_code": "IN",
        "lat": round(lat, 4),
        "lon": round(lon, 4),
        "elevation": float(raw.get("elevation") or 0.0),
        "timezone": "Asia/Kolkata",
        "population": int(raw.get("population") or 0),
        "display_name": ", ".join(label_parts),
    }


def get_curated_presets() -> list[dict[str, Any]]:
    return [_normalize_place(p) for p in CURATED_INDIA_PLACES]


def _nearest_curated_place(lat: float, lon: float) -> dict[str, Any] | None:
    best = None
    best_dist = float("inf")
    for p in CURATED_INDIA_PLACES:
        d = math.hypot(p["lat"] - lat, p["lon"] - lon)
        if d < best_dist:
            best_dist = d
            best = p
    if best is not None and best_dist <= 0.45:
        return _normalize_place(best)
    return None


async def search_india_locations(query: str, limit: int = 12) -> list[dict[str, Any]]:
    """
    Search places, cities, towns, districts, and states strictly inside India.
    Combines instant local matching with Open-Meteo India geocoding.
    """
    q = (query or "").strip()
    if not q:
        return get_curated_presets()[:limit]

    q_lower = q.lower()
    local_matches: list[dict[str, Any]] = []
    for p in CURATED_INDIA_PLACES:
        haystack = f"{p['name']} {p['state']} {p['district']} {p['region']}".lower()
        if q_lower in haystack:
            score = 0 if p["name"].lower().startswith(q_lower) else 1
            local_matches.append((score, _normalize_place(p)))
    local_matches.sort(key=lambda item: item[0])
    results: list[dict[str, Any]] = [item[1] for item in local_matches]

    # Query Open-Meteo geocoding strictly filtered to India (countryCode=IN)
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.get(
                "https://geocoding-api.open-meteo.com/v1/search",
                params={
                    "name": q,
                    "count": min(max(limit, 5), 20),
                    "language": "en",
                    "format": "json",
                    "countryCode": "IN",
                },
            )
            if resp.status_code == 200:
                payload = resp.json()
                for item in payload.get("results") or []:
                    if item.get("country_code") != "IN":
                        continue
                    lat = float(item["latitude"])
                    lon = float(item["longitude"])
                    if not is_in_india(lat, lon):
                        continue
                    normalized = _normalize_place(
                        {
                            "name": item.get("name", q),
                            "state": item.get("admin1", ""),
                            "district": item.get("admin2", ""),
                            "region": "India",
                            "lat": lat,
                            "lon": lon,
                            "elevation": item.get("elevation") or 0.0,
                            "population": item.get("population") or 0,
                        }
                    )
                    results.append(normalized)
    except Exception as exc:
        logger.warning("Open-Meteo geocoding lookup failed (using local India catalog): %s", exc)

    # Deduplicate by rounded coordinate proximity (~1.5km)
    deduped: list[dict[str, Any]] = []
    seen_coords: set[tuple[float, float]] = set()
    for loc in results:
        coord_key = (round(loc["lat"], 2), round(loc["lon"], 2))
        if coord_key in seen_coords:
            continue
        seen_coords.add(coord_key)
        deduped.append(loc)
        if len(deduped) >= limit:
            break

    return deduped


async def resolve_india_location(
    place: str | None = None,
    lat: float | None = None,
    lon: float | None = None,
) -> dict[str, Any]:
    """
    Resolve a user-specified place name or (lat, lon) strictly inside India.
    Raises ValueError on invalid / non-India coordinates or unfound places.
    """
    if lat is not None and lon is not None:
        if not is_in_india(lat, lon):
            raise ValueError(
                f"Coordinates ({lat}, {lon}) are outside India. "
                f"Supported India bounds: lat {INDIA_LAT_MIN}..{INDIA_LAT_MAX}, lon {INDIA_LON_MIN}..{INDIA_LON_MAX}."
            )
        if place and place.strip():
            return _normalize_place(
                {"name": place.strip(), "state": "India", "lat": lat, "lon": lon}
            )
        nearest = _nearest_curated_place(lat, lon)
        if nearest:
            return nearest
        return _normalize_place(
            {"name": f"India ({lat:.2f}°N, {lon:.2f}°E)", "state": "India", "lat": lat, "lon": lon}
        )

    query = (place or "New Delhi").strip()
    matches = await search_india_locations(query, limit=5)
    if not matches:
        raise ValueError(f"No Indian place or location found matching '{query}'.")
    return matches[0]
