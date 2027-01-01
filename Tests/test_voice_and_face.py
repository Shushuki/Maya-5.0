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
        self.assertEqual(kv.VOICE, (("zf_xiaobei", 0.6), ("jf_alpha", 0.4))); self.assertEqual(kv.PITCH, 1.5); self.assertTrue(all(.85 <= f[0] <= 1.12 and abs(f[1]) <= .5 for f in kv.FEEL.values()))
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
