"""Select a varied game from the local question bank without recent repeats."""

import json
import logging
import math
import random
from pathlib import Path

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
            time_limit = int(question.get("time_limit", 30))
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
            if len(choices) != 4 or len(set(choices)) != 4:
                message = f"Vraag {question['id']} moet 4 unieke keuzes hebben."
                raise ValueError(message)
            if question.get("answer") not in choices:
                message = (
                    f"Het antwoord van vraag {question['id']} staat niet bij de keuzes."
                )
                raise ValueError(message)
        elif question.get("type") == "estimate":
            if not isinstance(question.get("answer"), (int, float)):
                message = f"Vraag {question['id']} heeft een numeriek antwoord nodig."
                raise ValueError(message)
            if not math.isfinite(float(question["answer"])):
                raise ValueError(f"Vraag {question['id']} heeft geen eindig antwoord.")
            try:
                tolerance = float(question.get("tolerance", 0))
            except (TypeError, ValueError) as error:
                message = f"Vraag {question['id']} heeft een ongeldige tolerantie."
                raise ValueError(message) from error
            if not math.isfinite(tolerance) or tolerance <= 0:
                message = (
                    f"Vraag {question['id']} heeft een tolerantie groter dan nul nodig."
                )
                raise ValueError(message)
        else:
            raise ValueError(f"Onbekend vraagtype bij vraag {question['id']}.")
        for field, folder in (
            ("image", "images"), ("video", "videos"), ("audio", "audio")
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

    selected = random.sample(available, count)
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
