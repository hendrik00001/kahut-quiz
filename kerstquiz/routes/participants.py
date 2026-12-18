"""Aanmeld-, reconnect-, antwoord- en deelnemersstatus-routes."""

import logging
import secrets
import time

from flask import Flask, jsonify, render_template, session

from kerstquiz.routes.common import (
    PLAYER_AVATAR_IDS,
    PLAYER_AVATAR_LABELS,
    PLAYER_AVATARS,
    current_phase,
    request_payload,
)
from kerstquiz.scoring import score_answer
from kerstquiz.state import QuizState

LOGGER = logging.getLogger(__name__)


def register_participant_routes(app: Flask, state: QuizState) -> None:

    @app.get("/join")
    def join_page():
        return render_template(
            "join.html",
            avatars=PLAYER_AVATARS,
            avatar_labels=PLAYER_AVATAR_LABELS,
            title=state.quiz["title"],
        )

    @app.get("/api/avatars")
    def avatar_choices():
        with state.lock:
            in_use = {player["avatar"] for player in state.players.values()}
            return jsonify(
                avatars=[
                    {
                        "id": avatar,
                        "label": PLAYER_AVATAR_LABELS[avatar],
                        "available": avatar not in in_use,
                    }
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
            if current_phase(state) not in {"lobby", "finished"}:
                message = "De quiz is bezig. Doe mee bij een nieuw spel."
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
        with state.lock:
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
                answered=bool(
                    player and question and question["id"] in player["answers"]
                ),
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
            question_data = state.quiz["questions"][state.question_index]
            try:
                scored = score_answer(
                    question_data, payload.get("answer"), state.speed_multiplier()
                )
            except ValueError as error:
                return jsonify(error=str(error)), 400
            player["answers"][qid] = {
                "value": scored.value,
                "correct": scored.correct,
                "points": scored.points,
                "awarded": False,
                "difference": scored.difference,
            }
            state.maybe_reveal()
        return jsonify(ok=True, correct=scored.correct)
