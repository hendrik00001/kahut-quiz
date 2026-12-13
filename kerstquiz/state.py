"""Eenvoudige gedeelde quizstatus voor één lokale quizserver."""

from threading import Lock


class QuizState:
    def __init__(self) -> None:
        self.lock = Lock()
        self.players: dict[str, dict] = {}
        self.question_index = -1
        self.started = False
        self.quiz: dict = {"questions": [], "title": "Kerstquiz"}

    def public_question(self) -> dict | None:
        if not self.started or not 0 <= self.question_index < len(self.quiz["questions"]):
            return None
        question = self.quiz["questions"][self.question_index].copy()
        question.pop("answer", None)
        question.pop("tolerance", None)
        return question

    def leaderboard(self) -> list[dict]:
        return sorted(
            ({"name": p["name"], "score": p["score"]} for p in self.players.values()),
            key=lambda player: (-player["score"], player["name"].casefold()),
        )
