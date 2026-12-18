"""Gedeelde helpers voor HTTP-routes."""

import base64
import io
import socket

import qrcode
from flask import request

from kerstquiz.state import QuizState

PLAYER_AVATARS = (
    "leo",
    "noor",
    "oma",
    "opa",
    "pippa",
    "sam",
    "tess",
    "yuki",
    "santa",
    "reindeer",
    "snowman",
    "penguin",
    "elf",
    "gingerbread",
    "polar_bear",
    "snow_owl",
    "nutcracker",
    "winter_fox",
)
PLAYER_AVATAR_LABELS = {
    "leo": "Leo",
    "noor": "Noor",
    "oma": "Oma",
    "opa": "Opa",
    "pippa": "Pippa",
    "sam": "Sam",
    "tess": "Tess",
    "yuki": "Yuki",
    "santa": "Kerstman",
    "reindeer": "Rendier",
    "snowman": "Sneeuwpop",
    "penguin": "Pinguïn",
    "elf": "Elf",
    "gingerbread": "Peperkoek",
    "polar_bear": "IJsbeer",
    "snow_owl": "Kerstuil",
    "nutcracker": "Notenkraker",
    "winter_fox": "Wintervos",
}
PLAYER_AVATAR_IDS = set(PLAYER_AVATARS)


def get_local_network_ip(fallback: str) -> str:
    """Find the laptop's LAN address without sending application data."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("8.8.8.8", 80))
            return probe.getsockname()[0]
    except OSError:
        return fallback


def make_qr_data(url: str) -> str:
    """Return a QR code as an inline PNG data URL payload."""
    image = qrcode.make(url)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def request_payload() -> dict[str, object]:
    """Return a JSON object body, or an empty object for invalid payloads."""
    payload = request.get_json(silent=True)
    return payload if isinstance(payload, dict) else {}


def current_phase(state: QuizState) -> str:
    """Translate the state-machine flags to one user-visible phase."""
    if not state.started:
        return "lobby"
    if state.question_index >= len(state.quiz["questions"]):
        return "finished"
    if state.question_revealed:
        return "reveal"
    if state.paused:
        return "paused"
    return "answering"
