"""Flask-applicatiefabriek voor de lokale familiequiz."""

import secrets

from flask import Flask, render_template

from kerstquiz.config import load_quiz, load_settings
from kerstquiz.question_bank import validate_bank
from kerstquiz.routes.admin import register_admin_routes
from kerstquiz.routes.common import get_local_network_ip
from kerstquiz.routes.participants import register_participant_routes
from kerstquiz.routes.screens import register_screen_routes
from kerstquiz.state import QuizState


def create_app() -> Flask:
    """Build and configure the Flask application and its in-memory quiz state."""
    settings = load_settings()
    app = Flask(__name__)
    app.secret_key = secrets.token_hex(32)

    state = QuizState()
    state.quiz = load_quiz()
    validate_bank(state.quiz)
    state.question_bank = state.quiz
    app.config["QUIZ_STATE"] = state
    app.config["ADMIN_PIN"] = settings["admin_pin"]

    @app.get("/")
    def home():
        return render_template("home.html", title=state.quiz["title"])

    register_participant_routes(app, state)
    register_screen_routes(app, state, settings)
    register_admin_routes(app, state)
    return app


__all__ = ["create_app", "get_local_network_ip"]
