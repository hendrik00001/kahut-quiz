"""Tv-scherm- en QR-code-routes."""

import ipaddress
import os

from flask import Flask, jsonify, render_template, request

from kerstquiz.routes.common import current_phase, get_local_network_ip, make_qr_data
from kerstquiz.state import QuizState


def register_screen_routes(app: Flask, state: QuizState, settings: dict) -> None:

    @app.get("/screen")
    def tv_screen():
        return render_template("screen.html", title=state.quiz["title"])

    @app.get("/api/join-qr")
    def join_qr():
        request_host = request.host.split(":")[0]
        if os.environ.get("K_SERVICE"):
            url = f"https://{request_host}/join"
            return jsonify(data=f"data:image/png;base64,{make_qr_data(url)}", url=url)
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
        with state.lock:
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
                    if phase == "reveal"
                    else None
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
                    if phase == "lobby"
                    else []
                ),
                title=state.quiz["title"],
                index=state.question_index,
                total=len(state.quiz["questions"]),
                started=state.started,
                finished=phase == "finished",
            )
