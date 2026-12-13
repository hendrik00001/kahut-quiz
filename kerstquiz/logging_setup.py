"""Centrale logging naar console en bestand."""

import logging
from pathlib import Path


class BelowErrorFilter(logging.Filter):
    """Keep the info log useful by excluding errors recorded in error.log."""

    def filter(self, record: logging.LogRecord) -> bool:
        return record.levelno < logging.ERROR


def configure_logging(log_dir: Path | None = None) -> None:
    log_dir = log_dir or Path(__file__).resolve().parent.parent / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    info_handler = logging.FileHandler(log_dir / "info.log", encoding="utf-8")
    info_handler.setLevel(logging.INFO)
    info_handler.addFilter(BelowErrorFilter())
    error_handler = logging.FileHandler(log_dir / "error.log", encoding="utf-8")
    error_handler.setLevel(logging.ERROR)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[
            logging.StreamHandler(),
            info_handler,
            error_handler,
        ],
        force=True,
    )
    # Keep application messages but hide frequent browser polling access lines.
    logging.getLogger("werkzeug").setLevel(logging.WARNING)
