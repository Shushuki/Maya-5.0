import asyncio
import json
from pathlib import Path
import sys
import unittest

import aiohttp
from aiohttp import web

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'Source/python'))
import perf_benchmark as b


class Trial(unittest.IsolatedAsyncioTestCase):
    async def test_offline_trial(self):
        models=[]
        contexts=[]
        async def serve(req):
            if req.path=='/api/tags':
                return web.json_response(dict(models=[dict(name=n) for n in ('fixture','embed','picture','remote')]))
            if req.path=='/api/ps':
                return web.json_response(dict(models=models))
            data=await req.json()
            if req.path=='/api/show':
                return web.json_response(dict(capabilities=['vision' if data['model']=='picture' else 'completion'],
                                              remote_host=data['model']=='remote'))
            contexts.append(data['options']['num_ctx'])
            if req.path=='/api/generate':
                if data['keep_alive']:
                    models.append(dict(name=data['model'],size_vram=2**30))
                else:
                    asyncio.get_running_loop().call_later(.1,models.clear)
                return web.json_response(dict(done=True))
            return web.Response(text=json.dumps(dict(message=dict(content='600 green Ben apples.'),done=True,
                                                      eval_count=4,eval_duration=1000000000))+'\n')
        app=web.Application()
        app.router.add_route('*','/{path:.*}',serve)
        runner=web.AppRunner(app)
        await runner.setup()
        self.addAsyncCleanup(runner.cleanup)
        await web.TCPSite(runner,'127.0.0.1',0).start()
        url='http://127.0.0.1:'+str(runner.addresses[0][1])
        async with aiohttp.ClientSession() as client:
            self.assertEqual(await b.candidates(client,url),['fixture'])
            result=await b.run_one(client,url,'fixture',9876,lambda:None)
            self.assertEqual((result['speed'],result['wrong'],result['vram']),(4,0,1))
            self.assertEqual(len(list(b.recommendations({'fixture':result}))),5)
            self.assertEqual(contexts,[9876]*9)
            self.assertFalse(models)
            models.append(dict(name='busy'))
            with self.assertRaises(RuntimeError):
                await b.run_one(client,url,'fixture',9876,lambda:None)
            self.assertEqual(len(contexts),9)

    async def test_guards_and_blind_vote(self):
        import types
        import tempfile
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'brain-test'
            config=types.SimpleNamespace(DATA=Path(tmp),URL='http://127.0.0.1:9')
            stage=types.SimpleNamespace(live=lambda:True)
            with patch.dict(sys.modules,dict(config=config,stage=stage)),patch.object(b,'selected',{'model_one'}),patch.object(b,'pair',None):
                with patch.object(b.subprocess,'Popen') as launch:
                    await b.act('run',None)
                    launch.assert_not_called()
                rows=[dict(answer='sample',case=title) for title,_,_ in b.CASES]
                trial=dict(rows=rows,first=.1,total=1,wrong=0,repetitions=0,load=1,unload=.1,
                           ram=8,vram=None,sentence=None,speed=None)
                b.save(root/'studio.json',dict(model_one=trial,model_two=trial))
                await b.act('blind',6)
                self.assertNotIn('model_one',str(b.cards()))
                await b.act('vote','A')
                data=b.read(root/'studio.json')
                self.assertEqual(sum(v.get('votes',{}).get('Humor',0) for v in data.values()),1)
        self.assertFalse(b.safe_url('https://example.com'))
