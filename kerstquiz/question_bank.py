"""Select a varied game from the local question bank without recent repeats."""

import json
import logging
import math
import random
from pathlib import Path
from urllib.parse import urlparse

from kerstquiz.config import ROOT

LOGGER = logging.getLogger(__name__)
HISTORY_PATH = ROOT / "data" / "played_questions.json"
QUESTIONS_PER_GAME = 20


def validate_bank(quiz: dict) -> None:
    if (
        not isinstance(quiz, dict)
        or not isinstance(quiz.get("title"), str)
        or not quiz["title"].strip()
    ):
        raise ValueError("De quiz moet een titel bevatten.")
    questions = quiz.get("questions")
    if not isinstance(questions, list) or len(questions) < 80:
        raise ValueError("De vragenbank moet minimaal 80 vragen bevatten.")
    if any(not isinstance(question, dict) for question in questions):
        raise ValueError("Elke vraag moet een JSON-object zijn.")
    ids = [question.get("id") for question in questions]
    if any(not isinstance(question_id, str) or not question_id for question_id in ids):
        raise ValueError("Elke vraag moet een tekst-id hebben.")
    if len(set(ids)) != len(ids):
        raise ValueError("Elke vraag moet een unieke id hebben.")
    for question in questions:
        if (
            not isinstance(question.get("prompt"), str)
            or not question["prompt"].strip()
        ):
            raise ValueError(f"Vraag {question['id']} heeft geen vraagtekst.")
        try:
            time_limit = int(question.get("time_limit", 45))
        except (TypeError, ValueError) as error:
            message = f"Vraag {question['id']} heeft geen geldige timer."
            raise ValueError(message) from error
        if not 5 <= time_limit <= 300:
            message = f"De timer van vraag {question['id']} moet 5–300 seconden zijn."
            raise ValueError(message)
        if question.get("type") == "multiple_choice":
            choices = question.get("choices", [])
            if not isinstance(choices, list) or any(
                not isinstance(item, str) for item in choices
            ):
                message = f"Vraag {question['id']} heeft ongeldige antwoordkeuzes."
                raise ValueError(message)
            if (
                len(choices) != 4
                or any(not item.strip() for item in choices)
                or len({item.strip().casefold() for item in choices}) != 4
            ):
                message = f"Vraag {question['id']} moet 4 unieke keuzes hebben."
                raise ValueError(message)
            if question.get("answer") not in choices:
                message = (
                    f"Het antwoord van vraag {question['id']} staat niet bij de keuzes."
                )
                raise ValueError(message)
        elif question.get("type") == "location":
            choices = question.get("choices", [])
            if not isinstance(choices, list) or len(choices) != 4:
                raise ValueError(
                    f"Vraag {question['id']} moet 4 plaatskeuzes bevatten."
                )
            labels = []
            for choice in choices:
                if not isinstance(choice, dict):
                    raise ValueError(
                        f"Vraag {question['id']} bevat een ongeldige plaatskeuze."
                    )
                label = choice.get("label")
                if not isinstance(label, str) or not label.strip():
                    raise ValueError(
                        f"Vraag {question['id']} bevat een plaats zonder naam."
                    )
                labels.append(label)
                for coordinate in ("latitude", "longitude"):
                    value = choice.get(coordinate)
                    if (
                        isinstance(value, bool)
                        or not isinstance(value, (int, float))
                        or not math.isfinite(value)
                    ):
                        raise ValueError(
                            f"Vraag {question['id']} heeft ongeldige coördinaten."
                        )
                if not -90 <= choice["latitude"] <= 90:
                    raise ValueError(
                        f"Vraag {question['id']} heeft een breedtegraad buiten bereik."
                    )
                if not -180 <= choice["longitude"] <= 180:
                    raise ValueError(
                        f"Vraag {question['id']} heeft een lengtegraad buiten bereik."
                    )
            if (
                len({label.strip().casefold() for label in labels}) != 4
                or question.get("answer") not in labels
            ):
                raise ValueError(
                    f"Vraag {question['id']} moet vier unieke plaatsen en "
                    "een juist antwoord hebben."
                )
            maximum_distance = question.get("maximum_distance_km", 2000)
            if (
                isinstance(maximum_distance, bool)
                or not isinstance(maximum_distance, (int, float))
                or not math.isfinite(maximum_distance)
                or maximum_distance <= 0
            ):
                raise ValueError(
                    f"Vraag {question['id']} heeft een ongeldige afstandsschaal."
                )
        elif question.get("type") == "map_guess":
            target = question.get("target")
            if not isinstance(target, dict):
                raise ValueError(f"Vraag {question['id']} heeft geen kaartdoel.")
            for coordinate in ("latitude", "longitude"):
                value = target.get(coordinate)
                if (
                    isinstance(value, bool)
                    or not isinstance(value, (int, float))
                    or not math.isfinite(value)
                ):
                    raise ValueError(
                        f"Vraag {question['id']} heeft ongeldige kaartcoördinaten."
                    )
            if not -90 <= target["latitude"] <= 90:
                message = (
                    f"Vraag {question['id']} heeft een breedtegraad buiten bereik."
                )
                raise ValueError(message)
            if not -180 <= target["longitude"] <= 180:
                message = f"Vraag {question['id']} heeft een lengtegraad buiten bereik."
                raise ValueError(message)
            if (
                not isinstance(question.get("answer"), str)
                or not question["answer"].strip()
            ):
                message = f"Vraag {question['id']} heeft geen plaatsnaam als antwoord."
                raise ValueError(message)
            if question.get("map_region", "world") not in {
                "world",
                "north_america",
                "south_america",
                "europe",
                "africa",
                "asia",
                "oceania",
            }:
                message = f"Vraag {question['id']} heeft een onbekend kaartgebied."
                raise ValueError(message)
            maximum_distance = question.get("maximum_distance_km", 10000)
            radius = question.get("correct_radius_km", 25)
            distance_settings = (
                ("maximum_distance_km", maximum_distance),
                ("correct_radius_km", radius),
            )
            for label, value in distance_settings:
                if (
                    isinstance(value, bool)
                    or not isinstance(value, (int, float))
                    or not math.isfinite(value)
                    or value <= 0
                ):
                    message = f"Vraag {question['id']} heeft een ongeldige {label}."
                    raise ValueError(message)
            image_url = question.get("image_url")
            if image_url is not None:
                parsed_image = (
                    urlparse(image_url) if isinstance(image_url, str) else None
                )
                if (
                    parsed_image is None
                    or parsed_image.scheme != "https"
                    or not parsed_image.netloc
                ):
                    message = (
                        f"Vraag {question['id']} heeft geen geldige HTTPS-afbeelding."
                    )
                    raise ValueError(message)
        elif question.get("type") == "estimate":
            if isinstance(question.get("answer"), bool) or not isinstance(
                question.get("answer"), (int, float)
            ):
                message = f"Vraag {question['id']} heeft een numeriek antwoord nodig."
                raise ValueError(message)
            if not math.isfinite(float(question["answer"])):
                raise ValueError(f"Vraag {question['id']} heeft geen eindig antwoord.")
            try:
                tolerance = float(question.get("tolerance", 10))
            except (TypeError, ValueError) as error:
                message = f"Vraag {question['id']} heeft een ongeldige tolerantie."
                raise ValueError(message) from error
            if (
                isinstance(question.get("tolerance"), bool)
                or not math.isfinite(tolerance)
                or tolerance <= 0
            ):
                message = (
                    f"Vraag {question['id']} heeft een tolerantie groter dan nul nodig."
                )
                raise ValueError(message)
        else:
            raise ValueError(f"Onbekend vraagtype bij vraag {question['id']}.")
        deezer_query = question.get("deezer_query")
        if deezer_query is not None and (
            not isinstance(deezer_query, str) or not deezer_query.strip()
        ):
            raise ValueError(
                f"Vraag {question['id']} heeft een ongeldige Deezer-zoekopdracht."
            )
        for field in ("deezer_title", "deezer_artist"):
            if question.get(field) is not None and not isinstance(question[field], str):
                message = f"Vraag {question['id']} heeft ongeldige {field}-tekst."
                raise ValueError(message)
        if question.get("offline_melody") not in {None, "silent_night"}:
            raise ValueError(
                f"Vraag {question['id']} heeft een onbekende offline melodie."
            )
        for field, folder in (
            ("image", "images"),
            ("video", "videos"),
            ("audio", "audio"),
        ):
            filename = question.get(field)
            if filename:
                if not isinstance(filename, str):
                    message = (
                        f"Media voor vraag {question['id']} moet een tekstpad zijn."
                    )
                    raise ValueError(message)
                if Path(filename).name != filename:
                    raise ValueError(
                        f"Media voor vraag {question['id']} moet een bestandsnaam zijn."
                    )
                media_path = ROOT / "kerstquiz" / "static" / folder / filename
                if not media_path.is_file():
                    raise ValueError(f"Mediabestand ontbreekt: {media_path}")


def _read_history(path: Path) -> dict:
    try:
        with path.open(encoding="utf-8") as file:
            history = json.load(file)
        return {
            "used_ids": set(history.get("used_ids", [])),
            "last_game_ids": set(history.get("last_game_ids", [])),
        }
    except FileNotFoundError:
        return {"used_ids": set(), "last_game_ids": set()}
    except (OSError, json.JSONDecodeError, AttributeError, TypeError) as error:
        LOGGER.warning("Vragenhistorie kon niet worden gelezen: %s", error)
        return {"used_ids": set(), "last_game_ids": set()}


def select_game(quiz: dict, count: int = QUESTIONS_PER_GAME) -> dict:
    """Return a randomized game and persist its IDs for future game sessions."""
    bank = quiz["questions"]
    if not bank:
        raise ValueError("De vragenbank bevat geen vragen.")
    count = min(max(1, count), len(bank))
    all_ids = {question["id"] for question in bank}
    history = _read_history(HISTORY_PATH)
    used = history["used_ids"] & all_ids
    last_game = history["last_game_ids"] & all_ids
    available = [question for question in bank if question["id"] not in used]

    # Start a new rotation when fewer than a full game's questions remain.
    if len(available) < count:
        available = [question for question in bank if question["id"] not in last_game]
        if len(available) < count:
            available = list(bank)
        used = set()

    selected = []

    def add_one(candidates: list[dict]) -> None:
        if candidates and len(selected) < count:
            remaining = [item for item in candidates if item not in selected]
            if remaining:
                selected.append(random.choice(remaining))

    # Keep every game varied and make the requested special rounds appear every time.
    add_one([question for question in available if question["type"] == "location"])
    add_one([question for question in available if question["type"] == "map_guess"])
    add_one([question for question in available if question["type"] == "estimate"])
    add_one(
        [
            question
            for question in available
            if question.get("deezer_query") or question.get("offline_melody")
        ]
    )
    add_one([question for question in available if question.get("image")])

    categories = list(
        dict.fromkeys(question.get("category", "Overig") for question in available)
    )
    random.shuffle(categories)
    for category in categories:
        if len(selected) >= count:
            break
        if not any(item.get("category", "Overig") == category for item in selected):
            add_one(
                [
                    question
                    for question in available
                    if question.get("category", "Overig") == category
                ]
            )

    # Keep limited special rounds spread across games instead of allowing random
    # fill to consume every music or location question in one game.
    reserved_types = {
        "location": any(item["type"] == "location" for item in selected),
        "map_guess": any(item["type"] == "map_guess" for item in selected),
    }
    has_music = any(
        item.get("deezer_query") or item.get("offline_melody") for item in selected
    )
    remaining = [
        question
        for question in available
        if question not in selected
        and not (reserved_types["location"] and question["type"] == "location")
        and not (reserved_types["map_guess"] and question["type"] == "map_guess")
        and not (
            has_music
            and (question.get("deezer_query") or question.get("offline_melody"))
        )
    ]
    selected.extend(random.sample(remaining, count - len(selected)))
    random.shuffle(selected)
    selected_ids = {question["id"] for question in selected}
    used.update(selected_ids)
    if used >= all_ids:
        # Keep the latest game out of the next rotation to avoid an immediate repeat.
        used = selected_ids.copy()

    temporary_path = HISTORY_PATH.with_suffix(".tmp")
    try:
        HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
        with temporary_path.open("w", encoding="utf-8") as file:
            json.dump(
                {
                    "used_ids": sorted(used),
                    "last_game_ids": sorted(selected_ids),
                },
                file,
                ensure_ascii=False,
                indent=2,
            )
            file.write("\n")
        temporary_path.replace(HISTORY_PATH)
    except OSError as error:
        LOGGER.exception("Vragenhistorie kon niet worden opgeslagen: %s", error)

    return {"title": quiz["title"], "questions": selected}
