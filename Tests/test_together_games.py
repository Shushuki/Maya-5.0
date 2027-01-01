"""Job 13 step 4: chat games through the game code that already exists."""
import asyncio
import importlib.util
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch
import conftest
import conversation
import stage

HERE = Path(__file__).resolve().parent
PY = HERE.parent / "Source" / "python"


def _plugin(name):
    key = "jarvis_plugin_" + name
    if key in sys.modules:
        return sys.modules[key]
    path = HERE.parent / "Source" / "plugins" / (name + ".py")
    spec = importlib.util.spec_from_file_location(key, path)
    module = sys.modules[key] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


games = _plugin("maya_games_and_highlights")
suite = _plugin("stream_suite")
engine = _plugin("maya_engine")


class Bank(unittest.TestCase):
    def test_round_one_leaves_out_the_too_easy_ids(self):
        too = set(json.loads((PY / "too-easy.json").read_text(encoding="utf-8")))
        ids = {row["id"] for row in games.TRIVIA_ONLY}
        self.assertTrue(too)
        self.assertFalse(ids & too)
        self.assertIn("t001", ids)
        self.assertGreaterEqual(len(games.TRIVIA_ONLY), 245)         # a few point to where the streamer lives and are left out
        self.assertFalse(any(games.stage.hints(row['q'] + ' ' + row['a']) for row in games.TRIVIA_BANK))
        self.assertTrue(any(row["id"].startswith("u") for row in games.TRIVIA_ONLY))

    def test_riddles_are_in_the_bank_with_three_hints(self):
        self.assertEqual(len(games.RIDDLE_BANK), 60)
        self.assertTrue(all(len(row["hints"]) == 3 for row in games.RIDDLE_BANK))
        self.assertTrue(all(len(row["q"]) < 140 for row in games.TRIVIA_BANK))

    def test_bingo_squares_come_from_the_ready_list(self):
        fields = {f["text"] for f in json.loads((PY / "bingo.json").read_text(encoding="utf-8"))["fields"]}
        board = suite.generate_ai_bingo_board()
        self.assertEqual(len(board), 9)
        self.assertEqual(len(set(board)), 9)
        self.assertTrue(set(board) <= fields)


class Start(unittest.IsolatedAsyncioTestCase):
    async def test_a_viewer_cannot_start_trivia(self):
        with patch.object(games, "start_trivia_game", AsyncMock()) as start, patch.object(games, "_ACTIVE_GAME", None):
            self.assertTrue(games.handle_incoming_game_chat("Kari", "!guessme"))
            self.assertTrue(games.handle_incoming_game_chat("Kari", "!riddle"))
            await asyncio.sleep(0)
            self.assertEqual(start.call_count, 0)
            games.handle_incoming_game_chat("Streamer", "!guessme", owner=True)
            await asyncio.sleep(0)
            self.assertEqual(start.call_count, 1)
            self.assertEqual(start.call_args.kwargs.get("started_by"), "Robin")

    async def test_start_refuses_a_viewer_name(self):
        with patch.object(stage, "hushed", lambda: False):
            self.assertIn("Only the streamer", await games.start_trivia_game(started_by="Kari"))

    async def test_stop_and_privacy_start_nothing(self):
        with patch.object(stage, "_silent", __import__("time").monotonic() + 60), patch.object(games, "_obs_toggle_text_source", AsyncMock()) as shown:
            self.assertIn("silent", await games.start_trivia_game())
            self.assertIn("silent", await games.start_bingo())
            self.assertEqual(shown.await_count, 0)
        with patch.object(stage, "private", True), patch.object(games, "_obs_toggle_text_source", AsyncMock()) as shown:
            self.assertIn("silent", await games.start_trivia_game())
            self.assertEqual(shown.await_count, 0)

    async def test_owner_can_start_a_riddle_and_the_overlay_uses_obs_text(self):
        with patch.object(stage, "hushed", lambda: False), patch.object(stage, "showing", lambda: "twitch"), \
             patch.object(games, "_vt", lambda: None), patch.object(games, "_obs_toggle_text_source", AsyncMock()) as shown, \
             patch.object(games, "TRIVIA_FILE", Path(conftest.HERE) / "no-trivia-file.txt"):
            games.TRIVIA_FILE = games.JARVIS_DIR / "live_trivia.txt"
            try:
                said = await games.start_trivia_game(kind="riddle")
                self.assertIn("Riddle:", said)
                self.assertEqual(games._ACTIVE_GAME["kind"], "riddle")
                self.assertEqual(len(games._ACTIVE_GAME["hints"]), 3)
                shown.assert_awaited()
                self.assertEqual(shown.await_args.args[0], "MayaTriviaOverlay")
            finally:
                if games._GAME_TASK:
                    games._GAME_TASK.cancel()
                games._ACTIVE_GAME = None
                await games.stop_trivia_game()


class Predict(unittest.TestCase):
    def test_a_prediction_without_a_question_uses_the_ready_list(self):
        ready = {p["prediction"].rstrip(". ") + ("?" if not p["prediction"].endswith("?") else "") for p in json.loads((PY / "predictions.json").read_text(encoding="utf-8"))["predictions"]}
        picked = engine._pick_prediction()
        self.assertTrue(picked.endswith("?"))
        self.assertLessEqual(len(picked), 140)
        self.assertTrue(any(picked.rstrip("?") in text or text.startswith(picked.rstrip("?")) for text in ready) or picked in ready)
        self.assertEqual(engine.parse("start a prediction"), ("chat_round", dict(kind="prediction", question="")))
        self.assertEqual(engine.parse("start a prediction, will I win this race"), ("chat_round", dict(kind="prediction", question="Will Robin win this race?")))

    def test_owner_starts_the_prediction_round(self):
        import activities
        rounds = activities.Activities(None, list(games.TRIVIA_BANK))
        with patch.object(conversation, "rounds", rounds), patch.object(stage, "bad", lambda q: False):
            self.assertIn("moment", engine.chat_round("prediction"))
            self.assertEqual(rounds.wanted, "prediction")
            self.assertTrue(rounds.bet.endswith("?"))


