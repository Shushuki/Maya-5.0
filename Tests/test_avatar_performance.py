"""Offline only. No desktop, assets, model server or account required."""
import asyncio
import importlib
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

import aiohttp
from aiohttp import web


class Extension(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.data = Path(self.folder.name)
        self.stage = types.SimpleNamespace(live=lambda:False,busy=lambda:'',asking=0,CONTEXT=7321)
        stubs = dict(stage=self.stage, team=types.SimpleNamespace(gaming=False,game=None),
            config=types.SimpleNamespace(DATA=self.data,MODEL='base',VISION='image',URL='',
                env=lambda k,d='':'small' if k=='OLLAMA_FAST_MODEL' else d),
            activity=types.SimpleNamespace(event=lambda *args:None))
        self.enterContext(patch.dict(sys.modules,stubs))
        self.enterContext(patch.object(sys,'path',[str(Path(__file__).resolve().parents[1]/'Source/python')]+sys.path))
        for name in ['signals','sections','brains','avatar_output','perf_center']:
            sys.modules.pop(name,None)
            setattr(self,name,importlib.import_module(name))

    async def test_private_pages(self):
        self.perf_center.register()
        self.sections.register('avatar',self.avatar_output.output.page)
        self.assertEqual(len(self.sections.menu()),5)
        with patch.object(self.brains,'installed',return_value=[]):
            for key in self.sections.PLACES:
                page=await self.sections.page(key)
                self.assertTrue(page['cards'])
                self.assertNotIn('fault',page['cards'][0]['title'])

    async def test_pressure_and_recovery(self):
        p=self.perf_center
        with patch.object(p,'time',types.SimpleNamespace(monotonic=iter(range(20)).__next__)):
            for _ in range(3):
                p.tick(dict(vram=15,vram_total=16))
            self.assertTrue(p.pressure)
            for _ in range(8):
                p.tick(dict(gpu=10))
            self.assertFalse(p.pressure)
            self.assertIsNone(p.job)

    async def test_limits(self):
        p=self.perf_center
        await p.act('mode','heavy')
        self.assertFalse(self.signals.may('learning'))
        self.assertFalse(self.signals.may('build'))
        self.signals.limit('someone',dict(ideas=False))
        await p.act('mode','maximum')
        self.assertTrue(self.signals.may('build'))
        self.assertFalse(self.signals.may('ideas'))
        await p.act('mode','bad')
        self.assertEqual(p.current,'maximum')

    async def test_live_keeps_brain(self):
        self.stage.live=lambda:True
        self.perf_center.targets['gaming']='fast'
        self.perf_center.team.gaming=True
        self.perf_center.apply()
        self.assertIsNone(self.perf_center.job)
        self.assertIn('busy',await self.brains.for_game(False,'fast'))
        self.assertEqual(self.brains.model(),'base')

    async def test_missing_keeps_brain(self):
        with patch.object(self.brains,'installed',return_value=[]):
            await self.brains.for_game(True,'fast')
        self.assertEqual(self.brains.model(),'base')

    async def server(self, fail=False):
        calls=[]
        self.models=['base']
        async def handle(req):
            if req.path=='/api/tags':
                return web.json_response(dict(models=[dict(name='small',size=13000000000),dict(name='base')]))
            if req.path=='/api/ps':
                return web.json_response(dict(models=[dict(name=m,size_vram=0 if m=='memory' else 1000) for m in self.models]))
            body=await req.json()
            calls.append(body)
            if body['keep_alive']==0:
                self.models.remove(body['model'])
            elif fail and body['model']=='small':
                return web.json_response({},status=500)
            else:
                self.models.append(body['model'])
            return web.json_response(dict(done=True))
        app=web.Application()
        app.router.add_route('*','/{path:.*}',handle)
        runner=web.AppRunner(app)
        await runner.setup()
        self.addAsyncCleanup(runner.cleanup)
        await web.TCPSite(runner,'127.0.0.1',0).start()
        self.brains.URL='http://127.0.0.1:'+str(runner.addresses[0][1])
        return calls

    def switcher(self):
        original = self.brains.swap
        modules = dict(places={}, agent=dict(direct=lambda t:None), armory=dict(INSIDE=set()),
            eyes={}, phrases={}, registry=dict(tools={},jarvis_tool=lambda *a:lambda f:f,
            schema=lambda *a,**k:{}), studio_setup=dict(put=None),jarvis_plugin_brain_tools={})
        for name, values in modules.items():
            sys.modules[name]=types.SimpleNamespace(**values)
        sys.modules['team'].HIDDEN=()
        sys.modules['config'].BASE=sys.modules['config'].PLUGINS=self.data
        key='jarvis_plugin_brain_switcher'
        path=Path(__file__).resolve().parents[1]/'Source/plugins/brain_switcher.py'
        spec=importlib.util.spec_from_file_location(key,path)
        plugin=sys.modules[key]=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(plugin)
        self.assertIs(original,self.brains.swap)
        return plugin

    async def test_picture_and_embeddings(self):
        calls=await self.server()
        self.models.extend(['image','memory'])
        await self.brains.for_game(True,'fast')
        self.assertEqual(self.models,['memory','small'])
        self.assertEqual([r['model'] for r in calls],['image','base','small'])

    async def test_refused_spoken_change(self):
        calls=await self.server()
        plugin=self.switcher()
        self.stage.live=lambda:True
        with patch.object(plugin,'save') as save:
            result=await plugin.switch_brain('fast',True)
            self.assertIn('kept',result)
            save.assert_not_called()
        self.assertFalse(calls)

    async def test_spoken_rollback(self):
        await self.server(True)
        plugin=self.switcher()
        self.stage.busy=lambda asked=False:'' if asked else 'busy'
        with patch.object(plugin,'save') as save:
            result=await plugin.switch_brain('fast',True)
            self.assertIn('Restored',result)
            save.assert_not_called()
        self.assertEqual(self.models,['base'])
        self.assertEqual(self.brains.model(),'base')

    async def test_warm_layers(self):
        calls=await self.server()
        plugin=self.switcher()
        result=await plugin.switch_brain('fast')
        self.assertIsInstance(result,self.brains.Confirmed)
        self.assertEqual(calls[-1]['options']['num_gpu'],plugin.fit(dict(model='base'))['options']['num_gpu'])
        self.assertEqual(calls[-1]['options']['num_ctx'],self.stage.CONTEXT)

    async def test_profile_restart_and_live_wait(self):
        calls=await self.server()
        p=self.perf_center
        await p.act('gaming','fast')
        await p.act('maximum','standard')
        self.assertEqual(p.read_profiles(),dict(gaming='fast',maximum='standard',heavy=''))
        self.assertFalse(calls)
        self.stage.live=lambda:True
        p.team.gaming=True
        p.apply()
        self.assertIn('Live show',p.notice)
        self.assertFalse(calls)
        self.stage.live=lambda:False
        p.apply()
        await p.job
        self.assertEqual(self.models,['small'])
        p.team.gaming=False
        self.stage.live=lambda:True
        p.apply()
        self.assertEqual(self.models,['small'])
        self.stage.live=lambda:False
        p.apply()
        await p.job
        self.assertEqual(self.models,['base'])

    async def test_previous_and_manual(self):
        await self.server()
        p=self.perf_center
        await p.act('gaming','fast')
        for manual in [False,True]:
            p.team.gaming=True
            p.apply()
            await p.job
            self.assertEqual(self.models,['small'])
            if manual:
                await self.brains.switch('fast')
            p.team.gaming=False
            p.apply()
            await p.job
            self.assertEqual(self.models,['small' if manual else 'base'])

    async def test_unconfigured_and_corrupt(self):
        p=self.perf_center
        p.team.gaming=True
        p.apply()
        self.assertIsNone(p.job)
        p.save_profiles(dict(gaming='not-installed'))
        self.assertFalse(any(p.read_profiles().values()))
        p.profile_file().write_text('{')
        self.assertFalse(any(p.read_profiles().values()))

    async def test_order_and_context(self):
        calls=await self.server()
        await self.brains.for_game(True,'fast')
        self.assertEqual(self.models,['small'])
        self.assertEqual(self.brains.model(),'small')
        self.assertEqual([c['model'] for c in calls],['base','small'])
        self.assertEqual([c['options']['num_ctx'] for c in calls],[7321,7321])

    async def test_foreign_model(self):
        calls=await self.server()
        self.models.append('other')
        await self.brains.for_game(True,'fast')
        self.assertFalse(calls)

    async def test_failed_warm_restores(self):
        await self.server(True)
        await self.brains.for_game(True,'fast')
        self.assertEqual(self.models,['base'])
        self.assertEqual(self.brains.model(),'base')

    async def test_mouth(self):
        pose=self.avatar_output.Pose()
        sample=dict(line=1,public=True,level=.7,text='private')
        with patch.object(self.signals,'speech',lambda:sample):
            self.assertEqual(pose.frame(1,100)['mouth'],0)
            self.assertEqual(pose.frame(1.12,100)['mouth'],.7)
            sample['public']=False
            self.assertEqual(pose.frame(1.15,0)['mouth'],0)
            sample['public']=True
            pose.event(dict(n=2,name='emergency',data={}))
            self.assertTrue(pose.frame(1.2,0)['rest'])
            pose.event(dict(n=1,name='mute',data=dict(on=False)))
            self.assertTrue(pose.frame(1.3,0)['rest'])

    async def test_fallback_and_protocol(self):
        for name in ('closed.png','open.png'):
            (self.data/name).touch()
        out=self.avatar_output.Output()
        self.addAsyncCleanup(out.stop)
        url=(await out.start(self.data)).split('?')[0]
        with patch.object(self.signals,'state',return_value=dict(n=0)):
            async with aiohttp.ClientSession() as client:
                with self.assertRaises(aiohttp.WSServerHandshakeError):
                    await client.ws_connect(url+'pose',origin='http://other')
                async with client.ws_connect(url+'pose',origin='http://'+out.host) as ws:
                    self.assertEqual(set(await ws.receive_json()),{'rest','move','mouth','face','key'})
                    self.assertEqual(self.signals.renderer,'vtube')
                    await ws.send_str('drawn')
                    await ws.receive_json()
                    self.assertEqual(self.signals.renderer,'maya avatar')
                    await ws.send_str('invalid')
                    await ws.receive()
                self.assertEqual(self.signals.renderer,'vtube')

if __name__=='__main__':
    unittest.main()
