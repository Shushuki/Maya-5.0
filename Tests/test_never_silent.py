"""1 January 2027, the first real live: she fell silent twice, 13:59 and 14:20, until Robin started her again. Her window did not read any more, and every send waited for it."""
import asyncio, json, tempfile, time, types, unittest
from pathlib import Path
from unittest.mock import patch
import conftest
import live_care, speech_gate, stage, window


class Deaf:
    """A window that is hidden: it takes some packets and then reads nothing more."""
    closed = False
    def __init__(self): self.reads, self.got = asyncio.Event(), []
    async def send_json(self, packet):
        await self.reads.wait(); self.got.append(packet['kind'])

class Window(unittest.IsolatedAsyncioTestCase):
    async def test_a_window_that_reads_nothing_does_not_stop_her(self):
        ws = Deaf(); wire = window.Wire(ws); wire.PATIENCE = .1; wire.REST = .2
        began = time.monotonic()
        for n in range(200): await wire.send('desk' if n % 2 else 'state', {})
        self.assertLess(time.monotonic() - began, 1.5); self.assertTrue(wire.deaf)
        await wire.send('tracker', dict(n=1)); await wire.send('tracker', dict(n=2))
        self.assertEqual(wire.kept['tracker'], dict(n=2))
        ws.reads.set(); await asyncio.sleep(.25)
        with patch.object(window, 'page', wire), patch.object(window, '_loop', asyncio.get_running_loop()):
            await wire.send('state', 'idle'); await asyncio.sleep(.1)
        self.assertFalse(wire.deaf); self.assertEqual(ws.got.count('tracker'), 1); self.assertEqual(wire.kept, {})
    async def test_two_senders_at_once_do_not_wait_for_each_other(self):
        wire = window.Wire(Deaf()); wire.PATIENCE = .1
        await asyncio.wait_for(asyncio.gather(*(wire.send('token', 'x') for _ in range(50))), 1)
    async def test_a_picture_in_obs_that_hangs(self):
        ws = Deaf()
        class Good(Deaf):
            async def send_json(self, packet): self.got.append(packet['kind'])
        good = Good()
        with patch.object(window, 'watchers', {ws, good}):
            await asyncio.wait_for(window._all('state', 'idle'), 4); await asyncio.wait_for(window._all('state', 'idle'), .5)
        self.assertEqual(good.got, ['state', 'state'])

class Guard(unittest.IsolatedAsyncioTestCase):
    def setUp(self): live_care.health.reset()
    async def test_a_turn_that_hangs_is_freed_and_written_down(self):
        async def never_comes(): await asyncio.Event().wait()
        async def turn(): await never_comes()
        with self.assertRaises(live_care.Stuck) as caught: await live_care.guarded(turn(), .2, .05)
        self.assertIn('test_never_silent.py', str(caught.exception)); self.assertIn('never_comes', str(caught.exception))
        self.assertEqual(live_care.health.told()['freed'], 1)
    async def test_work_that_moves_is_left_alone(self):
        async def turn():
            for _ in range(6): live_care.sign(); await asyncio.sleep(.1)
            return 'said'
        self.assertEqual(await live_care.guarded(turn(), .3, .05), 'said')
        async def sings(): await asyncio.sleep(.6); return 'sung'
        with patch.object(speech_gate, 'now', (1, 2, 3)): self.assertEqual(await live_care.guarded(sings(), .2, .05), 'sung')
    async def test_the_end_of_the_show_ends_the_turn(self):
        ended = []
        async def turn():
            try: await asyncio.sleep(9)
            finally: ended.append(1)
        job = asyncio.ensure_future(live_care.guarded(turn())); await asyncio.sleep(.05); job.cancel()
        await asyncio.wait([job]); await asyncio.sleep(.05); self.assertEqual(ended, [1])
    async def test_an_error_stays_an_error(self):
        async def turn(): raise ValueError('x')
        with self.assertRaises(ValueError): await live_care.guarded(turn())
    async def test_work_for_robin_does_not_silence_a_show_for_ever(self):
        task = asyncio.ensure_future(asyncio.sleep(9))
        sess = types.SimpleNamespace(task=task, busy=False, recording=False, gate=types.SimpleNamespace(pending=[]), voice=types.SimpleNamespace(playing=False, output=True, quiet=False), free=lambda: False)
        with patch.object(stage, 'session', lambda: sess), patch.object(stage, '_show', types.SimpleNamespace(ending=False)):
            self.assertEqual(stage.busy(), 'busy'); self.assertIn('asked for', stage.because('busy'))
            with patch.object(stage, 'LONGEST_WAIT', -1): self.assertEqual(stage.busy(), ''); self.assertFalse(stage.called())
            sess.gate.pending = [1]
            with patch.object(stage, 'LONGEST_WAIT', -1): self.assertEqual(stage.busy(), 'busy'); self.assertIn('yes or no', stage.because('busy'))
        task.cancel()

class Again(unittest.TestCase):
    """TikTok sends the last messages again after every new connection."""
    def setUp(self):
        import sys; self.host = sys.modules.get('jarvis_plugin_maya_tiktok_host') or __import__('test_tiktok_show').tiktok
    def test_old_messages_are_known_after_a_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'seen.json'; one = dict(kind='chat', id='77', uid='1', handle='a', text='Hade')
            seen = self.host.Seen(path); self.assertFalse(seen.before(one)); self.assertTrue(seen.before(one)); seen.save()
            self.assertNotIn('Hade', path.read_text()); self.assertTrue(self.host.Seen(path).before(one)); self.assertFalse(self.host.Seen(path).before(dict(one, id='78')))
            path.write_text('broken'); self.assertFalse(self.host.Seen(path).before(one))
    def test_without_a_number_the_same_words_may_come_again_later(self):
        seen = self.host.Seen(); hi = dict(kind='chat', id='', uid='1', handle='a', text='hi')
        self.assertFalse(seen.before(hi)); self.assertTrue(seen.before(hi)); seen.joined -= 60; self.assertFalse(seen.before(hi))
import test_tiktok_show as shows
class Live(shows.Show):
    async def test_a_whole_show_with_a_hidden_window(self):
        """Every packet to her window hangs, like on 1 January. She has to answer all the same."""
        await self.on()
        new = iter(('I heard you fine, the microphone is brave.','A raccoon would make a great landlord.','Stairs are just a polite wall.','Nobody trusts a quiet blender.','Umbrellas hold a grudge in July.','My favourite number owes me money.') * 9)
        self.answer = lambda text: next(new)
        wire = window.Wire(Deaf()); wire.PATIENCE = .2
        async def emit(kind, data): await wire.send(kind, data)
        sess = types.SimpleNamespace(emit=emit, free=lambda: True, task=None, recording=False, voice=types.SimpleNamespace(output=True, quiet=False, playing=False, talked=-99))
        with patch.object(stage, 'session', lambda: sess), patch.object(stage.find('small_talk'), 'session', lambda: sess), patch.object(shows.director.Host, 'may', lambda self: True):
            self.queue.put_nowait(shows.chat('Maya, do you hear me?')); self.assertTrue(await self.until(lambda: self.lines), live_care.health.told())
            n = len(self.lines); await asyncio.sleep(1); self.queue.put_nowait(shows.gift()); self.assertTrue(await self.until(lambda: len(self.lines) > n))
            shows.director.host.flow.gap = .5; shows.director.host.flow.more = False
            self.assertTrue(await self.until(lambda: wire.deaf and len(self.lines) > n + 1, 30), (wire.deaf, self.lines))
for name in [n for n in dir(shows.Show) if n.startswith('test_')]: setattr(Live, name, None)
if __name__ == '__main__': unittest.main()
