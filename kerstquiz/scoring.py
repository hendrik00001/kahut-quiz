"""Scoring rules for quiz answers."""

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class ScoredAnswer:
    """Normalized answer and points ready to store in the quiz state."""

    value: str
    correct: bool
    points: int
    difference: float | None = None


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
    """Score a location or map guess by distance, plus a speed bonus."""
    del maximum_distance
    distance = max(0.0, float(distance))
    if distance <= 2:
        accuracy_points = 1000
    elif distance <= 10:
        accuracy_points = 1000 - (distance - 2) * 25
    elif distance <= 50:
        accuracy_points = 800 - (distance - 10) * 10
    elif distance <= 250:
        accuracy_points = 400 * (250 - distance) / 200
    else:
        return 0

    speed_fraction = min(1.0, max(0.0, float(speed)))
    speed_bonus = round(50 * speed_fraction)
    return round(accuracy_points) + speed_bonus


def score_answer(question: dict, raw_answer: object, speed: float) -> ScoredAnswer:
    """Validate and score one answer independently from the HTTP route."""
    if raw_answer is None or str(raw_answer).strip() == "":
        raise ValueError("Vul eerst een antwoord in.")

    expected = question["answer"]
    question_type = question["type"]
    if question_type == "map_guess":
        if not isinstance(raw_answer, dict):
            raise ValueError("Tik een plek op de kaart aan.")
        try:
            latitude = float(raw_answer["latitude"])
            longitude = float(raw_answer["longitude"])
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError("Tik een geldige plek op de kaart aan.") from error
        if (
            not math.isfinite(latitude)
            or not math.isfinite(longitude)
            or not -90 <= latitude <= 90
            or not -180 <= longitude <= 180
        ):
            raise ValueError("Tik een geldige plek op de kaart aan.")
        difference = distance_km(
            {"latitude": latitude, "longitude": longitude}, question["target"]
        )
        points = location_points(
            difference,
            float(question.get("maximum_distance_km", 10000)),
            speed,
        )
        return ScoredAnswer(
            value=f"{latitude:.4f},{longitude:.4f}",
            correct=difference <= float(question.get("correct_radius_km", 25)),
            points=points,
            difference=difference,
        )

    if question_type == "location":
        selected_label = str(raw_answer).strip()
        choices = {choice["label"]: choice for choice in question["choices"]}
        if selected_label not in choices:
            raise ValueError("Kies een plaats uit de lijst.")
        difference = distance_km(choices[selected_label], choices[expected])
        points = location_points(
            difference,
            float(question.get("maximum_distance_km", 2000)),
            speed,
        )
        return ScoredAnswer(
            value=selected_label,
            correct=selected_label == expected,
            points=points,
            difference=difference,
        )

    if question_type == "estimate":
        try:
            submitted = float(raw_answer)
        except (TypeError, ValueError) as error:
            raise ValueError("Vul een getal in.") from error
        if not math.isfinite(submitted):
            raise ValueError("Vul een geldig getal in.")
        distance = abs(submitted - float(expected))
        tolerance = float(question.get("tolerance", 10))
        is_correct = distance < tolerance
        accuracy = max(0.0, 1 - distance / tolerance)
        points = round(question.get("points", 1000) * accuracy * speed)
        if not is_correct:
            points = 0
        return ScoredAnswer(str(raw_answer).strip(), is_correct, points, distance)

    choices = question.get("choices", [])
    if not isinstance(raw_answer, str) or raw_answer not in choices:
        raise ValueError("Kies een van de antwoorden.")
    is_correct = raw_answer == expected
    points = round(question.get("points", 1000) * speed) if is_correct else 0
    return ScoredAnswer(raw_answer, is_correct, points)
