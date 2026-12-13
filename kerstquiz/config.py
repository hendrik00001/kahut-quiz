"""Laadt instellingen en quizdata uit losse JSON-bestanden."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_json(path: Path) -> dict:
    with path.open(encoding="utf-8") as file:
        return json.load(file)


def load_settings() -> dict:
    settings_path = ROOT / "config" / "settings.json"
    if not settings_path.is_file():
        raise FileNotFoundError(
            "Maak config/settings.json op basis van config/settings.example.json "
            "en kies een eigen quizmaster-pincode."
        )
    return load_json(settings_path)


def load_quiz() -> dict:
    return load_json(ROOT / "data" / "quiz.json")
