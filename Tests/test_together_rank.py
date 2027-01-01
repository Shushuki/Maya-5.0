"""Job 13 step 7: a ranking Robin asks for, empty lines, and silence with Robin there."""
import asyncio
import json
import random
import unittest
from unittest.mock import patch
import conftest
import director
import engine
import flow
import pace
import ranking
import stage
import voice


RANK = (
    "Fifth place: pretzels, because they are loud. "
    "Fourth place: nuts, because they vanish. "
    "Third place: fruit, because it is honest. "
    "Second place: popcorn, because it fills the bowl. "
    "First place: chips, because they crunch."
)


class Ranking(unittest.TestCase):
    def test_rank_these_five_snacks_is_a_request(self):
        self.assertTrue(ranking.asked("rank these five snacks"))
        self.assertEqual(ranking.many("rank these five snacks"), 5)
        self.assertEqual(ranking.items("rank these five snacks"), [])
        self.assertIn("5 things", ranking.note("rank these five snacks"))

    def test_named_things_must_all_appear(self):
        asked = "rank chips, nuts, fruit, popcorn and pretzels"
        self.assertEqual(ranking.items(asked), ["chips", "nuts", "fruit", "popcorn", "pretzels"])
        self.assertTrue(ranking.good(RANK, asked))
        self.assertFalse(ranking.good("Chips are the best.", asked))
        self.assertFalse(ranking.good(RANK.replace(" because they crunch", ""), asked))

    def test_a_plain_winner_is_no_ranking(self):
        self.assertFalse(ranking.good("I like chips best.", "rank these five snacks"))
        self.assertTrue(ranking.good(RANK, "rank these five snacks"))

    def test_what_rank_is_gold_is_no_request(self):
        self.assertFalse(ranking.asked("what rank is gold"))
        self.assertTrue(ranking.good("Gold is shiny.", "what rank is gold"))

    def test_the_brain_is_told_to_rank(self):
        rows = []

        async def ask(messages, form=None, *a, **k):
            rows.append(messages[-1]["content"])
            return json.dumps(dict(angle="x", line=RANK, mood="happy", gesture="", next="", then="done", worth=2))

        async def go():
            with patch.object(stage, "ask", ask), patch.object(engine, "_three", True):
                return await director.think('Robin says: "rank these five snacks"', about="rank these five snacks", who="Robin")

        out = asyncio.run(go())
        self.assertTrue(rows)
        self.assertIn("ranking of 5 things", rows[0])
        self.assertTrue(ranking.good(out["line"], "rank these five snacks"), out["line"])


class Empty(unittest.TestCase):
    def test_tidy_can_empty_a_line_of_only_signs(self):
        self.assertEqual(stage.tidy("***"), "")
        self.assertEqual(stage.tidy("<smile>"), "")

    def test_the_brain_can_give_an_empty_line(self):
        async def ask(messages, form=None, *a, **k):
            return json.dumps(dict(angle="x", line="", mood="happy", gesture="", next="", then="done", worth=2))

        async def go():
            with patch.object(stage, "ask", ask), patch.object(engine, "_three", True):
                return await director.think('Robin says: "hello"', about="hello", who="Robin")

        out = asyncio.run(go())
        self.assertEqual(out["line"], "")

    def test_stage_say_does_not_speak_an_empty_line(self):
        end = asyncio.run(stage.say(""))
        self.assertEqual(end, "nothing")
        end = asyncio.run(stage.say("***"))
        self.assertEqual(end, "nothing")

    def test_the_voice_never_takes_an_empty_line(self):
        v = voice.Voice(lambda *a: None)
        v.output = True
        v.speak("")
        v.speak("   ")
        v.speak_local("")
        self.assertTrue(v.audio.empty())
        v.close()


class Silence(unittest.TestCase):
    def test_with_owner_there_a_chosen_silence_stays_under_52(self):
        self.assertLessEqual(pace.MOST, 40)
        gaps = []
        for n in range(400):
            f = pace.Together(random.Random(n))
            f.talk = pace.Talk(0.2, 3, 700)
            f.after("answer", "Lamps are odd.", flow.Look(pair=True, silent=99.0, quiet=99.0, topic="lamps"))
            gaps.append(f.gap)
            f.choose(flow.Look(pair=True, silent=10.0, quiet=10.0, topic="lamps", item="x"))
            gaps.append(f.gap)
            f.after("answer", "That was hard.", flow.Look(pair=True, silent=99.0, quiet=99.0, topic="lamps"), True)
            self.assertGreaterEqual(f.gap, 40)      # after something hard she leaves more room, on purpose
        self.assertTrue(gaps)
        self.assertLessEqual(max(gaps), 40)
        self.assertLess(max(gaps), 52)

    def test_flow_with_owner_is_capped_too(self):
        f = flow.Flow(True, random.Random(3))
        gaps = []
        for n in range(200):
            f.dry = n % 5
            f.failed("ask")
            gaps.append(f.gap)
        self.assertLessEqual(max(gaps), 40)


if __name__ == "__main__":
    unittest.main()
