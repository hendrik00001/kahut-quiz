"""Flask-routes voor deelnemers en quizbeheer."""

import base64
import ipaddress
import io
import logging
import secrets
import socket

import qrcode
from flask import Flask, jsonify, render_template, request, session

from kerstquiz.config import load_quiz, load_settings
from kerstquiz.state import QuizState

LOGGER = logging.getLogger(__name__)
PLAYER_AVATARS = ("leo", "noor", "oma", "opa", "pippa", "sam", "tess", "yuki")
PLAYER_AVATAR_IDS = set(PLAYER_AVATARS)


def get_local_network_ip(fallback: str) -> str:
    """Find the Mac's LAN address without sending data to the internet."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("8.8.8.8", 80))
            return probe.getsockname()[0]
    except OSError:
        return fallback


def make_qr_data(url: str) -> str:
    image = qrcode.make(url)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def current_phase(state: QuizState) -> str:
    if not state.started:
        return "lobby"
    if state.question_index >= len(state.quiz["questions"]):
        return "finished"
    if state.question_revealed:
        return "reveal"
    if state.paused:
        return "paused"
    return "answering"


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
        return render_template(
            "join.html", avatars=PLAYER_AVATARS, title=state.quiz["title"]
        )

    @app.get("/api/avatars")
    def avatar_choices():
        in_use = {player["avatar"] for player in state.players.values()}
        return jsonify(
            avatars=[
                {"id": avatar, "available": avatar not in in_use}
                for avatar in PLAYER_AVATARS
            ]
        )

    @app.post("/api/join")
    def join():
        payload = request.json or {}
        name = str(payload.get("name", "")).strip()[:24]
        if not name:
            return jsonify(error="Vul je naam in."), 400
        avatar = payload.get("avatar", "")
        if avatar not in PLAYER_AVATAR_IDS:
            return jsonify(error="Kies een geldig icoon."), 400
        player_id = secrets.token_urlsafe(16)
        with state.lock:
            if any(
                player["name"].casefold() == name.casefold()
                for player in state.players.values()
            ):
                return jsonify(error="Deze naam is al in gebruik. Kies een andere naam."), 409
            if any(player["avatar"] == avatar for player in state.players.values()):
                return jsonify(error="Dit portret is al gekozen. Kies een ander portret."), 409
            state.players[player_id] = {
                "name": name,
                "avatar": avatar,
                "score": 0,
                "answers": {},
            }
        session["player_id"] = player_id
        LOGGER.info("Deelnemer aangemeld: %s", name)
        return jsonify(ok=True)

    @app.get("/api/state")
    def public_state():
        state.maybe_reveal()
        player = state.players.get(session.get("player_id"))
        phase = current_phase(state)
        question = state.participant_question() if phase in {"answering", "paused"} else None
        leaderboard = state.leaderboard()
        rank = None
        if player:
            rank = 1 + sum(
                competitor["score"] > player["score"]
                for competitor in state.players.values()
            )
        return jsonify(
            question=question,
            answered=bool(player and question and question["id"] in player["answers"]),
            phase=phase,
            seconds_remaining=state.seconds_remaining(),
            rank=rank,
            participant_count=len(state.players),
            player=(
                {"name": player["name"], "avatar": player["avatar"]}
                if player else None
            ),
            title=state.quiz["title"],
            finished=phase == "finished",
        )

    @app.get("/screen")
    def tv_screen():
        return render_template("screen.html", title=state.quiz["title"])

    @app.get("/api/join-qr")
    def join_qr():
        request_host = request.host.split(":")[0]
        if request_host in {"localhost", "127.0.0.1", "0.0.0.0"}:
            host = settings.get("advertise_host") or get_local_network_ip(request_host)
        else:
            host = request_host
        try:
            if ipaddress.ip_address(host).is_loopback:
                return jsonify(error="Open het tv-scherm via het wifi-adres van de Mac."), 503
        except ValueError:
            return jsonify(error="Stel advertise_host in met het wifi-adres van de Mac."), 503
        url = f"http://{host}:{settings['port']}/join"
        return jsonify(data=f"data:image/png;base64,{make_qr_data(url)}", url=url)

    @app.get("/api/screen-state")
    def screen_state():
        state.maybe_reveal()
        phase = current_phase(state)
        active_question = state.public_question() if phase in {"answering", "paused", "reveal"} else None
        results = state.reveal_results() if phase == "reveal" else []
        return jsonify(
            question=active_question,
            phase=phase,
            seconds_remaining=state.seconds_remaining(),
            correct_answer=(
                state.quiz["questions"][state.question_index]["answer"]
                if phase == "reveal" else None
            ),
            results=results,
            leaderboard=state.leaderboard() if phase == "finished" else [],
            title=state.quiz["title"],
            index=state.question_index,
            total=len(state.quiz["questions"]),
            started=state.started,
            finished=phase == "finished",
        )

    @app.post("/api/answer")
    def answer():
        player_id = session.get("player_id")
        if player_id not in state.players:
            return jsonify(error="Meld je eerst aan."), 401
        payload = request.json or {}
        with state.lock:
            state.maybe_reveal()
            question = state.public_question()
            if not question:
                return jsonify(error="Er is nu geen vraag actief."), 409
            if state.question_revealed:
                return jsonify(error="De tijd is om; deze vraag is gesloten."), 409
            if state.paused:
                return jsonify(error="De quiz is gepauzeerd."), 409
            player = state.players[player_id]
            qid = question["id"]
            if qid in player["answers"]:
                return jsonify(error="Je hebt deze vraag al beantwoord."), 409
            raw = payload.get("answer", "")
            question_data = state.quiz["questions"][state.question_index]
            correct = question_data["answer"]
            if question["type"] == "estimate":
                try:
                    submitted = float(raw)
                    target = float(correct)
                    tolerance = float(question_data.get("tolerance", 10))
                    distance = abs(submitted - target)
                    points = max(
                        0,
                        round(question_data["points"] * (1 - distance / tolerance)),
                    )
                    is_correct = points > 0
                except (TypeError, ValueError):
                    return jsonify(error="Vul een getal in."), 400
            else:
                is_correct = str(raw) == str(correct)
                points = question_data["points"] if is_correct else 0
            player["answers"][qid] = {
                "value": str(raw),
                "correct": is_correct,
                "points": points,
                "awarded": False,
            }
            state.maybe_reveal()
        return jsonify(ok=True)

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
        state.start_question(0)
        return jsonify(ok=True)

    @app.post("/api/admin/next")
    def admin_next():
        if not require_admin():
            return jsonify(error="Log eerst in als quizmaster."), 401
        state.maybe_reveal()
        if state.started and state.question_index < len(state.quiz["questions"]):
            if not state.question_revealed:
                return jsonify(error="Wacht tot iedereen antwoordt of de timer afloopt."), 409
            next_index = state.question_index + 1
        else:
            next_index = 0
        if next_index < len(state.quiz["questions"]):
            state.start_question(next_index)
        else:
            state.started = True
            state.question_index = len(state.quiz["questions"])
            state.question_opened_at = None
        return jsonify(ok=True)

    @app.post("/api/admin/pause")
    def admin_pause():
        if not require_admin():
            return jsonify(error="Log eerst in als quizmaster."), 401
        if current_phase(state) not in {"answering", "paused"}:
            return jsonify(error="Er is geen actieve vraag om te pauzeren."), 409
        paused = state.toggle_pause()
        return jsonify(ok=True, paused=paused)

    @app.post("/api/admin/finish")
    def admin_finish():
        if not require_admin():
            return jsonify(error="Log eerst in als quizmaster."), 401
        if not state.started:
            return jsonify(error="De quiz is nog niet gestart."), 409
        with state.lock:
            state.started = True
            state.question_index = len(state.quiz["questions"])
            state.question_opened_at = None
            state.question_revealed = True
            state.paused = False
            state.paused_at = None
        LOGGER.info("Quiz beëindigd door quizmaster")
        return jsonify(ok=True)

    @app.get("/api/admin/status")
    def admin_status():
        if not require_admin():
            return jsonify(error="Log eerst in als quizmaster."), 401
        state.maybe_reveal()
        question = state.public_question()
        return jsonify(
            question=question,
            phase=current_phase(state),
            seconds_remaining=state.seconds_remaining(),
            index=state.question_index,
            total=len(state.quiz["questions"]),
            leaderboard=state.leaderboard(),
            finished=state.started and state.question_index >= len(state.quiz["questions"]),
        )

    return app
