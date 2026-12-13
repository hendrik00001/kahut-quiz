"""Eenvoudige gedeelde quizstatus voor één lokale quizserver."""

import math
import time
from threading import RLock

PLAYER_ACTIVE_SECONDS = 12


class QuizState:
    def __init__(self) -> None:
        self.lock = RLock()
        self.players: dict[str, dict] = {}
        self.question_index = -1
        self.started = False
        self.paused = False
        self.paused_at: float | None = None
        self.question_opened_at: float | None = None
        self.question_revealed = False
        self.quiz: dict = {"questions": [], "title": "Kerstquiz"}
        self.question_bank: dict = self.quiz
        self.game_prepared = False

    def start_question(self, index: int) -> None:
        with self.lock:
            self.started = True
            self.question_index = index
            self.question_opened_at = time.monotonic()
            self.question_revealed = False
            self.paused = False
            self.paused_at = None

    def toggle_pause(self) -> bool:
        with self.lock:
            if self.paused:
                if self.question_opened_at is not None and self.paused_at is not None:
                    self.question_opened_at += time.monotonic() - self.paused_at
                self.paused = False
                self.paused_at = None
            else:
                self.paused = True
                self.paused_at = time.monotonic()
            return self.paused

    def seconds_remaining(self) -> int:
        if self.question_opened_at is None or self.question_revealed:
            return 0
        question = self.quiz["questions"][self.question_index]
        duration = max(1, int(question.get("time_limit", 45)))
        now = (
            self.paused_at
            if self.paused and self.paused_at is not None
            else time.monotonic()
        )
        elapsed = now - self.question_opened_at
        return max(0, math.ceil(duration - elapsed))

    def speed_multiplier(self) -> float:
        """Return a multiplier between 0.5 and 1 based on answer speed."""
        if self.question_opened_at is None:
            return 0.5
        question = self.quiz["questions"][self.question_index]
        duration = max(1, int(question.get("time_limit", 45)))
        now = (
            self.paused_at
            if self.paused and self.paused_at is not None
            else time.monotonic()
        )
        remaining = max(0.0, duration - (now - self.question_opened_at))
        return 0.5 + 0.5 * remaining / duration

    def answers_received(self, active_only: bool = False) -> int:
        if not 0 <= self.question_index < len(self.quiz["questions"]):
            return 0
        question_id = self.quiz["questions"][self.question_index]["id"]
        players = self.active_players() if active_only else self.players.values()
        return sum(question_id in player["answers"] for player in players)

    def active_players(self) -> list[dict]:
        cutoff = time.monotonic() - PLAYER_ACTIVE_SECONDS
        return [
            player
            for player in self.players.values()
            if player.get("last_seen", 0) >= cutoff
        ]

    def answer_counts(self) -> dict[str, int]:
        if not 0 <= self.question_index < len(self.quiz["questions"]):
            return {}
        question = self.quiz["questions"][self.question_index]
        if question["type"] not in {"multiple_choice", "location"}:
            return {}
        labels = [
            choice["label"] if isinstance(choice, dict) else choice
            for choice in question["choices"]
        ]
        counts = {choice: 0 for choice in labels}
        for player in self.players.values():
            response = player["answers"].get(question["id"])
            if response and response["value"] in counts:
                counts[response["value"]] += 1
        return counts

    def reset_players(self) -> None:
        with self.lock:
            for player in self.players.values():
                player["score"] = 0
                player["answers"] = {}
            self.started = False
            self.question_index = -1
            self.question_opened_at = None
            self.question_revealed = False
            self.paused = False
            self.paused_at = None
            self.game_prepared = False

    def maybe_reveal(self) -> None:
        with self.lock:
            if not self.started or self.paused or self.question_revealed:
                return
            if not 0 <= self.question_index < len(self.quiz["questions"]):
                return
            question = self.quiz["questions"][self.question_index]
            question_id = question["id"]
            active_players = self.active_players()
            everyone_answered = bool(active_players) and all(
                question_id in player["answers"] for player in active_players
            )
            if everyone_answered or self.seconds_remaining() == 0:
                self.reveal_question()

    def reveal_question(self) -> None:
        with self.lock:
            if self.question_revealed:
                return
            question_id = self.quiz["questions"][self.question_index]["id"]
            for player in self.players.values():
                response = player["answers"].get(question_id)
                if response is not None and not response["awarded"]:
                    player["score"] += response["points"]
                    response["awarded"] = True
            self.question_revealed = True

    def reveal_results(self) -> list[dict]:
        question = self.quiz["questions"][self.question_index]
        question_id = question["id"]
        is_estimate = question["type"] == "estimate"
        correct_answer = float(question["answer"]) if is_estimate else None
        results = []
        for player in self.players.values():
            response = player["answers"].get(question_id)
            difference = None
            if response is not None and question["type"] in {"location", "map_guess"}:
                difference = response.get("difference")
            elif is_estimate and response is not None:
                difference = round(abs(float(response["value"]) - correct_answer), 2)
            results.append(
                {
                    "name": player["name"],
                    "avatar": player["avatar"],
                    "answered": response is not None,
                    "correct": bool(response and response["correct"]),
                    "answer": response["value"] if response else None,
                    "points": response["points"] if response else 0,
                    "difference": difference,
                    "total_score": player["score"],
                }
            )
        if is_estimate:
            return sorted(
                results,
                key=lambda item: (
                    item["difference"] is None,
                    item["difference"]
                    if item["difference"] is not None
                    else float("inf"),
                    item["name"].casefold(),
                ),
            )
        if question["type"] in {"location", "map_guess"}:
            return sorted(
                results,
                key=lambda item: (
                    item["difference"] is None,
                    item["difference"]
                    if item["difference"] is not None
                    else float("inf"),
                    item["name"].casefold(),
                ),
            )
        return sorted(
            results,
            key=lambda item: (-item["points"], item["name"].casefold()),
        )

    def public_question(self) -> dict | None:
        if not self.started or not (
            0 <= self.question_index < len(self.quiz["questions"])
        ):
            return None
        question = self.quiz["questions"][self.question_index].copy()
        question.pop("answer", None)
        question.pop("tolerance", None)
        question.pop("points", None)
        for field in ("target", "maximum_distance_km", "correct_radius_km"):
            question.pop(field, None)
        if question.get("type") == "location":
            question["choices"] = [choice["label"] for choice in question["choices"]]
        if question.get("deezer_query"):
            question["music_preview_pending"] = not bool(question.get("music_url"))
        for field in (
            "deezer_query",
            "deezer_title",
            "deezer_artist",
            "music_credit",
            "deezer_link",
        ):
            question.pop(field, None)
        return question

    def participant_question(self) -> dict | None:
        """Return only the answer controls; the prompt belongs on the TV screen."""
        question = self.public_question()
        if question is None:
            return None
        for field in (
            "prompt",
            "instruction",
            "image",
            "video",
            "audio",
            "music_url",
            "time_limit",
            "points",
            "music_preview_pending",
            "image_url",
            "image_credit",
            "image_link",
        ):
            question.pop(field, None)
        return question

    def leaderboard(self) -> list[dict]:
        return sorted(
            (
                {
                    "name": p["name"],
                    "avatar": p["avatar"],
                    "score": p["score"],
                }
                for p in self.players.values()
            ),
            key=lambda player: (-player["score"], player["name"].casefold()),
        )
