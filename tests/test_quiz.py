"""Losse, lokale tests voor aanmelden en het quizverloop."""

import json
import logging
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import kerstquiz.config as app_config
import kerstquiz.question_bank as question_bank
import kerstquiz.routes.admin as admin_routes
from kerstquiz.app import create_app
from kerstquiz.config import load_quiz
from kerstquiz.deezer import refresh_previews
from kerstquiz.logging_setup import configure_logging
from kerstquiz.question_bank import select_game, validate_bank
from kerstquiz.scoring import location_points, score_answer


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
        self.settings_path = Path(self.temp_dir.name) / "settings.json"
        self.secrets_path = Path(self.temp_dir.name) / "secrets.json"
        self.settings_path.write_text(
            json.dumps({"host": "127.0.0.1", "port": 8000, "advertise_host": ""}),
            encoding="utf-8",
        )
        self.secrets_path.write_text(
            json.dumps({"admin_pin": "test-pin"}), encoding="utf-8"
        )
        self.settings_patch = patch.object(
            app_config, "SETTINGS_PATH", self.settings_path
        )
        self.secrets_patch = patch.object(app_config, "SECRETS_PATH", self.secrets_path)
        self.settings_patch.start()
        self.secrets_patch.start()
        self.addCleanup(self.settings_patch.stop)
        self.addCleanup(self.secrets_patch.stop)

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
        response = client.post("/api/join", json={"name": name, "avatar": avatar})
        self.assertEqual(response.status_code, 200, response.json)
        return client, response.json["player_id"]

    def test_bank_has_valid_questions_and_rotates(self) -> None:
        quiz = load_quiz()
        validate_bank(quiz)
        self.assertEqual(len(quiz["questions"]), 97)
        self.assertEqual(
            sum(question["type"] == "map_guess" for question in quiz["questions"]), 5
        )

        previous_games = []
        for _ in range(4):
            selected = select_game(quiz)
            question_ids = {question["id"] for question in selected["questions"]}
            self.assertEqual(len(question_ids), 20)
            self.assertTrue(any(q["type"] == "estimate" for q in selected["questions"]))
            self.assertTrue(any(q["type"] == "location" for q in selected["questions"]))
            if not previous_games:
                self.assertTrue(
                    any(q["type"] == "map_guess" for q in selected["questions"])
                )
            self.assertTrue(
                any(
                    q.get("deezer_query") or q.get("offline_melody")
                    for q in selected["questions"]
                )
            )
            self.assertTrue(all(question_ids.isdisjoint(old) for old in previous_games))
            previous_games.append(question_ids)

        next_ids = {question["id"] for question in select_game(quiz)["questions"]}
        self.assertTrue(next_ids.isdisjoint(previous_games[-1]))

    def test_estimate_tolerance_is_optional_but_must_be_positive_when_set(self) -> None:
        quiz = load_quiz()
        estimate = next(q for q in quiz["questions"] if q["type"] == "estimate")
        estimate.pop("tolerance", None)
        validate_bank(quiz)
        estimate["tolerance"] = 0
        with self.assertRaisesRegex(ValueError, "tolerantie"):
            validate_bank(quiz)

    def test_example_quizmaster_pin_is_rejected(self) -> None:
        self.secrets_path.write_text(
            json.dumps({"admin_pin": "kies-een-eigen-pincode"}), encoding="utf-8"
        )
        with self.assertRaisesRegex(ValueError, "voorbeeldpincode"):
            app_config.load_settings()

    def test_quizmaster_pin_can_be_loaded_from_configured_secret_file(self) -> None:
        secret_file = Path(self.temp_dir.name) / "cloud-secrets.json"
        secret_file.write_text(
            json.dumps({"admin_pin": "cloud-test-pin"}), encoding="utf-8"
        )

        with patch.dict("os.environ", {"KERSTQUIZ_SECRETS_FILE": str(secret_file)}):
            settings = app_config.load_settings()

        self.assertEqual(settings["admin_pin"], "cloud-test-pin")

    def test_settings_can_be_loaded_from_configured_file(self) -> None:
        settings_file = Path(self.temp_dir.name) / "cloud-settings.json"
        settings_file.write_text(
            json.dumps(
                {"host": "0.0.0.0", "port": 8000, "advertise_host": "quiz.example"}
            ),
            encoding="utf-8",
        )

        with patch.dict("os.environ", {"KERSTQUIZ_SETTINGS_FILE": str(settings_file)}):
            settings = app_config.load_settings()

        self.assertEqual(settings["advertise_host"], "quiz.example")

    def test_cloud_run_join_qr_uses_https_service_host(self) -> None:
        host = "kerstquiz-example.europe-west4.run.app"
        with patch.dict("os.environ", {"K_SERVICE": "kerstquiz"}):
            response = self.app.test_client().get(
                "/api/join-qr", headers={"Host": host}
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["url"], f"https://{host}/join")

    def test_quizmaster_login_is_rate_limited_and_reports_wait(self) -> None:
        now = [100.0]
        client = self.app.test_client()
        with patch.object(admin_routes.time, "monotonic", side_effect=lambda: now[0]):
            for _ in range(4):
                response = client.post("/api/admin/login", json={"pin": "wrong"})
                self.assertEqual(response.status_code, 401)
            response = client.post("/api/admin/login", json={"pin": "wrong"})
            self.assertEqual(response.status_code, 429)
            self.assertEqual(response.headers["Retry-After"], "60")
            blocked = client.post(
                "/api/admin/login", json={"pin": self.app.config["ADMIN_PIN"]}
            )
            self.assertEqual(blocked.status_code, 429)
            self.assertIn("minuut", blocked.json["error"])
            now[0] += 61
            accepted = client.post(
                "/api/admin/login", json={"pin": self.app.config["ADMIN_PIN"]}
            )
            self.assertEqual(accepted.status_code, 200)

    def test_invalid_multiple_choice_is_rejected(self) -> None:
        question = next(
            q for q in load_quiz()["questions"] if q["type"] == "multiple_choice"
        )
        self.state.question_bank = {"title": "Test", "questions": [question]}
        self.state.game_prepared = False
        player, _player_id = self.add_player("Henk", "leo")
        self.assertEqual(self.admin.post("/api/admin/start").status_code, 200)
        response = player.post("/api/answer", json={"answer": "not an option"})
        self.assertEqual(response.status_code, 400)
        self.assertIn("Kies een van de antwoorden", response.json["error"])

    def test_all_taken_avatars_have_clear_join_guidance(self) -> None:
        from kerstquiz.routes.common import PLAYER_AVATARS

        for index, avatar in enumerate(PLAYER_AVATARS):
            response = self.app.test_client().post(
                "/api/join", json={"name": f"Speler {index}", "avatar": avatar}
            )
            self.assertEqual(response.status_code, 200)
        choices = self.app.test_client().get("/api/avatars").json["avatars"]
        self.assertEqual(len(choices), 18)
        self.assertTrue(all(choice["label"] for choice in choices))
        self.assertTrue(all(not avatar["available"] for avatar in choices))
        page = self.app.test_client().get("/join").get_data(as_text=True)
        self.assertIn("Kerstman", page)
        self.assertIn("Wintervos", page)
        self.assertIn('id="avatar-capacity-note"', page)
        self.assertIn("Vraag de quizmaster iemand uit het spel te halen", page)

    def test_estimate_results_round_displayed_difference(self) -> None:
        question = next(q for q in load_quiz()["questions"] if q["type"] == "estimate")
        self.state.question_bank = {"title": "Test", "questions": [question]}
        self.state.game_prepared = False
        player, _player_id = self.add_player("Henk", "leo")
        self.assertEqual(self.admin.post("/api/admin/start").status_code, 200)
        response = player.post("/api/answer", json={"answer": question["answer"] + 0.3})
        self.assertEqual(response.status_code, 200)
        results = self.admin.get("/api/screen-state").json["results"]
        self.assertEqual(results[0]["difference"], 0.3)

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
        correct = (
            question["target"]
            if question["type"] == "map_guess"
            else question["answer"]
        )
        if question["type"] == "multiple_choice":
            wrong = next(choice for choice in question["choices"] if choice != correct)
        elif question["type"] == "estimate":
            wrong = correct + question["tolerance"] * 2
        elif question["type"] == "map_guess":
            wrong = {
                "latitude": question["target"]["latitude"] + 20,
                "longitude": question["target"]["longitude"],
            }
        else:
            wrong = next(
                choice["label"]
                for choice in question["choices"]
                if choice["label"] != correct
            )

        view = players[0][0].get("/api/state").json
        self.assertEqual(view["question"]["prompt"], question["prompt"])
        self.assertEqual(
            view["question"].get("instruction"), question.get("instruction")
        )
        self.assertNotIn("answer", view["question"])
        if question["type"] == "multiple_choice":
            self.assertEqual(len(view["question"]["choices"]), 4)

        correct_response = players[0][0].post("/api/answer", json={"answer": correct})
        self.assertEqual(correct_response.status_code, 200)
        self.assertTrue(correct_response.json["correct"])
        self.assertEqual(
            players[0][0].post("/api/answer", json={"answer": wrong}).status_code,
            409,
        )
        wrong_response = players[1][0].post("/api/answer", json={"answer": wrong})
        self.assertEqual(wrong_response.status_code, 200)
        self.assertFalse(wrong_response.json["correct"])

        screen = self.admin.get("/api/screen-state").json
        self.assertEqual(screen["phase"], "reveal")
        self.assertEqual(screen["answers_received"], 2)
        result = players[0][0].get("/api/state").json
        self.assertTrue(result["player_result"]["correct"])
        self.assertGreaterEqual(result["player_result"]["points"], 500)
        self.assertLessEqual(result["player_result"]["points"], 1050)
        if question["type"] == "multiple_choice":
            self.assertEqual(sum(screen["option_counts"].values()), 2)

    def test_one_player_answer_ends_round_and_admin_status_refreshes(self) -> None:
        player, _player_id = self.add_player("Henk", "leo")
        self.assertEqual(self.admin.post("/api/admin/start").status_code, 200)
        question = self.state.quiz["questions"][0]
        if question["type"] == "map_guess":
            correct = question["target"]
        else:
            correct = question["answer"]

        response = player.post("/api/answer", json={"answer": correct})
        self.assertEqual(response.status_code, 200)
        screen = self.admin.get("/api/screen-state")
        self.assertEqual(screen.json["phase"], "reveal")

        status = self.admin.get("/api/admin/status")
        self.assertEqual(status.status_code, 200)
        self.assertEqual(status.json["phase"], "reveal")
        self.assertEqual(status.json["answers_received"], 1)

    def test_location_scores_by_distance_and_hides_phone_coordinates(self) -> None:
        questions = [
            question
            for question in load_quiz()["questions"]
            if question["type"] == "location"
        ]
        self.state.question_bank = {"title": "Test", "questions": questions[:1]}
        self.state.game_prepared = False
        london_player, _ = self.add_player("Henk", "leo")
        rome_player, _ = self.add_player("Oma", "opa")
        self.assertEqual(self.admin.post("/api/admin/start").status_code, 200)
        question = self.state.quiz["questions"][0]
        self.assertEqual(question["type"], "location")

        phone_question = london_player.get("/api/state").json["question"]
        self.assertTrue(
            all(isinstance(place, str) for place in phone_question["choices"])
        )
        self.assertEqual(phone_question["prompt"], question["prompt"])

        self.assertEqual(
            london_player.post("/api/answer", json={"answer": "Londen"}).status_code,
            200,
        )
        self.assertEqual(
            rome_player.post("/api/answer", json={"answer": "Rome"}).status_code,
            200,
        )
        results = self.admin.get("/api/screen-state").json["results"]
        self.assertEqual(results[0]["name"], "Henk")
        self.assertLess(results[0]["difference"], results[1]["difference"])
        self.assertEqual(results[0]["points"], results[1]["points"])

    def test_deezer_refresh_updates_only_a_matching_preview(self) -> None:
        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self):
                return json.dumps(
                    {
                        "data": [
                            {
                                "title": "Last Christmas",
                                "preview": "https://cdnt-preview.dzcdn.net/sample.mp3?sig=123",
                                "link": "https://www.deezer.com/track/1",
                                "artist": {"name": "Wham!"},
                            }
                        ]
                    }
                ).encode()

        def fake_open(_request, timeout):
            self.assertGreater(timeout, 0)
            return FakeResponse()

        question = {
            "deezer_query": 'track:"Last Christmas" artist:"Wham!"',
            "deezer_title": "Last Christmas",
            "deezer_artist": "Wham!",
        }
        self.assertEqual(refresh_previews([question], opener=fake_open), (1, 0))
        self.assertIn("music_url", question)
        self.assertEqual(question["music_credit"], "Last Christmas — Wham!")
        self.assertEqual(question["deezer_link"], "https://www.deezer.com/track/1")

    def test_listening_round_uses_offline_public_domain_melody(self) -> None:
        question = next(
            question
            for question in load_quiz()["questions"]
            if question["id"] == "q082"
        )
        self.assertEqual(question["answer"], "Stille Nacht")
        self.assertEqual(question["offline_melody"], "silent_night")
        self.assertNotIn("deezer_query", question)
        page = self.app.test_client().get("/screen").get_data(as_text=True)
        self.assertIn("playOfflineMelody()", page)

    def test_speed_multiplier_ranges_from_1_to_0(self) -> None:
        question = {
            "id": "test-speed",
            "type": "multiple_choice",
            "time_limit": 40,
            "answer": "Goed",
            "choices": ["Goed", "Fout"],
            "points": 1000,
        }
        self.state.quiz = {"title": "Test", "questions": [question]}
        with patch("kerstquiz.state.time.monotonic", return_value=100.0):
            self.state.start_question(0)
        with patch("kerstquiz.state.time.monotonic", return_value=100.0):
            self.assertEqual(self.state.speed_multiplier(), 1.0)
        with patch("kerstquiz.state.time.monotonic", return_value=139.99):
            self.assertAlmostEqual(self.state.speed_multiplier(), 0.00025)
        self.assertEqual(score_answer(question, "Goed", 0.0).points, 0)

    def test_location_points_follow_distance_curve_and_speed_bonus(self) -> None:
        self.assertEqual(location_points(0, 10000, 1.0), 1050)
        self.assertEqual(location_points(2, 10000, 1.0), 1050)
        self.assertEqual(location_points(10, 10000, 1.0), 850)
        self.assertEqual(location_points(50, 10000, 1.0), 450)
        self.assertEqual(location_points(250, 10000, 1.0), 50)
        self.assertEqual(location_points(300, 10000, 1.0), 0)
        self.assertEqual(location_points(10, 10000, 0.0), 800)

    def test_public_views_do_not_leak_answers_or_deezer_search_terms(self) -> None:
        music_question = next(
            question
            for question in load_quiz()["questions"]
            if question.get("deezer_query")
        )
        self.state.question_bank = {"title": "Test", "questions": [music_question]}
        self.state.game_prepared = False
        player, _player_id = self.add_player("Henk", "leo")
        self.assertEqual(self.admin.post("/api/admin/start").status_code, 200)

        screen_question = self.admin.get("/api/screen-state").json["question"]
        phone_question = player.get("/api/state").json["question"]
        for public_question in (screen_question, phone_question):
            self.assertNotIn("answer", public_question)
            self.assertNotIn("deezer_query", public_question)
            self.assertNotIn(music_question["deezer_title"], str(public_question))
        self.assertEqual(phone_question["prompt"], music_question["prompt"])

    def test_tv_lobby_includes_players_and_pages_have_logical_controls(self) -> None:
        self.add_player("Henk", "leo")
        screen_state = self.admin.get("/api/screen-state").json
        self.assertEqual(screen_state["lobby_players"][0]["name"], "Henk")

        client = self.app.test_client()
        home_page = client.get("/").get_data(as_text=True)
        admin_page = client.get("/quizmaster").get_data(as_text=True)
        phone_page = client.get("/join").get_data(as_text=True)
        tv_page = client.get("/screen").get_data(as_text=True)
        background_image = client.get("/static/lindenheuvel-bg.png")
        self.assertEqual(background_image.status_code, 200)
        self.assertEqual(background_image.mimetype, "image/png")
        self.assertNotIn("<h1", home_page)
        self.assertNotIn(
            "Glühwein erbij, telefoons in de aanslag: "
            "tijd voor de enige echte kerststrijd!",
            home_page,
        )
        self.assertIn('href="/quizmaster"', home_page)
        self.assertIn('href="/screen"', home_page)
        self.assertNotIn("Meedoen", home_page)
        self.assertNotIn('href="/join"', home_page)
        self.assertNotIn("🎄", home_page)
        self.assertNotIn("🔴", home_page)
        self.assertNotIn("🟡", home_page)
        self.assertNotIn("🟢", home_page)
        self.assertIn('id="next-button"', admin_page)
        self.assertNotIn("start-sound", phone_page)
        self.assertNotIn("← Startscherm", phone_page)
        self.assertIn('id="question-prompt"', phone_page)
        self.assertIn('class="snowfield"', home_page)
        self.assertIn('class="snowfield"', tv_page)
        self.assertNotIn('class="winter-background"', home_page)
        self.assertNotIn('class="winter-background"', tv_page)
        self.assertNotIn('<h1 id="title"', tv_page)
        self.assertIn('id="game-panel"', tv_page)
        self.assertNotIn("Welkom", tv_page)
        self.assertNotIn("Maak je klaar", tv_page)
        self.assertIn("toggleIntroMusic()", tv_page)
        self.assertNotIn("intro-scene", tv_page)
        self.assertIn('id="lobby-roster"', tv_page)
        self.assertIn('id="participants-list"', admin_page)
        self.assertNotIn('href="/"', admin_page)
        self.assertIn("removePlayer(player.id)", admin_page)
        self.assertIn("Math.random()*maxStart", tv_page)
        self.assertIn("audioUnlocked=false", tv_page)
        self.assertIn("audioUnlocked=true", tv_page)
        self.assertIn("q.music_url,q.offline_melody].join('|')", tv_page)
        self.assertNotIn("q.music_credit].join('|')", tv_page)

    def test_map_guess_scores_by_distance_and_does_not_leak_target(self) -> None:
        question = next(
            question
            for question in load_quiz()["questions"]
            if question["type"] == "map_guess"
        )
        self.state.question_bank = {"title": "Test", "questions": [question]}
        self.state.quiz = {"title": "Test", "questions": [question]}
        self.state.game_prepared = True
        player, _player_id = self.add_player("Henk", "leo")
        self.assertEqual(self.admin.post("/api/admin/start").status_code, 200)

        phone_question = player.get("/api/state").json["question"]
        self.assertEqual(phone_question["type"], "map_guess")
        self.assertNotIn("target", phone_question)
        self.assertNotIn("image_url", phone_question)
        response = player.post(
            "/api/answer",
            json={"answer": {"latitude": 40.6892, "longitude": -74.0445}},
        )
        self.assertEqual(response.status_code, 200, response.json)
        result = self.admin.get("/api/screen-state").json
        self.assertEqual(result["phase"], "reveal")
        self.assertTrue(result["results"][0]["correct"])

    def test_quizmaster_can_remove_player_and_free_name_and_avatar(self) -> None:
        _player, player_id = self.add_player("Henk", "leo")
        response = self.admin.delete(f"/api/admin/players/{player_id}")
        self.assertEqual(response.status_code, 200, response.json)

        joined_again = self.app.test_client().post(
            "/api/join", json={"name": "Henk", "avatar": "leo"}
        )
        self.assertEqual(joined_again.status_code, 200, joined_again.json)
        self.assertEqual(self.admin.post("/api/admin/finish").status_code, 409)

    def test_info_and_error_logs_are_separate(self) -> None:
        log_dir = Path(self.temp_dir.name) / "logs"
        configure_logging(log_dir)
        logger = logging.getLogger("quiz-test")
        logger.info("test-info-entry")
        logger.error("test-error-entry")
        for handler in logging.getLogger().handlers:
            handler.flush()

        info_log = (log_dir / "info.log").read_text(encoding="utf-8")
        error_log = (log_dir / "error.log").read_text(encoding="utf-8")
        self.assertIn("test-info-entry", info_log)
        self.assertNotIn("test-error-entry", info_log)
        self.assertIn("test-error-entry", error_log)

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
        self.state.question_opened_at = time.monotonic() - 61
        late = player.post("/api/answer", json={"answer": "test"})
        self.assertEqual(late.status_code, 409)
        self.assertEqual(self.admin.get("/api/screen-state").json["phase"], "reveal")

    def test_expired_timer_reveals_and_allows_next_question(self) -> None:
        player, _player_id = self.add_player("Henk", "leo")
        questions = [
            question
            for question in load_quiz()["questions"]
            if question["type"] == "multiple_choice"
        ][:2]
        self.state.quiz = {"title": "Test", "questions": questions}
        self.state.question_bank = self.state.quiz
        self.state.game_prepared = True
        self.assertEqual(self.admin.post("/api/admin/start").status_code, 200)

        self.state.question_opened_at = (
            time.monotonic() - questions[0]["time_limit"] - 1
        )
        status = self.admin.get("/api/admin/status")
        self.assertEqual(status.json["phase"], "reveal")
        self.assertEqual(status.json["seconds_remaining"], 0)

        next_question = self.admin.post("/api/admin/next")
        self.assertEqual(next_question.status_code, 200, next_question.json)
        self.assertEqual(self.state.question_index, 1)
        self.assertEqual(self.admin.get("/api/admin/status").json["phase"], "answering")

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

    def test_participant_can_join_after_game_ends(self) -> None:
        self.add_player("Henk", "leo")
        self.assertEqual(self.admin.post("/api/admin/start").status_code, 200)
        self.assertEqual(self.admin.post("/api/admin/finish").status_code, 200)

        response = self.app.test_client().post(
            "/api/join", json={"name": "Prissie", "avatar": "noor"}
        )

        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(self.admin.get("/api/admin/status").json["phase"], "finished")

    def test_participant_cannot_join_during_live_game(self) -> None:
        self.add_player("Henk", "leo")
        self.assertEqual(self.admin.post("/api/admin/start").status_code, 200)

        response = self.app.test_client().post(
            "/api/join", json={"name": "Prissie", "avatar": "noor"}
        )

        self.assertEqual(response.status_code, 409)

    def test_login_page_has_way_back_to_home(self) -> None:
        page = self.app.test_client().get("/join").get_data(as_text=True)
        self.assertIn('href="/"', page)
        self.assertIn("Terug naar startscherm", page)


if __name__ == "__main__":
    unittest.main()
