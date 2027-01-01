"""Final job, part 7: ordinary sentences reach the right tool, and talk does not.

MAYA-FEATURES.txt is not in this project. The sentences come from DAILY-MAYA.md,
VOICE-COMMANDS.md and the parsers that are in this copy. Tools whose files were
left out cannot be tried here.
"""
import unittest
from unittest.mock import AsyncMock, patch
import conftest
import agent
import registry
import stage

registry.discover()
vtuber = __import__('sys').modules['jarvis_plugin_maya_vtuber']
games = __import__('sys').modules['jarvis_plugin_maya_games_and_highlights']
obs = __import__('sys').modules['jarvis_plugin_obs_tools']


def heard(text):
    """The same order as a spoken sentence: wrapped commands, then the show parsers."""
    found = agent.direct(text)
    if found:
        return found[0]
    for parse in (vtuber.parse, games.parse):
        found = parse(text)
        if found:
            return found[0]
    return None


COMMANDS = [
    ('what time is it', 'local_time'),
    ('tell me the time', 'local_time'),
    ('open notepad', 'application'),
    ('open calculator', 'application'),
    ('close notepad', 'application'),
    ('open paint', 'application'),
    ('volume up', 'media'),
    ('volume down', 'media'),
    ('how much disk space do I have left', 'system_stats'),
    ('system report', 'system_stats'),
    ('how is my pc doing', 'system_stats'),
    ('gaming mode', 'gaming_mode'),
    ('turn gaming mode off', 'gaming_mode'),
    ('what am I playing', 'game_status'),
    ('what is the weather', 'home_weather'),
    ('remind me in 20 minutes', 'set_timer'),
    ('play some music', 'music'),
    ('look up red panda', 'look_up_3d'),          # on this PC picture_space takes this sentence
    ('search for red pandas', 'firefox_page'),
    ('go live', 'obs_start_stream'),
    ('start the stream', 'obs_start_stream'),
    ('end the stream', 'obs_stop_stream'),
    ('switch obs to just chatting', 'obs_switch_scene'),
    ('prepare for stream', 'prepare_for_stream'),
    ('turn the subtitles off', 'stream_picture'),
    ('turn subtitles on', 'stream_picture'),
    ('hide yourself on stream', 'stream_picture'),
    ('show yourself on stream', 'stream_picture'),
    ('how was the stream', 'show_report'),
    ('switch to just chatting', 'stream_scene'),
    ('emergency stop', 'emergency_stop'),
    ('small talk on', 'small_talk'),
    ('small talk off', 'small_talk'),
    ('start co-hosting', 'start_maya_vtuber'),
    ('stop co-hosting', 'stop_maya_vtuber'),
    ('start practice mode with viewers', 'start_practice'),
    ('forget stream memories', 'forget_stream_memories'),
    ('start bingo', 'start_bingo'),
    ('mute', 'volume'),
    ('open firefox', 'application'),
    ('what time is it now', 'local_time'),
    ('Maya, what time is it', 'local_time'),
    ('please open notepad', 'application'),
    ('could you open calculator', 'application'),
    ('volume up by two', 'media'),
    ('system stats', 'system_stats'),
    ('check system stats', 'system_stats'),
    ('turn on gaming mode', 'gaming_mode'),
    ('gaming mode off', 'gaming_mode'),
    ('what game am I playing', 'game_status'),
    ('remind me in 5 minutes', 'set_timer'),
    ('go live on twitch', 'obs_start_stream'),
    ('stop my stream', 'obs_stop_stream'),
    ('prepare for the stream', 'prepare_for_stream'),
    ('turn the subtitles on', 'stream_picture'),
    ('hide yourself on the stream', 'stream_picture'),
    ('show me the stream report', 'show_report'),
    ('start cohosting', 'start_maya_vtuber'),
    ('tell me a story about a fox for 5 minutes', 'tell_story'),
]

TALK = [
    'hello Maya',
    'I watched Titanic again',
    'that film was sad',
    'I liked the book',
    'the ending surprised me',
    'he was brave in that scene',
    'she made me laugh',
    'I disagree with that joke',
    'today was quiet',
    'I am a bit tired',
    'what do you think of winter',
    'tell me something nice',
    'that was a good episode',
    'I changed my mind',
    'anyway, the cat sat down',
    'haha that was silly',
    'I do not know',
    'maybe later',
    'the soup was too salty',
    'I walked to the shop',
    'my favourite colour is blue',
    'do you like rain',
    'the song got stuck in my head',
    'I finished the chapter',
    'that character was unfair',
    'I feel better now',
    'let us talk about bread',
    'the match was close',
    'I spilled the tea',
    'nothing much happened',
    'I saw a bird',
    'the puzzle was hard',
    'I liked the quiet part',
    'we can stop there',
    'that is enough for now',
    'I am listening',
    'go on',
    'why though',
    'fair enough',
    'I had a slow morning',
    'the bus was late',
    'I made toast',
    'the window is open',
    'it is colder today',
    'I read two pages',
    'the joke landed',
    'I missed the start',
    'that sounds fine',
    'I will think about it',
    'thanks for listening',
]


class Daily(unittest.TestCase):
    def test_at_least_a_hundred_sentences(self):
        self.assertGreaterEqual(len(COMMANDS) + len(TALK), 100)

    def test_commands_reach_the_right_tool(self):
        missed = []
        for said, tool in COMMANDS:
            got = heard(said)
            if got != tool:
                missed.append((said, tool, got))
        self.assertEqual(missed, [])

    def test_a_short_story_at_home_stays_talk(self):
        self.assertIsNone(heard('tell me a story'))

    def test_ordinary_talk_starts_no_tool(self):
        started = [(said, heard(said)) for said in TALK if heard(said)]
        self.assertEqual(started, [])

    def test_delete_asks_first(self):
        self.assertEqual(registry.tools['forget_stream_memories'][1], 'high')
        self.assertNotIn('forget_stream_memories', registry.CAN_RUN)

    def test_go_live_and_publish_ask_first(self):
        self.assertIn('asks the user first', registry.tools['obs_start_stream'][0]['function']['description'])
        self.assertIn('asks the user first', registry.tools['obs_stop_stream'][0]['function']['description'])
        self.assertEqual(registry.tools['start_youtube_live'][1], 'high')
        self.assertNotIn('start_youtube_live', registry.CAN_RUN)


class Asks(unittest.IsolatedAsyncioTestCase):
    async def test_a_delete_does_not_run_without_yes(self):
        ran = []
        spec, risk, fn = registry.tools['forget_stream_memories']
        async def no(name, args):
            return False
        with patch.dict(registry.tools, {'forget_stream_memories': (spec, risk, lambda **k: ran.append(k) or 'gone')}):
            with self.assertRaises(registry.Declined):
                await registry.execute({'name': 'forget_stream_memories', 'arguments': {}}, no, AsyncMock())
        self.assertEqual(ran, [])

    async def test_go_live_does_not_start_the_stream_by_itself(self):
        asked = []
        def look():
            return dict(on=True, live=False, scene='Just Chatting', muted=False)
        def ask(what, **k):
            asked.append(what)
            if what == 'GetStreamStatus':
                return dict(outputActive=False)
            return {}
        async def refresh():
            return dict(on=True, live=False, scene='Just Chatting', muted=False)
        with patch.object(obs, 'look', look), patch.object(obs, 'ask', ask), patch.object(obs, 'refresh', refresh):
            said = await obs.obs_start_stream()
        self.assertNotIn('StartStream', asked)
        self.assertTrue(said)


if __name__ == '__main__':
    unittest.main()
