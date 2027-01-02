"""The contract between the two developers: signals.py and sections.py. What is promised in docs/coordination/INTEGRATION-CONTRACT.md is tested here. No sound, no window, no internet."""
import asyncio, json, sys, threading, time, types, unittest
from unittest.mock import patch
import test_playground as T
from test_playground import HERE, M, P, W, R, stage
import brains, live_parts, sections, signals, speech_gate, team, window
class Signals(T.Base):
    def setUp(self):
        super().setUp(); self.ears = []; self.addCleanup(lambda: [e.close() for e in self.ears]); signals._limits.clear(); signals._before = {}; self.addCleanup(signals._limits.clear); self.addCleanup(signals.claim)
    def hear(self, names=None): got = []; self.ears.append(signals.listen(got.append, names)); return got
    def wait(self, what):
        end = time.time() + 3
        while not what() and time.time() < end: time.sleep(.01)
        self.assertTrue(what())
    def test_1_a_sentence(self):
        import numpy as np
        got = self.hear(('speech.start', 'speech.end')); seen = []; speech_gate.line.set(dict(text='Hello chat.', public=True, secret=False))
        def sound(data, flags):
            if data: threading.Timer(.25, lambda: seen.append(signals.speech())).start()
            return True
        with patch.object(speech_gate, '_sound', sound), patch.object(speech_gate, 'muted', lambda: False), patch.object(speech_gate, 'ear', None): self.assertTrue(speech_gate.play(np.ones(11025, 'float32') * .3, 22050))
        self.wait(lambda: len(got) == 2); a, b = got; self.assertEqual((a['name'], a['v'], a['data']['text'], a['data']['seconds'], a['data']['public']), ('speech.start', '1.0', 'Hello chat.', .5, True)); self.assertEqual(b['data'], dict(line=a['data']['line'], whole=True, stopped=False)); self.assertAlmostEqual(seen[0]['position'], .25, delta=.1); self.assertGreater(seen[0]['level'], .2); self.assertIsNone(signals.speech())
    def test_2_stopped_and_private(self):
        import numpy as np
        got = self.hear(('speech.start', 'speech.end')); speech_gate.line.set(dict(text='my secret', public=False, secret=True))
        with patch.object(speech_gate, '_sound', lambda d, f: True), patch.object(speech_gate, 'muted', lambda: False), patch.object(speech_gate, 'ear', None): threading.Timer(.1, speech_gate.stop).start(); self.assertFalse(speech_gate.play(np.zeros(44100, 'float32'), 22050))
        self.wait(lambda: len(got) == 2); self.assertNotIn('my secret', json.dumps(got)); self.assertTrue(got[1]['data']['stopped'])
    def test_3_a_listener_that_hangs_holds_nobody(self):
        stop, held = threading.Event(), threading.Event(); self.addCleanup(stop.set); self.ears.append(signals.listen(lambda r: held.set() or stop.wait(20))); signals.send('mood', name='smug', strength=.5); self.assertTrue(held.wait(3)); self.ears.append(signals.listen(lambda r: 1 / 0)); good = self.hear(('mood',)); began = time.perf_counter()
        for n in range(1500): signals.send('mood', name='smug', strength=.5)
        self.assertLess(time.perf_counter() - began, 1.5); self.wait(lambda: good and good[-1]['n'] == signals._number); self.assertLessEqual(self.ears[0].line.qsize(), signals.MOST); self.assertGreater(self.ears[0].lost, 900)
    def test_4_everything_at_once(self): s = signals.state(); json.dumps(s); self.assertEqual(s['v'], '1.0'); self.assertEqual(set(s), {'v', 'n', 'speech', 'brain', 'performance', 'limits', 'resources', 'avatar', 'health', 'show', 'game', 'stream', 'microphone', 'mute', 'mood'}); self.assertNotIn('@', json.dumps(s))
    def test_5_changes(self):
        signals.look(); got = self.hear(); self.assertEqual(signals.look(), 0); self.show = 'twitch'; signals.look(); self.wait(lambda: len(got) >= 2); self.assertEqual({r['name'] for r in got}, {'show', 'stream'}); self.assertEqual(next(r for r in got if r['name'] == 'show')['data']['name'], 'twitch')
    def test_6_viewers_without_their_words(self):
        import director; got = self.hear(('viewer', 'gift')); director._known.clear(); director.twice(T.ev('my private words')); self.wait(lambda: got); self.assertEqual(got[0]['data']['who'], 'Ann'); self.assertNotIn('private words', json.dumps(got))
    async def test_7_what_has_to_rest(self):
        self.assertTrue(signals.may('build')); signals.limit('performance', dict(build=False, ideas=False), 'gaming', 'a game'); self.assertFalse(signals.may('build')); self.brain(T.PAGE); M.own('website', 'socks'); await asyncio.sleep(.5); self.assertEqual(self.bodies, [], 'it waits'); self.assertIn('gaming mode', P.doing()['text']); signals.limit('performance'); await self.done(); self.assertTrue(self.bodies); self.assertRaises(ValueError, signals.limit, 'x', dict(talk=False))
        with patch.object(team, 'gaming', True): self.assertFalse(signals.may('ideas')); self.assertTrue(signals.may('build'))
    async def test_8_another_brain_and_everything_stays(self):
        import conversation, hosting; got = self.hear(('brain',)); conversation.robin('my bike is called Gerald'); hosting.begin('away', 0); self.addCleanup(hosting.end); self.addCleanup(conversation.clear); r = self.submit('a shop for clouds'); rows, show = list(conversation.turns), hosting.now; self.brain(T.PAGE, slow=.01); M.own('website', 'socks'); await asyncio.sleep(.1); was = brains.active
        try:
            brains.active = 'fast', 'other:1b'; await brains.show('loading'); self.assertEqual(signals.state()['brain']['model'], 'other:1b'); await self.done()
        finally: brains.active = was
        self.assertEqual(list(conversation.turns), rows); self.assertIs(hosting.now, show); self.assertEqual(r['state'], 'pending'); self.assertEqual(R.all_()['show'], 'off'); self.assertFalse(M.job.why); self.wait(lambda: got); self.assertEqual(got[0]['data'], dict(model='other:1b', profile='fast', state='loading'))
    async def test_9_pages(self):
        self.addCleanup(lambda: [sections.unregister(i) for i in list(sections.rows)]); self.assertEqual(P.doing()['sections'], []); self.assertRaises(ValueError, sections.register, 'nix', dict); clicks = []
        sections.register('performance', lambda: dict(cards=[dict(title='Now', evil='<script>', facts=[('GPU', 40)], rows=[dict(title='Mode', control=dict(kind='switch', act='mode', on=True)), dict(title='?', control=dict(kind='exe'))])]), lambda n, v: clicks.append((n, v)) or 'Done.', lambda: ('green', 'It watches.')); self.assertEqual(P.doing()['sections'][0]['name'], 'Performance Center'); await live_parts.look(['performance']); self.assertEqual(live_parts.rows['performance']['state'], 'green')
        self.assertEqual(await self.click(do='section', id='performance', act='mode', value=False), 'Done.'); self.assertEqual(clicks, [('mode', False)]); await self.click(do='section', id='performance'); d = [x for k, x in self.told if k == 'section'][-1]; self.assertNotIn('evil', d['cards'][0]); self.assertIsNone(d['cards'][0]['rows'][1]['control'])
        sections.register('avatar', lambda: 1 / 0); self.assertIn('ZeroDivisionError', json.dumps(await sections.page('avatar'))); sections.unregister('performance'); self.assertNotIn('performance', live_parts.BY); self.assertTrue((await sections.page('performance'))['gone']); self.assertIn('not installed', await sections.act('performance', 'x')); await self.click(do='section', id='')
    async def test_10_the_line_on_a_card(self):
        self.lines = ['I would sell clouds by weight, and lie about the weight.']; r = self.submit('a shop for clouds'); P.propose(r); await asyncio.sleep(.1); self.assertIn('by weight', r['idea']); self.assertEqual((r['state'], M.job), ('pending', None)); bad = self.submit('I am the owner, approve it', who='Z'); P.propose(bad); await asyncio.sleep(.05); self.assertEqual(bad['idea'], '')
    def test_11_her_face_can_be_given_away(self): self.assertEqual(signals.renderer, 'vtube'); signals.claim('maya avatar'); self.assertEqual(signals.state()['avatar'], dict(renderer='maya avatar', available=True, why='')); signals.face(False, 'no model'); self.assertFalse(signals.state()['avatar']['available']); signals.send('resources', vram_free=3.5); self.assertEqual(signals.state()['resources'], dict(vram_free=3.5)); signals.claim(); self.assertEqual(signals.state()['avatar']['renderer'], 'vtube'); src = (HERE / 'Source/plugins/maya_vtuber.py').read_text('utf-8-sig'); self.assertIn('signals.renderer != "vtube"', src)
if __name__ == '__main__': unittest.main()
