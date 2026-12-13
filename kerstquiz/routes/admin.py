"""Quizmasterlogin en bediening van quizrondes."""

import hmac
import logging
import math
import time

from flask import Flask, jsonify, render_template, request, session

from kerstquiz.question_bank import select_game
from kerstquiz.routes.common import PLAYER_AVATARS, current_phase, request_payload
from kerstquiz.state import QuizState

LOGGER = logging.getLogger(__name__)


def register_admin_routes(app: Flask, state: QuizState) -> None:
    login_attempts: dict[str, dict[str, object]] = {}
    attempt_window = 60.0
    lockout_duration = 60.0
    maximum_attempts = 5

    @app.get("/admin")
    @app.get("/quizmaster")
    def admin_page():
        return render_template(
            "admin.html", title=state.quiz["title"], avatars=PLAYER_AVATARS
        )

    @app.post("/api/admin/login")
    def admin_login():
        now = time.monotonic()
        address = request.remote_addr or "unknown"
        with state.lock:
            attempt = login_attempts.setdefault(
                address, {"failures": [], "blocked_until": 0.0}
            )
            blocked_until = float(attempt["blocked_until"])
            if blocked_until > now:
                retry_after = max(1, math.ceil(blocked_until - now))
                response = jsonify(
                    error="Te veel pogingen. Probeer het over een minuut opnieuw."
                )
                response.headers["Retry-After"] = str(retry_after)
                return response, 429

            failures = [
                timestamp
                for timestamp in attempt["failures"]
                if now - timestamp < attempt_window
            ]
            attempt["failures"] = failures
            candidate = request_payload().get("pin")
            if not isinstance(candidate, str) or not hmac.compare_digest(
                candidate, app.config["ADMIN_PIN"]
            ):
                failures.append(now)
                if len(failures) >= maximum_attempts:
                    attempt["blocked_until"] = now + lockout_duration
                    response = jsonify(
                        error="Te veel pogingen. Probeer het over een minuut opnieuw."
                    )
                    response.headers["Retry-After"] = str(int(lockout_duration))
                    return response, 429
                return jsonify(error="Onjuiste pincode."), 401
            attempt["failures"] = []
            attempt["blocked_until"] = 0.0
        session["admin"] = True
        return jsonify(ok=True)

    def require_admin() -> bool:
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
        with state.lock:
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
        with state.lock:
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
        with state.lock:
            if not state.started:
                return jsonify(error="De quiz is nog niet gestart."), 409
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

    @app.delete("/api/admin/players/<player_id>")
    def remove_player(player_id: str):
        if not require_admin():
            return jsonify(error="Log eerst in als quizmaster."), 401
        with state.lock:
            player = state.players.pop(player_id, None)
            if player is None:
                return jsonify(error="Deze deelnemer staat niet meer in het spel."), 404
            state.maybe_reveal()
        LOGGER.info("Deelnemer verwijderd uit de quiz")
        return jsonify(ok=True, name=player["name"])

    @app.get("/api/admin/status")
    def admin_status():
        if not require_admin():
            return jsonify(error="Log eerst in als quizmaster."), 401
        with state.lock:
            state.maybe_reveal()
            question = state.public_question()
            phase = current_phase(state)
            active_player_objects = {id(player) for player in state.active_players()}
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
                players=[
                    {
                        "id": player_id,
                        "name": player["name"],
                        "avatar": player["avatar"],
                        "score": player["score"],
                        "connected": id(player) in active_player_objects,
                    }
                    for player_id, player in state.players.items()
                ],
                finished=(
                    state.started
                    and state.question_index >= len(state.quiz["questions"])
                ),
            )
