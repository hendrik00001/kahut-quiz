"""Refresh short Deezer preview links without blocking the quiz server."""

import json
import logging
import threading
import unicodedata
from contextlib import nullcontext
from urllib.error import URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

LOGGER = logging.getLogger(__name__)
REFRESH_SECONDS = 4 * 60 * 60
REQUEST_TIMEOUT_SECONDS = 7


def _normalized(value: object) -> str:
    value = unicodedata.normalize("NFKD", str(value or "").casefold())
    return "".join(character for character in value if character.isalnum())


def _fetch_track(query: str, opener=None) -> dict | None:
    params = urlencode({"q": query, "limit": 10})
    request = Request(
        f"https://api.deezer.com/search/track?{params}",
        headers={
            "Accept": "application/json",
            "User-Agent": "LindenheuvelKerstquiz/1.0",
        },
    )
    open_url = opener or urlopen
    with open_url(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
        payload = json.loads(response.read().decode("utf-8"))
    tracks = payload.get("data", []) if isinstance(payload, dict) else []
    return tracks[0] if tracks and isinstance(tracks[0], dict) else None


def refresh_previews(questions: list[dict], opener=None, lock=None) -> tuple[int, int]:
    """Refresh preview URLs for music questions; keep cached links on failure."""
    updated = 0
    failed = 0
    for question in questions:
        query = question.get("deezer_query")
        if not query:
            continue
        try:
            track = _fetch_track(query, opener=opener)
            if not track:
                failed += 1
                continue
            preview = track.get("preview")
            if not isinstance(preview, str):
                failed += 1
                continue
            host = urlparse(preview or "").hostname or ""
            if urlparse(preview or "").scheme != "https" or not host.endswith(
                ".dzcdn.net"
            ):
                failed += 1
                continue
            expected_title = question.get("deezer_title")
            expected_artist = question.get("deezer_artist")
            artist_data = track.get("artist")
            actual_artist = (
                artist_data.get("name", "") if isinstance(artist_data, dict) else ""
            )
            if expected_title and _normalized(track.get("title", "")) != _normalized(
                expected_title
            ):
                failed += 1
                continue
            if expected_artist and _normalized(actual_artist) != _normalized(
                expected_artist
            ):
                failed += 1
                continue
            context = lock if lock is not None else nullcontext()
            with context:
                question["music_url"] = preview
                question["music_credit"] = (
                    f"{track.get('title', expected_title)} — {actual_artist}"
                )
                link = track.get("link", "")
                parsed_link = urlparse(link) if isinstance(link, str) else None
                is_deezer_link = (
                    parsed_link is not None
                    and parsed_link.scheme == "https"
                    and parsed_link.hostname in {"deezer.com", "www.deezer.com"}
                )
                if is_deezer_link:
                    question["deezer_link"] = link
            updated += 1
        except (
            OSError,
            UnicodeDecodeError,
            json.JSONDecodeError,
            URLError,
            TimeoutError,
            AttributeError,
            TypeError,
        ):
            failed += 1
    if updated:
        LOGGER.info("Deezer-previewlinks ververst: %s", updated)
    if failed:
        LOGGER.warning(
            "%s Deezer-preview(s) niet beschikbaar; andere vragen blijven werken.",
            failed,
        )
    return updated, failed


def start_refresh_loop(questions: list[dict], lock=None) -> threading.Thread:
    """Start a quiet background refresh at boot and every four hours."""

    def refresh_forever() -> None:
        while True:
            refresh_previews(questions, lock=lock)
            threading.Event().wait(REFRESH_SECONDS)

    worker = threading.Thread(
        target=refresh_forever,
        name="deezer-preview-refresh",
        daemon=True,
    )
    worker.start()
    return worker
