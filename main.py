"""Startpunt van de familiequiz."""

import logging

from kerstquiz.app import create_app
from kerstquiz.config import load_settings
from kerstquiz.logging_setup import configure_logging


def main() -> None:
    configure_logging()
    settings = load_settings()
    logging.getLogger(__name__).info("Kerstquiz start op poort %s", settings["port"])
    create_app().run(host=settings["host"], port=settings["port"], debug=False)


if __name__ == "__main__":
    main()
