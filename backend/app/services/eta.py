from __future__ import annotations

import math

# Deterministic city-center coordinate fallbacks for the 6 dataset cities.
CITY_COORDINATES: dict[str, tuple[float, float]] = {
    "bengaluru": (12.9716, 77.5946),
    "mumbai": (19.0760, 72.8777),
    "delhi": (28.6139, 77.2090),
    "hyderabad": (17.3850, 78.4867),
    "pune": (18.5204, 73.8567),
    "chennai": (13.0827, 80.2707),
}

AVERAGE_DELIVERY_SPEED_KMH = 25.0
MIN_TRAVEL_MINUTES = 5
DEFAULT_TRAVEL_FALLBACK_MINUTES = 15


def get_city_fallback_coordinates(city: str | None) -> tuple[float, float] | None:
    """Return deterministic (lat, lng) coordinates for a known city."""
    if not city:
        return None
    return CITY_COORDINATES.get(city.strip().lower())


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Calculate great-circle distance in kilometers between two WGS84 coordinates."""
    earth_radius_km = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lng2 - lng1)

    a = (
        math.sin(delta_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return earth_radius_km * c


def calculate_travel_minutes(distance_km: float) -> int:
    """Convert distance in km to deterministic travel minutes at 25 km/h (min 5 min)."""
    return max(MIN_TRAVEL_MINUTES, round((distance_km / AVERAGE_DELIVERY_SPEED_KMH) * 60.0))


def calculate_delivery_eta(
    prep_minutes: int,
    restaurant_lat: float,
    restaurant_lng: float,
    user_lat: float | None = None,
    user_lng: float | None = None,
    user_city: str | None = None,
) -> tuple[int, float | None]:
    """Compute total delivery ETA (prep_minutes + travel_minutes) and distance in km."""
    target_lat, target_lng = user_lat, user_lng
    if target_lat is None or target_lng is None:
        fallback = get_city_fallback_coordinates(user_city)
        if fallback is not None:
            target_lat, target_lng = fallback

    if target_lat is None or target_lng is None:
        return prep_minutes + DEFAULT_TRAVEL_FALLBACK_MINUTES, None

    distance_km = haversine_km(restaurant_lat, restaurant_lng, target_lat, target_lng)
    travel_minutes = calculate_travel_minutes(distance_km)
    return prep_minutes + travel_minutes, round(distance_km, 2)
