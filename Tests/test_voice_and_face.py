"""The mood has to be heard, and the mouth has to move in every model."""
import json, sys, time, unittest
from unittest.mock import patch
import numpy as np
import conftest
import stage
body = sys.modules.get('jarvis_plugin_maya_vtuber') or __import__('test_tiktok_show').body
import importlib.util
from pathlib import Path
spec = importlib.util.spec_from_file_location('kokoro_for_test', Path(stage.__file__).resolve().parents[1] / 'plugins' / 'kokoro_voice.py')
kv = importlib.util.module_from_spec(spec); spec.loader.exec_module(kv)

class Kokoro:
    def __init__(self): self.calls = []
    def get_voices(self): return ['zf_xiaobei', 'jf_alpha']
    def get_voice_style(self, name): return np.ones(4)
    def create(self, text, voice, speed, lang):
        self.calls.append((text, round(speed, 3))); return np.sin(np.arange(int(24000 * .05 * len(text.split()) / speed)) / 9).astype('float32'), 24000

class Voice(unittest.TestCase):
    LINE = 'I planned the whole evening for you. You brought a spoon.'
    def made(self, feel):
        fake = Kokoro()
        with patch.object(kv, '_get_kokoro', lambda: fake): out = kv._make(self.LINE, '~' + feel if feel else '')
        return out[0], fake.calls
    def test_every_mood_sounds_different(self):
        plain, calls = self.made(''); self.assertEqual(calls, [(self.LINE, calls[0][1])])
        seen = {len(plain)}
        for feel in kv.FEEL:
            samples, _ = self.made(feel); self.assertNotIn(len(samples), seen, feel); seen.add(len(samples))
        self.assertLess(np.abs(self.made('sad')[0]).max(), np.abs(plain).max()); self.assertLess(len(self.made('shocked')[0]), len(plain)); self.assertGreater(len(self.made('sad')[0]), len(plain))
    def test_a_breath_before_the_punchline(self):
        samples, calls = self.made('smug'); self.assertEqual([c[0] for c in calls], ['I planned the whole evening for you.', 'You brought a spoon.'])
        quiet = np.abs(samples[:-4900]) < 1e-4; run = best = 0
        for q in quiet: run = run + 1 if q else 0; best = max(best, run)
        self.assertGreater(best / 24000, .2)
    def test_the_same_voice(self):
        self.assertEqual(kv.VOICE, (("zf_xiaobei", 0.6), ("jf_alpha", 0.4))); self.assertEqual(kv.PITCH, 1.5); self.assertTrue(all(.8 <= f[0] <= 1.15 and abs(f[1]) <= 1.2 for f in kv.FEEL.values()))
    def test_a_laugh_is_a_sound_and_no_word(self):
        fake = Kokoro(); kv._HA.clear()
        with patch.object(kv, '_get_kokoro', lambda: fake), patch.object(kv, '_LAST_LAUGH_TS', 0.):
            short = kv._make('You lost.', '~laughing')[0]; kv._LAST_LAUGH_TS = 0.; long = kv._make('<laugh> You lost.', '~laughing')[0]
            again = kv._make('<laugh> You lost.', '~laughing')[0]; words = [c[0] for c in fake.calls]
        self.assertGreater(len(long) - len(short), 24000 * .35); self.assertAlmostEqual(len(again), len(short), delta=9); self.assertEqual(words.count('Hah!'), 1); self.assertFalse([w for w in words if 'Ha-ha' in w])
        self.assertLessEqual(np.abs(long).max(), .86); self.assertTrue(np.isfinite(long).all())
    def test_robin_chooses_how_much(self):
        import json as j, places
        file = places.STATE / 'voice_feel.json'; places.STATE.mkdir(parents=True, exist_ok=True)
        try:
            file.write_text(j.dumps(dict(strength=0))); kv._strength.at = None; self.assertEqual(kv._felt('sad')[:3], (1, 0, 1)); flat = len(self.made('sad')[0])
            import os; file.write_text(j.dumps(dict(strength=1.5))); os.utime(file, (1, 1)); self.assertLess(kv._felt('sad')[0], .8); self.assertGreater(len(self.made('sad')[0]), flat)
            file.write_text('broken'); os.utime(file, (2, 2)); kv._felt('sad')
        finally: file.unlink(); kv.STRENGTH = 1.
        import hear_moods; fake = Kokoro()
        with patch.object(kv, '_get_kokoro', lambda: fake):
            keep = kv._strength
            for feel, text in hear_moods.LINES: self.assertEqual(hear_moods.sound(kv, feel, text, 1.5)[:4], b'RIFF')
            kv._strength = keep; kv.STRENGTH = 1.
    def test_lumi_gets_sounds_but_not_all_the_time(self):
        import random, lumi_voice as lumi
        lumi._sounds.clear(); r = random.Random(1); out = [lumi.dress('He bought a boat. Now it owns him.', 'laughing', r) for _ in range(5)]
        self.assertTrue(any(s in out[0] for s in ('<laugh>', '<chuckle>'))); self.assertEqual(sum('<' in o for o in out), 1)
        lumi._sounds.clear(); self.assertTrue(lumi.dress('No way.', 'shocked', random.Random(3)).startswith(('<gasp>', '<surprised>'))); self.assertEqual(lumi.dress('<sigh> Fine.', 'smug'), '<sigh> Fine.')
        self.assertEqual(lumi.pieces('I planned the whole evening for you. You brought a spoon. <laugh>'), ['I planned the whole evening for you.', 'You brought a spoon. <laugh>'])
        self.assertEqual(lumi.tagged('<sarcastic> Great plan.')[0], '[sarcastic] Great plan.'); self.assertEqual(lumi.dress('Hello.', 'nonsense'), 'Hello.')
    def test_the_mood_fits_the_line(self):
        import random, maya_dialogue as d
        r = random.Random(1); self.assertEqual(d.feel('You did it! Forty tries!', 'thinking', kind='win'), 'shocked'); self.assertEqual(d.feel('I am here.', 'happy', sad=True), 'sad'); self.assertEqual(d.feel('He bought a boat.', 'thinking', kind='joke'), 'laughing')
        got = [d.feel('Cats get praised for lying down.', 'thinking', 'tease', rng=r) for _ in range(200)]; self.assertLess(got.count('thinking'), 30); self.assertGreater(got.count('smug'), 100)
    def test_an_unknown_mood_is_the_plain_voice(self):
        self.assertEqual(kv._key('x', '~nonsense')[1], '~nonsense'); self.assertEqual(len(self.made('nonsense')[0]), len(self.made('')[0]))

class Face(unittest.TestCase):
    def test_only_what_the_model_knows(self):
        rows = [dict(id='MouthOpen', value=.8), dict(id='FaceAngry', value=0)]
        self.assertEqual(body._fitting(rows, {'MouthOpen', 'VoiceVolumePlusMouthOpen'}), [dict(id='MouthOpen', value=.8), dict(id='VoiceVolumePlusMouthOpen', value=.8)])
        self.assertEqual(body._fitting(rows, set()), rows)
    def test_she_blinks_like_somebody_alive_and_changes_softly(self):
        face, t, shut, n = body._Face(), time.monotonic(), [], 0
        for n in range(3000):
            if not face.eyes(t + n / 30): shut.append(n)
        gaps = [b - a for a, b in zip(shut, shut[1:]) if b - a > 5]; self.assertGreater(len(set(gaps)), 8); self.assertLess(len(shut) / 3000, .09)
        face.glide(dict(EyeOpen=1.05, MouthSmile=1.), .03); one = face.glide(dict(EyeOpen=.25, MouthSmile=0.), .03)
        self.assertTrue(.7 < one['EyeOpen'] < 1.05)
        for _ in range(60): one = face.glide(dict(EyeOpen=.25, MouthSmile=0.), .03)
        self.assertAlmostEqual(one['EyeOpen'], .25, 1)

class Loop(unittest.IsolatedAsyncioTestCase):
    async def test_an_unknown_name_is_left_out_and_the_mouth_still_moves(self):
        import asyncio, types
        sent = []
        class Ws:
            async def __aenter__(self): return self
            async def __aexit__(self, *a): pass
            async def send(self, text): self.last = json.loads(text)
            async def recv(self):
                kind = self.last['messageType']
                if kind == 'InputParameterListRequest': return json.dumps(dict(messageType='APIError', data={}))
                ids = [p['id'] for p in self.last['data']['parameterValues']]
                if 'FaceAngry' in ids: return json.dumps(dict(messageType='APIError', data=dict(errorID=453, message='Parameter FaceAngry not found')))
                sent.append({p['id']: p['value'] for p in self.last['data']['parameterValues']}); return json.dumps(dict(messageType='InjectParameterDataResponse', data={}))
        async def yes(*a): return True
        with patch.dict(sys.modules, websockets=types.SimpleNamespace(connect=lambda *a, **k: Ws())), patch.object(body, '_wait_port', yes), patch.object(body, '_vts_auth', yes), patch.object(stage, 'mouth', lambda now=None: .7), patch.object(stage, 'problem', lambda *a: None):
            job = asyncio.ensure_future(body._animator_loop()); await asyncio.sleep(.4); job.cancel()
        self.assertTrue(sent); self.assertEqual(sent[-1]['MouthOpen'], .7); self.assertNotIn('FaceAngry', sent[-1]); self.assertIn('FaceAngry', body._VTS['error'])
if __name__ == '__main__': unittest.main()
