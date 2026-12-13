"""Scoring helpers for numeric estimates and map-based location questions."""

import math


def distance_km(first: dict, second: dict) -> float:
    """Return the great-circle distance between two latitude/longitude points."""
    latitude_one = math.radians(float(first["latitude"]))
    latitude_two = math.radians(float(second["latitude"]))
    latitude_delta = latitude_two - latitude_one
    longitude_delta = math.radians(
        float(second["longitude"]) - float(first["longitude"])
    )
    haversine = (
        math.sin(latitude_delta / 2) ** 2
        + math.cos(latitude_one)
        * math.cos(latitude_two)
        * math.sin(longitude_delta / 2) ** 2
    )
    return 6371.0088 * 2 * math.asin(math.sqrt(min(1.0, haversine)))


def location_points(distance: float, maximum_distance: float, speed: float) -> int:
    """Give closer location guesses more of the 1,000 available points."""
    if maximum_distance <= 0 or distance >= maximum_distance:
        return 0
    accuracy = 1 - distance / maximum_distance
    return round(1000 * accuracy * speed)
