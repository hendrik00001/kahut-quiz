"""Laadt instellingen en quizdata uit losse JSON-bestanden."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_json(path: Path) -> dict:
    with path.open(encoding="utf-8") as file:
        return json.load(file)


def load_settings() -> dict:
    return load_json(ROOT / "config" / "settings.json")


def load_quiz() -> dict:
    return load_json(ROOT / "data" / "quiz.json")
