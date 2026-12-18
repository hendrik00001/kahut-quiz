"""Laadt instellingen en quizdata uit losse JSON-bestanden."""

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SETTINGS_PATH = ROOT / "config" / "settings.json"
SECRETS_PATH = ROOT / "config" / "secrets.json"


def load_json(path: Path) -> dict:
    with path.open(encoding="utf-8") as file:
        return json.load(file)


def load_settings() -> dict:
    settings_path = Path(os.environ.get("KERSTQUIZ_SETTINGS_FILE", SETTINGS_PATH))
    if not settings_path.is_file():
        raise FileNotFoundError(
            f"Instellingenbestand ontbreekt: {settings_path}. "
            "Maak config/settings.json op basis van config/settings.example.json "
            "en maak config/secrets.json op basis van config/secrets.example.json."
        )
    settings = load_json(settings_path)
    if not isinstance(settings, dict):
        raise ValueError("config/settings.json moet een JSON-object bevatten.")
    secrets_path = Path(os.environ.get("KERSTQUIZ_SECRETS_FILE", SECRETS_PATH))
    if secrets_path.is_file():
        secret_values = load_json(secrets_path)
    else:
        # Backwards compatibility for local installations created before secrets split.
        secret_values = {"admin_pin": settings.pop("admin_pin", "")}
    if not isinstance(secret_values, dict):
        raise ValueError("config/secrets.json moet een JSON-object bevatten.")
    pin = secret_values.get("admin_pin")
    if not isinstance(pin, str) or not pin.strip():
        raise ValueError("Vul een quizmaster-pincode in config/secrets.json in.")
    pin = pin.strip()
    if pin.casefold() in {
        "verander-mij",
        "kies-een-eigen-pincode",
        "change-me",
        "your-pin-here",
    }:
        raise ValueError("Vervang de voorbeeldpincode in config/secrets.json.")
    settings["admin_pin"] = pin
    port = settings.get("port")
    if isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535:
        raise ValueError("De serverpoort in config/settings.json moet 1–65535 zijn.")
    if not isinstance(settings.get("host"), str) or not settings["host"].strip():
        raise ValueError("Vul een geldig host-adres in config/settings.json in.")
    advertise_host = settings.get("advertise_host", "")
    if not isinstance(advertise_host, str):
        raise ValueError("advertise_host moet tekst zijn in config/settings.json.")
    return settings


def load_quiz() -> dict:
    return load_json(ROOT / "data" / "quiz.json")
