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

    def participant_question(self) -> dict | None:
        """Return only the answer controls; the prompt belongs on the TV screen."""
        question = self.public_question()
        if question is None:
            return None
        for field in ("prompt", "image", "video", "audio", "music_url"):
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
