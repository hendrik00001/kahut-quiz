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
    """Give closer location guesses more of the 1,000 available points."""
    if maximum_distance <= 0 or distance >= maximum_distance:
        return 0
    accuracy = 1 - distance / maximum_distance
    return round(1000 * accuracy * speed)


def score_answer(question: dict, raw_answer: object, speed: float) -> ScoredAnswer:
    """Validate and score one answer independently from the HTTP route."""
    if raw_answer is None or str(raw_answer).strip() == "":
        raise ValueError("Vul eerst een antwoord in.")

    expected = question["answer"]
    question_type = question["type"]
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

    is_correct = str(raw_answer) == str(expected)
    points = round(question.get("points", 1000) * speed) if is_correct else 0
    return ScoredAnswer(str(raw_answer), is_correct, points)
