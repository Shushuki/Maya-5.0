"""Job 13 step 1: the sure points of the second bug report, each with a test."""
import asyncio
import importlib.util
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch
import conftest
import chronicle, conversation, emergency, hosting, practice, registry, stage
from Brain import notes, show_report

def _plugin(name):
    key = 'jarvis_plugin_'+name
    if key in sys.modules:
        return sys.modules[key]
    path = Path(__file__).resolve().parent.parent/'Source'/'plugins'/(name+'.py')
    spec = importlib.util.spec_from_file_location(key, path)
    module = sys.modules[key] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

mine = _plugin('maya_practice')


class Marks(unittest.TestCase):
    def test_desktop_talk_while_obs_streams_is_public(self):
        # her memory picks by this rule, so nothing private is used while strangers can hear
        with patch.object(practice, 'now', None), patch.object(stage, 'showing', lambda: ''), patch.object(chronicle, 'on_air', lambda: True):
            self.assertEqual(chronicle.where(), 'public')

    def test_a_real_twitch_show_is_public(self):
        with patch.object(practice, 'now', None), patch.object(stage, 'showing', lambda: 'twitch'):
            self.assertEqual(chronicle.where(), 'public')

    def test_cohost_is_public_only_when_obs_streams(self):
        with patch.object(practice, 'now', None), patch.object(stage, 'showing', lambda: 'cohost'):
            with patch.object(chronicle, 'on_air', lambda: True):
                self.assertEqual(chronicle.where(), 'public')
            with patch.object(chronicle, 'on_air', lambda: False):
                self.assertEqual(chronicle.where(), 'private')

    def test_practice_stays_practice(self):
        with patch.object(practice, 'now', practice.Practice()), patch.object(stage, 'showing', lambda: 'practice'), patch.object(chronicle, 'on_air', lambda: True):
            self.assertEqual(chronicle.where(), 'practice')


class Leftovers(unittest.IsolatedAsyncioTestCase):
    async def asyncTearDown(self):
        await stage.drop_show()
        practice.end()
        conversation.clear()
        hosting.clear()

    async def test_emergency_stop_clears_the_show_talk(self):
        conversation._put(conversation.Line('Maya', 'A line from the show.', time.monotonic()))
        conversation.hard = ('Robin', time.monotonic())
        hosting.begin()
        suite = types.SimpleNamespace(clear_overlays=lambda: True)
        find = lambda name: {'stream_suite': suite}.get(name)
        with patch.object(stage, 'find', find), patch.object(stage, 'session', lambda: None), patch.object(stage, '_silent', 0.):
            await emergency.stop()
        self.assertEqual(list(conversation.lines), [])
        self.assertIsNone(conversation.hard)
        self.assertIsNone(hosting.now)

    async def test_drop_show_clears_talk_even_if_obs_still_streams(self):
        self.assertEqual(stage.claim('twitch'), '')
        async def hang():
            await asyncio.sleep(30)
        task = asyncio.create_task(hang())
        stage.started('twitch', task, lambda: None)
        conversation._put(conversation.Line('Robin', 'Something hard on the show.', time.monotonic()))
        conversation.hard = ('Robin', time.monotonic())
        with patch.object(stage, 'live', lambda: True):
            await stage.drop_show(seconds=.05)
        self.assertEqual(stage.showing(), '')
        self.assertEqual(list(conversation.lines), [])
        self.assertIsNone(conversation.hard)
        task.cancel()

    async def test_drop_show_ends_practice_even_if_the_loop_hangs(self):
        practice.begin(viewers=True)
        self.assertEqual(stage.claim('practice'), '')
        async def hang():
            await asyncio.sleep(30)
        task = asyncio.create_task(hang())
        stage.started('practice', task, lambda: None)
        await stage.drop_show(seconds=.05)
        self.assertEqual(stage.showing(), '')
        self.assertIsNone(practice.now)
        task.cancel()

    def test_stop_practice_works_when_the_show_is_already_freed(self):
        practice.begin()
        with patch.object(stage, 'showing', lambda: ''):
            said = mine.stop_practice()
        self.assertIsNone(practice.now)
        self.assertNotIn('not practising', said.lower())


class Waits(unittest.IsolatedAsyncioTestCase):
    async def test_tool_execute_has_a_time_limit(self):
        async def hang():
            await asyncio.sleep(5)
            return 'late'
        registry.tools['together_hang'] = (
            dict(type='function', function=dict(name='together_hang', description='hang', parameters=dict(type='object', properties={}))),
            'low', hang)
        self.addCleanup(lambda: registry.tools.pop('together_hang', None))
        with patch.object(registry, 'TOOL_LIMIT', .05):
            with self.assertRaises(TimeoutError):
                await registry._execute(dict(name='together_hang', arguments={}), AsyncMock(return_value=True), AsyncMock())


class Swallowed(unittest.IsolatedAsyncioTestCase):
    async def test_weigh_error_is_logged(self):
        seen = []
        async def boom(*a, **k):
            raise RuntimeError('weigh failed')
        with patch.object(notes.character, 'argued', lambda text: 'an opinion'), patch.object(notes.character, 'weigh', boom), \
             patch.object(notes.character, 'said', lambda *a, **k: None), patch.object(notes.interests, 'noticed', lambda *a, **k: None), \
             patch.object(notes.continuity, 'asked', lambda *a, **k: None), patch('activity.event', lambda *a: seen.append(a)):
            notes.after('Robin', 'what do you think of tea?', 'Tea is fine.')
            await asyncio.sleep(1.7)
        self.assertTrue(any('weigh' in str(row) for row in seen), seen)

    def test_show_report_write_error_is_logged(self):
        seen = []
        show_report.now = dict(name='twitch', at=time.time() - 200, people=set(), messages=0, subs=0, gifts=0, bits=0, raids=0, redeems=0, lines=1, words=2, lost=0)
        folder = Path(tempfile.mkdtemp())
        blocker = folder / 'not-a-folder'
        blocker.write_text('x', encoding='utf-8')
        with patch.object(show_report, '_file', lambda: blocker / 'show_reports.json'), patch('activity.event', lambda *a: seen.append(a)):
            show_report.end()
        self.assertTrue(any('show report' in str(row) for row in seen), seen)


if __name__ == '__main__':
    unittest.main()
