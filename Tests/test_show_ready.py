"""Final job, part 5: prepare checks, cards, report, 15-minute subjects, reconnect."""
import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import conftest
import prepare_stream as p
import show_plan
import stage
import window
from twitch_chat import Event


class Prepare(unittest.IsolatedAsyncioTestCase):
    def tools(self, scene='Just Chatting', size=1080):
        answers = dict(
            GetVideoSettings=dict(outputWidth=size * 16 // 9, outputHeight=size, fpsNumerator=60, fpsDenominator=1),
            GetStats=dict(availableDiskSpace=500 * 1024),
            GetSpecialInputs=dict(desktop1='Desktop Audio', mic1='Mic/Aux', mic2=None),
        )

        def ask(what, **k):
            if what == 'GetInputMute':
                return dict(inputMuted=False)
            return answers[what]

        return SimpleNamespace(look=lambda: dict(on=True, live=False, scene=scene), scenes=list(p.NEED), ask=ask, Problem=Exception)

    async def test_wrong_scene_and_wrong_size_say_what_to_do(self):
        with patch.object(p, '_obs', lambda: self.tools(scene='Privacy')):
            rows = {r['name']: r for r in await p.obs()}
        self.assertEqual(rows['Right scene']['state'], 'red')
        self.assertIn('Just Chatting', rows['Right scene']['text'])
        with patch.object(p, '_obs', lambda: self.tools(size=720)):
            rows = {r['name']: r for r in await p.obs()}
        self.assertEqual(rows['Picture size']['state'], 'yellow')
        self.assertIn('1920', rows['Picture size']['text'])

    async def test_figure_check_never_starts_vtube(self):
        row = await p.figure()
        self.assertIn(row['state'], ('green', 'yellow'))
        self.assertIn('VTube Studio', row['text'])
        self.assertNotIn('start a stream', row['text'].lower())


class Cards(unittest.IsolatedAsyncioTestCase):
    async def test_invented_cards_reach_the_picture_and_stay_off_privacy(self):
        sent = []

        async def out(kind, data):
            sent.append((kind, data))

        event = Event('sub', 'NiaPollen', amount=1)
        follow = Event('follow', 'BoLantern')
        with patch.object(window, '_to_viewers', out), patch.object(window, 'watchers', {1}), patch.object(window, '_loop', asyncio.get_running_loop()), patch.object(stage, 'private', False), patch.object(stage, '_silent', 0.), patch.dict(window.overlay, cards=True), patch.object(stage, 'bad', lambda t: ''):
            self.assertTrue(window.card(event, test=True))
            self.assertTrue(window.public_card('follow', 'BoLantern', test=True))
            self.assertTrue(window.public_card('follower_goal', current=3, target=10, test=True))
            await asyncio.sleep(0.03)
            self.assertEqual([k for k, _ in sent], ['card', 'publicCard', 'publicCard'])
            sent.clear()
            with patch.object(stage, 'private', True):
                self.assertFalse(window.card(event, test=True))
                self.assertFalse(window.public_card('follow', 'BoLantern', test=True))
            stage.hush()
            try:
                self.assertFalse(window.card(event, test=True))
                self.assertFalse(window.public_card('follower_goal', current=3, target=10, test=True))
            finally:
                stage.hush(0)
            await asyncio.sleep(0.03)
            self.assertIn(('publicCard', dict(hide=True)), sent)
            self.assertFalse(any(k == 'card' for k, _ in sent))
        import director
        director._known.clear()
        with patch.object(window, 'public_card', return_value=True) as card:
            director.twice(follow)
            card.assert_called_with('follow', 'BoLantern')


class Plan(unittest.TestCase):
    def test_a_long_subject_gives_way_after_fifteen_minutes(self):
        plan = show_plan.Plan(rng=__import__('random').Random(1))
        first = plan.next([], 0)
        self.assertIsNotNone(first)
        plan.subject_at = 0
        later = plan.next([], 901)
        self.assertIsNotNone(later)
        self.assertNotEqual(getattr(first, 'about', ''), getattr(later, 'about', 'x'))


class Report(unittest.TestCase):
    def test_report_text_has_no_chat_words(self):
        from Brain import show_report
        text = show_report.tell()
        self.assertNotIn('password', text.lower())
        self.assertNotIn('address', text.lower())


class Link(unittest.TestCase):
    def test_a_break_note_is_only_for_owner(self):
        import show_link
        show_link.notes.clear()
        text = show_link.tell('The Twitch chat stopped. I keep trying. Viewers do not hear this.')
        self.assertIn('Viewers do not hear this', text)
        self.assertEqual(show_link.last(), text)

    def test_a_later_first_message_asks_for_a_welcome(self):
        import director
        note = director.told(Event('chat', 'LateFriend', 'hello there', first=True))
        self.assertIn('came in later', note)
        self.assertIn('Welcome', note)


class Breaks(unittest.TestCase):
    def test_a_long_show_asks_for_a_break(self):
        plan = show_plan.Plan(rng=__import__('random').Random(2))
        plan.next([], 0)
        item = plan.next([], 45 * 60)
        self.assertIn('short break', item.task)

    def test_a_failed_line_does_not_wait_a_long_silence(self):
        import flow
        pace = flow.Flow(rng=__import__('random').Random(1))
        pace.alone = True
        pace.dry = 3
        pace.failed()
        self.assertLessEqual(pace.gap, 8)

    def test_a_short_what_is_worth_an_answer(self):
        import director
        from twitch_chat import Event
        line = director.Lineup()
        low = line.score(Event('chat', 'Oak', 'what'))
        hi = line.score(Event('chat', 'Oak', 'lol'))
        self.assertGreater(low, hi)


if __name__ == '__main__':
    unittest.main()
