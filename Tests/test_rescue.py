"""Maya 5.0: a brain that never begins. Ollama is a small server of our own."""
import asyncio
import json
import unittest
from unittest.mock import patch
from aiohttp import web
import conftest
import agent
import stage
from Brain import rescue

class Stuck(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.there,self.gone,self.room = ['other:1','more:2'],[],asyncio.Event()
        async def ps(r): return web.json_response(dict(models=[dict(name=n) for n in self.there]))
        async def out(r):
            n = (await r.json())['model'];self.gone.append(n);self.there.remove(n)
            if not self.there: self.room.set()
            return web.json_response({})
        async def chat(r):
            body = await r.json()
            if not body.get('stream'):
                await self.room.wait();return web.json_response(dict(message=dict(content='Here.')))
            s = web.StreamResponse();await self.room.wait();await s.prepare(r)          # Ollama sends nothing at all before the first word
            for p in (dict(message=dict(content='Here.')),dict(done=True)): await s.write(json.dumps(p).encode()+b'\n')
            return s
        app = web.Application();app.router.add_get('/api/ps',ps);app.router.add_post('/api/generate',out);app.router.add_post('/api/chat',chat)
        self.runner = web.AppRunner(app,shutdown_timeout=.1);await self.runner.setup();site = web.TCPSite(self.runner,'127.0.0.1',0);await site.start();self.addAsyncCleanup(self.runner.cleanup)
        self.url = f'http://127.0.0.1:{site._server.sockets[0].getsockname()[1]}'
        self.enterContext(patch.multiple(rescue,WAIT=.2,last=-1e9,stuck=0));self.enterContext(patch.object(agent,'URL',self.url));self.enterContext(patch.object(stage,'URL',self.url))
    async def test_the_answer_still_comes(self):
        out = [m.get('content') async for m in agent.native(dict(model='mine',stream=True,messages=[]))]
        self.assertIn('Here.',out);self.assertEqual(self.gone,['other:1','more:2'])
    async def test_a_loaded_one_is_left_alone(self):
        self.there.append('mine:latest');self.assertFalse(await rescue.free(self.url,'mine'));self.assertEqual(self.gone,[])
    async def test_the_next_line_of_the_show(self):
        with patch.object(stage,'model',lambda:('mine',{})):
            with self.assertRaises(asyncio.TimeoutError): await stage.ask([],seconds=.3,go_on=lambda:True)
            self.assertEqual(rescue.stuck,1);self.assertEqual(await stage.ask([],seconds=3,go_on=lambda:True),'Here.');self.assertEqual(rescue.stuck,0)
    async def test_not_again_and_again(self):
        self.assertTrue(await rescue.free(self.url,'mine'));self.there.append('x:1');self.assertFalse(await rescue.free(self.url,'mine'))
if __name__=='__main__': unittest.main()
