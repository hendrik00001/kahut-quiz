"""Startpunt van de familiequiz."""

import logging

from kerstquiz.app import create_app
from kerstquiz.config import load_settings
from kerstquiz.deezer import start_refresh_loop
from kerstquiz.logging_setup import configure_logging
from kerstquiz.routes.common import get_local_network_ip


def main() -> None:
    configure_logging()
    settings = load_settings()
    address = settings.get("advertise_host") or get_local_network_ip("127.0.0.1")
    logger = logging.getLogger(__name__)
    logger.info("Quizmaster: http://%s:%s/quizmaster", address, settings["port"])
    logger.info("Tv-scherm: http://%s:%s/screen", address, settings["port"])
    app = create_app()
    state = app.config["QUIZ_STATE"]
    start_refresh_loop(state.question_bank["questions"], lock=state.lock)
    app.run(host=settings["host"], port=settings["port"], debug=False)


if __name__ == "__main__":
    main()
