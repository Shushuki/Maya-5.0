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
        with patch.object(g, 'call', call), patch.object(g, 'here', lambda d: d == 'sha256:aa'), patch.object(g, 'direct', lambda: 'sha256:bb'), contextlib.redirect_stdout(out): g.main()
        return asked, out.getvalue()
    def test_the_whole_way(self):
        asked, told = self.run_it({'/api/tags': [dict(models=[dict(name='qwen3:14b')])], '/api/pull': [dict(total=7e9, completed=3.5e9, digest='sha256:aa'), dict(status='success')], '/api/show': [dict(template='T {{ .Think }}', parameters='stop                           "<|im_end|>"\nstop "<|im_start|>"\ntop_k 20\ntemperature 0.6')], '/api/create': [dict(status='success')], '/api/chat': [dict(message=dict(content='{"line": "Hello there, nice human friend."}'))]})
        made = dict(asked)['/api/create']; self.assertEqual((list(made['files'].values())[0], made['template'], made['parameters']), ('sha256:aa', 'T {{ .Think }}', dict(stop=['<|im_end|>', '<|im_start|>'], top_k=20, temperature=.6)))
        self.assertIn('Hello there', told); self.assertIn('Switch brain to maya-brain:14b', told); self.assertEqual(asked[-1][1]['keep_alive'], 0)
    def test_when_it_does_not_work(self):
        self.assertIn('Ollama does not answer', self.run_it({'/api/tags': OSError('x')})[1]); self.assertIn('did not work', self.run_it({'/api/tags': [dict(models=[])], '/api/create': RuntimeError('bad')})[1])
    def test_the_small_file_fails_as_on_robins_pc(self):
        def rows():
            yield dict(total=7e9, completed=7e9, digest='sha256:aa'); raise RuntimeError('http: no Location header in response')
        with patch.object(g, 'call', lambda *a: rows()), patch.object(g, 'here', lambda d: True), patch.object(g, 'direct', lambda: 'never'), contextlib.redirect_stdout(io.StringIO()): self.assertEqual(g.pull(), 'sha256:aa')
        with patch.object(g, 'call', lambda *a: rows()), patch.object(g, 'here', lambda d: False), patch.object(g, 'direct', lambda: 'direct'), contextlib.redirect_stdout(io.StringIO()): self.assertEqual(g.pull(), 'direct')
    def test_direct_goes_on_and_gives_it_to_ollama(self):
        import hashlib, threading
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        data = bytes(range(256)) * 9000; want = 'sha256:' + hashlib.sha256(data).hexdigest(); blobs = {}
        class H(BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_HEAD(self): self.send_response(200 if self.path.rsplit('/', 1)[-1] in blobs else 404); self.end_headers()
            def do_GET(self):
                start = int(self.headers['Range'][6:-1])
                if start >= len(data): self.send_response(416); self.end_headers(); return
                self.send_response(206); self.send_header('Content-Length', str(len(data) - start)); self.end_headers(); self.wfile.write(data[start:])
            def do_POST(self): blobs[self.path.rsplit('/', 1)[-1]] = self.rfile.read(int(self.headers['Content-Length'])); self.send_response(201); self.end_headers()
        server = ThreadingHTTPServer(('127.0.0.1', 0), H)
        threading.Thread(target=server.serve_forever, daemon=True).start(); base = f'http://127.0.0.1:{server.server_port}'
        try:
            for had in (0, 1000, len(data)):
                blobs.clear()
                with tempfile.TemporaryDirectory() as folder, patch.object(g, 'DATA', Path(folder)), patch.object(g, 'URL', base), patch.object(g, 'FILE', base + '/file'), contextlib.redirect_stdout(io.StringIO()):
                    (Path(folder) / 'workspace').mkdir(); part = Path(folder) / 'workspace' / 'small-brain.part'; part.write_bytes(data[:had])
                    self.assertEqual(g.direct(), want); self.assertEqual(blobs[want], data); self.assertFalse(part.exists())
        finally: server.shutdown(); server.server_close()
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
