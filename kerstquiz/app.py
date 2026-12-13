"""Flask-routes voor deelnemers en quizbeheer."""

import base64
import ipaddress
import io
import logging
import math
import secrets
import socket
import time

import qrcode
from flask import Flask, jsonify, render_template, request, session

from kerstquiz.config import load_quiz, load_settings
from kerstquiz.question_bank import select_game, validate_bank
from kerstquiz.scoring import distance_km, location_points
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


def request_payload() -> dict:
    payload = request.get_json(silent=True)
    return payload if isinstance(payload, dict) else {}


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
    validate_bank(state.quiz)
    state.question_bank = state.quiz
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
        payload = request_payload()
        name = str(payload.get("name", "")).strip()
        if not name:
            return jsonify(error="Vul je naam in."), 400
        if len(name) > 24:
            return jsonify(error="Je naam mag maximaal 24 tekens zijn."), 400
        avatar = payload.get("avatar", "")
        if avatar not in PLAYER_AVATAR_IDS:
            return jsonify(error="Kies een geldig icoon."), 400
        player_id = secrets.token_urlsafe(16)
        with state.lock:
            if state.started:
                message = (
                    "De quiz is al gestart. Vraag de quizmaster om je toe te voegen."
                )
                return jsonify(error=message), 409
            if any(
                player["name"].casefold() == name.casefold()
                for player in state.players.values()
            ):
                message = "Deze naam is al in gebruik. Kies een andere naam."
                return jsonify(error=message), 409
            if any(player["avatar"] == avatar for player in state.players.values()):
                message = "Dit portret is al gekozen. Kies een ander portret."
                return jsonify(error=message), 409
            state.players[player_id] = {
                "name": name,
                "avatar": avatar,
                "score": 0,
                "answers": {},
                "last_seen": time.monotonic(),
            }
        session["player_id"] = player_id
        session.permanent = True
        LOGGER.info("Deelnemer aangemeld")
        return jsonify(ok=True, player_id=player_id)

    @app.post("/api/reconnect")
    def reconnect():
        player_id = request_payload().get("player_id", "")
        if player_id not in state.players:
            return jsonify(error="Je quizverbinding is verlopen. Login opnieuw."), 404
        session["player_id"] = player_id
        session.permanent = True
        return jsonify(ok=True)

    @app.get("/api/state")
    def public_state():
        player = state.players.get(session.get("player_id"))
        if player:
            player["last_seen"] = time.monotonic()
        state.maybe_reveal()
        phase = current_phase(state)
        question = (
            state.participant_question()
            if phase in {"answering", "paused"}
            else None
        )
        rank = None
        if player:
            rank = 1 + sum(
                competitor["score"] > player["score"]
                for competitor in state.players.values()
            )
        player_result = None
        result_question = None
        if phase == "reveal":
            result_question = state.quiz["questions"][state.question_index]
        elif phase == "finished" and state.question_index > 0:
            result_question = state.quiz["questions"][state.question_index - 1]
        if player and result_question:
            response = player["answers"].get(result_question["id"])
            if response:
                player_result = {
                    "correct": response["correct"],
                    "points": response["points"],
                    "distance_km": response.get("difference"),
                }
        return jsonify(
            question=question,
            answered=bool(player and question and question["id"] in player["answers"]),
            player_result=player_result,
            phase=phase,
            seconds_remaining=state.seconds_remaining(),
            rank=rank,
            participant_count=len(state.players),
            player=(
                {"name": player["name"], "avatar": player["avatar"]}
                if player
                else None
            ),
            title=state.quiz["title"],
            finished=phase == "finished",
            result_type=(result_question["type"] if result_question else None),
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
                message = "Open het tv-scherm via het wifi-adres van de Mac."
                return jsonify(error=message), 503
        except ValueError:
            message = "Stel advertise_host in met het wifi-adres van de Mac."
            return jsonify(error=message), 503
        url = f"http://{host}:{settings['port']}/join"
        return jsonify(data=f"data:image/png;base64,{make_qr_data(url)}", url=url)

    @app.get("/api/screen-state")
    def screen_state():
        state.maybe_reveal()
        phase = current_phase(state)
        active_question = (
            state.public_question()
            if phase in {"answering", "paused", "reveal"}
            else None
        )
        results = state.reveal_results() if phase == "reveal" else []
        if phase == "reveal" and active_question:
            full_question = state.quiz["questions"][state.question_index]
            active_question["music_credit"] = full_question.get("music_credit")
            active_question["deezer_link"] = full_question.get("deezer_link")
        return jsonify(
            question=active_question,
            phase=phase,
            seconds_remaining=state.seconds_remaining(),
            correct_answer=(
                state.quiz["questions"][state.question_index]["answer"]
                if phase == "reveal" else None
            ),
            results=results,
            answers_received=state.answers_received(
                active_only=phase in {"answering", "paused"}
            ),
            player_count=(
                len(state.active_players())
                if phase in {"answering", "paused"}
                else len(state.players)
            ),
            option_counts=state.answer_counts() if phase == "reveal" else {},
            leaderboard=state.leaderboard() if phase == "finished" else [],
            lobby_players=(
                [
                    {"name": player["name"], "avatar": player["avatar"]}
                    for player in state.players.values()
                ]
                if phase == "lobby" else []
            ),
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
        payload = request_payload()
        with state.lock:
            state.players[player_id]["last_seen"] = time.monotonic()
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
            if raw is None or str(raw).strip() == "":
                return jsonify(error="Vul eerst een antwoord in."), 400
            question_data = state.quiz["questions"][state.question_index]
            correct = question_data["answer"]
            difference = None
            if question["type"] == "location":
                selected_label = str(raw).strip()
                choices = {
                    choice["label"]: choice for choice in question_data["choices"]
                }
                if selected_label not in choices:
                    return jsonify(error="Kies een plaats uit de lijst."), 400
                target = choices[correct]
                difference = distance_km(choices[selected_label], target)
                points = location_points(
                    difference,
                    float(question_data.get("maximum_distance_km", 2000)),
                    state.speed_multiplier(),
                )
                is_correct = selected_label == correct
                raw = selected_label
            elif question["type"] == "estimate":
                try:
                    submitted = float(raw)
                    if not math.isfinite(submitted):
                        return jsonify(error="Vul een geldig getal in."), 400
                    target = float(correct)
                    tolerance = float(question_data.get("tolerance", 10))
                    distance = abs(submitted - target)
                    accuracy = max(0.0, 1 - distance / tolerance)
                    is_correct = distance < tolerance
                    points = (
                        round(
                            question_data.get("points", 1000)
                            * accuracy
                            * state.speed_multiplier()
                        )
                        if is_correct else 0
                    )
                except (TypeError, ValueError):
                    return jsonify(error="Vul een getal in."), 400
            else:
                is_correct = str(raw) == str(correct)
                points = (
                    state.speed_points(question_data.get("points", 1000))
                    if is_correct
                    else 0
                )
            player["answers"][qid] = {
                "value": str(raw),
                "correct": is_correct,
                "points": points,
                "awarded": False,
                "difference": difference,
            }
            state.maybe_reveal()
        return jsonify(ok=True)

    @app.get("/admin")
    @app.get("/quizmaster")
    def admin_page():
        return render_template(
            "admin.html", title=state.quiz["title"], avatars=PLAYER_AVATARS
        )

    @app.post("/api/admin/login")
    def admin_login():
        if request_payload().get("pin") != app.config["ADMIN_PIN"]:
            return jsonify(error="Onjuiste pincode."), 401
        session["admin"] = True
        return jsonify(ok=True)

    def require_admin():
        return session.get("admin") is True

    @app.post("/api/admin/start")
    def admin_start():
        if not require_admin():
            return jsonify(error="Log eerst in als quizmaster."), 401
        with state.lock:
            if state.started:
                return jsonify(error="Deze quiz is al gestart."), 409
            if not state.active_players():
                return jsonify(error="Wacht eerst tot er deelnemers zijn."), 409
            if not state.game_prepared:
                state.quiz = select_game(state.question_bank)
                state.game_prepared = True
            state.start_question(0)
        return jsonify(ok=True)

    @app.post("/api/admin/next")
    def admin_next():
        if not require_admin():
            return jsonify(error="Log eerst in als quizmaster."), 401
        if not state.started:
            return jsonify(error="Start eerst de quiz."), 409
        if current_phase(state) == "finished":
            return jsonify(error="De quiz is afgelopen. Start een nieuw spel."), 409
        state.maybe_reveal()
        if state.started and state.question_index < len(state.quiz["questions"]):
            if not state.question_revealed:
                message = "Wacht tot iedereen antwoordt of de timer afloopt."
                return jsonify(error=message), 409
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

    @app.post("/api/admin/new-game")
    def admin_new_game():
        if not require_admin():
            return jsonify(error="Log eerst in als quizmaster."), 401
        with state.lock:
            if current_phase(state) != "finished":
                message = "Een nieuw spel kan pas na de eindstand starten."
                return jsonify(error=message), 409
            state.reset_players()
            state.quiz = select_game(state.question_bank)
            state.game_prepared = True
        LOGGER.info("Nieuw spel klaargezet met %s vragen", len(state.quiz["questions"]))
        return jsonify(ok=True)

    @app.post("/api/admin/finish")
    def admin_finish():
        if not require_admin():
            return jsonify(error="Log eerst in als quizmaster."), 401
        if not state.started:
            return jsonify(error="De quiz is nog niet gestart."), 409
        with state.lock:
            if 0 <= state.question_index < len(state.quiz["questions"]):
                state.reveal_question()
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
        phase = current_phase(state)
        return jsonify(
            question=question,
            phase=current_phase(state),
            seconds_remaining=state.seconds_remaining(),
            index=state.question_index,
            total=len(state.quiz["questions"]),
            answers_received=state.answers_received(
                active_only=phase in {"answering", "paused"}
            ),
            player_count=len(state.active_players()),
            leaderboard=state.leaderboard(),
            finished=(
                state.started
                and state.question_index >= len(state.quiz["questions"])
            ),
        )

    return app
