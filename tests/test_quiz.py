"""Losse, lokale tests voor aanmelden en het quizverloop."""

import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import kerstquiz.question_bank as question_bank
from kerstquiz.app import create_app
from kerstquiz.config import load_quiz
from kerstquiz.question_bank import select_game, validate_bank


class QuizApplicationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.history_path = Path(self.temp_dir.name) / "played.json"
        self.history_patch = patch.object(
            question_bank, "HISTORY_PATH", self.history_path
        )
        self.history_patch.start()
        self.addCleanup(self.history_patch.stop)

        self.app = create_app()
        self.app.config.update(TESTING=True)
        self.state = self.app.config["QUIZ_STATE"]
        self.admin = self.app.test_client()
        response = self.admin.post(
            "/api/admin/login",
            json={"pin": self.app.config["ADMIN_PIN"]},
        )
        self.assertEqual(response.status_code, 200)

    def add_player(self, name: str, avatar: str):
        client = self.app.test_client()
        response = client.post(
            "/api/join", json={"name": name, "avatar": avatar}
        )
        self.assertEqual(response.status_code, 200, response.json)
        return client, response.json["player_id"]

    def test_bank_has_valid_questions_and_rotates(self) -> None:
        quiz = load_quiz()
        validate_bank(quiz)
        self.assertEqual(len(quiz["questions"]), 80)

        previous_games = []
        for _ in range(4):
            selected = select_game(quiz)
            question_ids = {question["id"] for question in selected["questions"]}
            self.assertEqual(len(question_ids), 20)
            self.assertTrue(all(question_ids.isdisjoint(old) for old in previous_games))
            previous_games.append(question_ids)

        next_ids = {
            question["id"]
            for question in select_game(quiz)["questions"]
        }
        self.assertTrue(next_ids.isdisjoint(previous_games[-1]))

    def test_names_and_portrets_are_unique_and_reconnect_works(self) -> None:
        first, player_id = self.add_player("Henk", "leo")
        duplicate_name = self.app.test_client().post(
            "/api/join", json={"name": "henk", "avatar": "noor"}
        )
        self.assertEqual(duplicate_name.status_code, 409)
        duplicate_avatar = self.app.test_client().post(
            "/api/join", json={"name": "Oma", "avatar": "leo"}
        )
        self.assertEqual(duplicate_avatar.status_code, 409)
        empty_name = self.app.test_client().post(
            "/api/join", json={"name": "  ", "avatar": "oma"}
        )
        self.assertEqual(empty_name.status_code, 400)

        refreshed = self.app.test_client()
        response = refreshed.post("/api/reconnect", json={"player_id": player_id})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(refreshed.get("/api/state").json["player"]["name"], "Henk")
        self.assertEqual(first.get("/api/state").json["player"]["name"], "Henk")

    def test_answers_lock_reveal_immediately_and_show_result(self) -> None:
        players = [self.add_player("Henk", "leo"), self.add_player("Oma", "opa")]
        self.assertEqual(self.admin.post("/api/admin/start").status_code, 200)
        question = self.state.quiz["questions"][0]
        correct = question["answer"]
        if question["type"] == "multiple_choice":
            wrong = next(choice for choice in question["choices"] if choice != correct)
        else:
            wrong = correct + question["tolerance"] * 2

        view = players[0][0].get("/api/state").json
        self.assertNotIn("prompt", view["question"])
        self.assertNotIn("answer", view["question"])
        if question["type"] == "multiple_choice":
            self.assertEqual(len(view["question"]["choices"]), 4)

        self.assertEqual(
            players[0][0].post("/api/answer", json={"answer": correct}).status_code,
            200,
        )
        self.assertEqual(
            players[0][0].post("/api/answer", json={"answer": wrong}).status_code,
            409,
        )
        self.assertEqual(
            players[1][0].post("/api/answer", json={"answer": wrong}).status_code,
            200,
        )

        screen = self.admin.get("/api/screen-state").json
        self.assertEqual(screen["phase"], "reveal")
        self.assertEqual(screen["answers_received"], 2)
        result = players[0][0].get("/api/state").json
        self.assertTrue(result["player_result"]["correct"])
        self.assertGreaterEqual(result["player_result"]["points"], 500)
        self.assertLessEqual(result["player_result"]["points"], 1000)
        if question["type"] == "multiple_choice":
            self.assertEqual(sum(screen["option_counts"].values()), 2)

    def test_one_player_answer_ends_round_and_admin_status_refreshes(self) -> None:
        player, _player_id = self.add_player("Henk", "leo")
        self.assertEqual(self.admin.post("/api/admin/start").status_code, 200)
        question = self.state.quiz["questions"][0]
        correct = question["answer"]

        response = player.post("/api/answer", json={"answer": correct})
        self.assertEqual(response.status_code, 200)
        screen = self.admin.get("/api/screen-state")
        self.assertEqual(screen.json["phase"], "reveal")

        status = self.admin.get("/api/admin/status")
        self.assertEqual(status.status_code, 200)
        self.assertEqual(status.json["phase"], "reveal")
        self.assertEqual(status.json["answers_received"], 1)

    def test_pause_freezes_timer_and_rejects_answer(self) -> None:
        player, _player_id = self.add_player("Henk", "leo")
        self.add_player("Oma", "opa")
        self.assertEqual(self.admin.post("/api/admin/start").status_code, 200)
        self.state.question_opened_at = time.monotonic() - 5
        self.assertTrue(self.admin.post("/api/admin/pause").json["paused"])
        remaining = self.state.seconds_remaining()
        time.sleep(0.05)
        self.assertEqual(self.state.seconds_remaining(), remaining)
        rejected = player.post("/api/answer", json={"answer": "test"})
        self.assertEqual(rejected.status_code, 409)
        self.assertFalse(self.admin.post("/api/admin/pause").json["paused"])
        self.state.question_opened_at = time.monotonic() - 46
        late = player.post("/api/answer", json={"answer": "test"})
        self.assertEqual(late.status_code, 409)
        self.assertEqual(self.admin.get("/api/screen-state").json["phase"], "reveal")

    def test_new_game_resets_scores_and_keeps_players(self) -> None:
        first, _player_id = self.add_player("Henk", "leo")
        self.add_player("Oma", "opa")
        self.assertEqual(self.admin.post("/api/admin/start").status_code, 200)
        first_ids = {question["id"] for question in self.state.quiz["questions"]}
        self.state.players[next(iter(self.state.players))]["score"] = 850
        self.assertEqual(self.admin.post("/api/admin/finish").status_code, 200)
        self.assertEqual(self.admin.post("/api/admin/new-game").status_code, 200)
        next_ids = {question["id"] for question in self.state.quiz["questions"]}

        self.assertTrue(first_ids.isdisjoint(next_ids))
        self.assertEqual(len(self.state.players), 2)
        self.assertTrue(
            all(player["score"] == 0 for player in self.state.players.values())
        )
        self.assertEqual(first.get("/api/state").json["phase"], "lobby")
        self.assertEqual(self.admin.post("/api/admin/start").status_code, 200)
        self.assertEqual(
            {question["id"] for question in self.state.quiz["questions"]}, next_ids
        )


if __name__ == "__main__":
    unittest.main()
