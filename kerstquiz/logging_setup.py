"""Centrale logging naar console en bestand."""

import logging
from pathlib import Path


def configure_logging() -> None:
    log_dir = Path(__file__).resolve().parent.parent / "logs"
    log_dir.mkdir(exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(log_dir / "kerstquiz.log", encoding="utf-8"),
        ],
    )
    # Keep application messages but hide frequent browser polling access lines.
    logging.getLogger("werkzeug").setLevel(logging.WARNING)
