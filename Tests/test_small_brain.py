"""The small copy of her brain and the voice that comes back. A pretend Ollama, no download."""
import asyncio, io, json, sys, tempfile, unittest, contextlib
from pathlib import Path
from unittest.mock import patch
import conftest
import test_tiktok_show
import get_brain as g, lumi_voice, stage
class Brain(unittest.TestCase):
    def run_it(self, answers):
        asked = []
        def call(path, body=None, limit=0):
            asked.append((path, body)); got = answers.get(path, [{}])
            if isinstance(got, Exception): raise got
            yield from got
        out = io.StringIO()
        with patch.object(g, 'call', call), contextlib.redirect_stdout(out): g.main()
        return asked, out.getvalue()
    def test_the_whole_way(self):
        asked, told = self.run_it({'/api/tags': [dict(models=[dict(name='qwen3:14b')])], '/api/pull': [dict(total=7e9, completed=3.5e9), dict(status='success')], '/api/show': [dict(template='T {{ .Think }}', parameters='stop                           "<|im_end|>"\nstop "<|im_start|>"\ntop_k 20\ntemperature 0.6')], '/api/create': [dict(status='success')], '/api/chat': [dict(message=dict(content='{"line": "Hello there, nice human friend."}'))]})
        made = dict(asked)['/api/create']; self.assertEqual((made['from'], made['template'], made['parameters']), (g.SOURCE, 'T {{ .Think }}', dict(stop=['<|im_end|>', '<|im_start|>'], top_k=20, temperature=.6)))
        self.assertIn('Hello there', told); self.assertIn('Switch brain to maya-brain:14b', told); self.assertEqual(asked[-1][1]['keep_alive'], 0)
    def test_when_it_does_not_work(self):
        self.assertIn('Ollama does not answer', self.run_it({'/api/tags': OSError('x')})[1]); self.assertIn('did not work', self.run_it({'/api/tags': [dict(models=[])], '/api/pull': RuntimeError('no such file')})[1])
class Voice(unittest.IsolatedAsyncioTestCase):
    async def test_the_choice_is_remembered_and_the_brain_goes_first(self):
        import importlib.util
        for name in ('phone', 'team', 'armory', 'agent', 'phrases'): __import__(name)
        spec = importlib.util.spec_from_file_location('lumi_for_test', Path(stage.__file__).resolve().parents[1] / 'plugins' / 'lumi_switch.py'); lumi = importlib.util.module_from_spec(spec); spec.loader.exec_module(lumi)
        order = []
        class Client:
            def __init__(self, *a, **k): pass
            async def __aenter__(self): return self
            async def __aexit__(self, *a): pass
            def post(self, url, json=None): order.append(('brain', json['model'])); return self
            async def read(self): return b''
        with tempfile.TemporaryDirectory() as folder, patch.object(lumi, 'CHOICE', Path(folder) / 'v.json'), patch.object(lumi.aiohttp, 'ClientSession', Client), patch.object(lumi_voice, 'begin', lambda: order.append(('voice', '')) or ''), patch.object(lumi, 'aloud', lambda t: order.append(('said', t))):
            lumi.opened(); self.assertIsNone(lumi._back)
            await lumi.switch_voice('lumi'); self.assertEqual(lumi.chosen(), 'lumi'); order.clear()
            lumi.opened(); await lumi._back; self.assertEqual([o[0] for o in order], ['brain', 'voice']); self.assertFalse(lumi_voice.hello)
            first = lumi._back; lumi.opened(); self.assertIs(lumi._back, first)
            with patch.object(lumi_voice, 'begin', lambda: 'Only 2 GB'): lumi._back = None; lumi.opened(); await lumi._back; self.assertEqual(order[-1], ('said', 'Only 2 GB'))
            await lumi.switch_voice('normal'); lumi._back = None; lumi.opened(); self.assertIsNone(lumi._back)
if __name__ == '__main__': unittest.main()
