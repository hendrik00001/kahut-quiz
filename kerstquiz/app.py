"""Flask-routes voor deelnemers en quizbeheer."""

import base64
import io
import logging
import secrets

import qrcode
from flask import Flask, jsonify, render_template, request, session

from kerstquiz.config import load_quiz, load_settings
from kerstquiz.state import QuizState

LOGGER = logging.getLogger(__name__)
PLAYER_AVATARS = ("🎄", "⭐", "🦌", "🎅", "🎁", "❄️", "🐧", "🧦", "🍪", "🔔")


def create_app() -> Flask:
    settings = load_settings()
    app = Flask(__name__)
    app.secret_key = secrets.token_hex(32)
    state = QuizState()
    state.quiz = load_quiz()
    app.config["QUIZ_STATE"] = state
    app.config["ADMIN_PIN"] = settings["admin_pin"]

    @app.get("/")
    def home():
        return render_template("home.html", title=state.quiz["title"])

    @app.get("/join")
    def join_page():
        return render_template("join.html", avatars=PLAYER_AVATARS)

    @app.post("/api/join")
    def join():
        payload = request.json or {}
        name = str(payload.get("name", "")).strip()[:24]
        if not name:
            return jsonify(error="Vul je naam in."), 400
        avatar = payload.get("avatar", "🎄")
        if avatar not in PLAYER_AVATARS:
            return jsonify(error="Kies een geldig icoon."), 400
        player_id = secrets.token_urlsafe(16)
        with state.lock:
            if any(
                player["name"].casefold() == name.casefold()
                for player in state.players.values()
            ):
                return jsonify(error="Deze naam is al in gebruik. Kies een andere naam."), 409
            state.players[player_id] = {"name": name, "score": 0, "answers": {}}
            state.players[player_id]["avatar"] = avatar
        session["player_id"] = player_id
        LOGGER.info("Deelnemer aangemeld: %s", name)
        return jsonify(ok=True)

    @app.get("/api/state")
    def public_state():
        player = state.players.get(session.get("player_id"))
        return jsonify(
            question=state.participant_question(),
            player=player["name"] if player else None,
            title=state.quiz["title"],
            finished=state.started and state.question_index >= len(state.quiz["questions"]),
        )

    @app.get("/screen")
    def tv_screen():
        return render_template("screen.html", title=state.quiz["title"])

    @app.get("/api/screen-state")
    def screen_state():
        return jsonify(
            question=state.public_question(),
            leaderboard=state.leaderboard(),
            title=state.quiz["title"],
            index=state.question_index,
            total=len(state.quiz["questions"]),
            started=state.started,
            finished=state.started and state.question_index >= len(state.quiz["questions"]),
        )

    @app.post("/api/answer")
    def answer():
        player_id = session.get("player_id")
        if player_id not in state.players:
            return jsonify(error="Meld je eerst aan."), 401
        payload = request.json or {}
        with state.lock:
            question = state.public_question()
            if not question:
                return jsonify(error="Er is nu geen vraag actief."), 409
            player = state.players[player_id]
            qid = question["id"]
            if qid in player["answers"]:
                return jsonify(error="Je hebt deze vraag al beantwoord."), 409
            raw = payload.get("answer", "")
            correct = state.quiz["questions"][state.question_index]["answer"]
            if question["type"] == "estimate":
                try:
                    submitted = float(raw)
                    target = float(correct)
                    tolerance = float(state.quiz["questions"][state.question_index].get("tolerance", 10))
                    points = max(0, round(question["points"] * (1 - abs(submitted - target) / tolerance)))
                except (TypeError, ValueError):
                    return jsonify(error="Vul een getal in."), 400
            else:
                points = question["points"] if str(raw) == str(correct) else 0
            player["answers"][qid] = True
            player["score"] += points
        return jsonify(ok=True, points=points)

    @app.get("/admin")
    @app.get("/quizmaster")
    def admin_page():
        return render_template("admin.html", title=state.quiz["title"], avatars=PLAYER_AVATARS)

    @app.post("/api/admin/login")
    def admin_login():
        if (request.json or {}).get("pin") != app.config["ADMIN_PIN"]:
            return jsonify(error="Onjuiste pincode."), 401
        session["admin"] = True
        return jsonify(ok=True)

    def require_admin():
        return session.get("admin") is True

    @app.post("/api/admin/start")
    def admin_start():
        if not require_admin():
            return jsonify(error="Log eerst in als quizmaster."), 401
        state.started = True
        state.question_index = 0
        return jsonify(ok=True)

    @app.post("/api/admin/next")
    def admin_next():
        if not require_admin():
            return jsonify(error="Log eerst in als quizmaster."), 401
        state.question_index = min(state.question_index + 1, len(state.quiz["questions"]))
        state.started = True
        return jsonify(ok=True)

    @app.get("/api/admin/status")
    def admin_status():
        if not require_admin():
            return jsonify(error="Log eerst in als quizmaster."), 401
        question = state.public_question()
        return jsonify(
            question=question,
            index=state.question_index,
            total=len(state.quiz["questions"]),
            leaderboard=state.leaderboard(),
            finished=state.started and state.question_index >= len(state.quiz["questions"]),
        )

    @app.get("/api/admin/qr")
    def qr_code():
        if not require_admin():
            return jsonify(error="Log eerst in als quizmaster."), 401
        host = request.host.split(":")[0]
        url = f"http://{host}:{settings['port']}/join"
        image = qrcode.make(url)
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
        return jsonify(data=f"data:image/png;base64,{encoded}", url=url)

    return app
