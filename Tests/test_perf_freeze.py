"""Offline regression probes for the 7.2 QA branch."""
import asyncio
from pathlib import Path
import socket
import sys
import unittest
from unittest.mock import patch

import aiohttp
from Tests import test_avatar_performance as fixtures

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'Source/python'),str(ROOT/'Source/avatar')]
import perf_benchmark as bench
import perf_simulator as sim
import recovery


class Freeze(unittest.IsolatedAsyncioTestCase):
    setUp=fixtures.Extension.setUp
    server=fixtures.Extension.server

    async def test_late_live_transition(self):
        calls=await self.server()
        self.stage.live=lambda:bool(calls)
        result=await self.brains.for_game(True,'fast')
        self.assertNotIsInstance(result,self.brains.Confirmed)
        self.assertEqual(len(calls),1)
        self.assertEqual(self.brains.model(),'base')

    async def test_corrupt_trial_file_stops_run(self):
        file=self.data/'brain-test/studio.json'
        file.parent.mkdir()
        file.write_text('{"incomplete":')
        with patch.object(bench,'selected',{'new'}),patch.object(bench.subprocess,'Popen') as launch,patch.object(
                sys.modules['config'],'URL','http://127.0.0.1:9'),patch.object(sys.modules['config'],'PORT',8766,create=True):
            result=await bench.act('run',None)
            launch.assert_not_called()
            self.assertIn('unreadable',result.lower())
            self.assertEqual(file.read_text(),'{"incomplete":')

    async def test_cancel_before_simulator_started(self):
        with patch.object(sim,'job',None),patch.object(sim,'status','ready'):
            await sim.act('sim.run',1)
            result=await sim.act('sim.cancel',None)
            self.assertTrue(sim.job.done())
            self.assertIn('cancel',result.lower())

    async def test_stop_while_waiting_for_ack(self):
        a=self.avatar_output
        for name in ['open.png','closed.png']:
            (self.data/name).touch()
        out=a.Output()
        self.addAsyncCleanup(out.stop)
        async with aiohttp.ClientSession() as client:
            for _ in range(12):
                url=(await out.start(self.data)).split('?')[0]
                async with client.ws_connect(url+'pose',origin='http://'+out.host) as ws:
                    await ws.receive_json()
                    await ws.send_str('drawn')
                    await ws.receive_json()
                    await asyncio.wait_for(out.stop(),3)
                self.assertFalse(a.DRAWING or self.signals._ears or out.socket or out.runner)
                self.assertEqual(self.signals.renderer,'vtube')

    async def test_unavailable_port_cleanup(self):
        a=self.avatar_output
        for name in ('open.png','closed.png'):
            (self.data/'avatar').mkdir(exist_ok=True)
            (self.data/'avatar'/name).touch()
        out=a.Output()
        with socket.socket() as occupied:
            occupied.bind(('127.0.0.1',0))
            occupied.listen()
            with patch.object(a,'OBS_PORT',occupied.getsockname()[1]):
                await out.act('both',None)
        self.assertIsNone(out.runner)
        self.assertIsNone(out.secondary)
        self.assertIsNone(out.link())

    async def test_profile_changes_do_not_reenable_manual_override(self):
        await self.server()
        p=self.perf_center
        await p.act('gaming','fast')
        p.team.gaming=True
        p.apply()
        await p.job
        await self.brains.switch('standard')
        await p.act('title.fps','15')
        p.team.gaming=False
        p.apply()
        self.assertEqual(self.brains.model(),'base')
        self.assertIsNone(p.before)

    async def test_malformed_saved_results_do_not_break_page(self):
        file=self.data/'brain-test/studio.json'
        file.parent.mkdir()
        file.write_text('{"broken":42}')
        self.perf_center.register()
        page=await self.sections.page('benchmark')
        self.assertNotIn('fault',page['cards'][0]['title'])

    async def test_vanished_source_preserves_destination(self):
        dst=self.data/'local.py'
        dst.write_text('my copy')
        with self.assertRaises((ValueError,FileNotFoundError)):
            recovery.replace(self.data/'vanished.py',dst,recovery.digest(dst))
        self.assertEqual(dst.read_text(),'my copy')

    async def test_benchmark_guard_rechecked_after_residency(self):
        changed=False
        async def request(client,url,path,body=None):
            nonlocal changed
            if path=='ps':
                if changed:
                    return dict(models=[])
                changed=True
                return dict(models=[])
            raise AssertionError('Load requested after guard changed')
        def guard():
            if changed:
                raise RuntimeError('broadcast opened')
        with patch.object(bench,'request',request):
            with self.assertRaisesRegex(RuntimeError,'broadcast opened'):
                await bench.run_one(None,'','fixture',7321,guard)

    async def test_public_to_private_closes_immediately(self):
        p=self.avatar_output.Pose()
        row=dict(line=4,public=True,level=.9)
        with patch.object(self.signals,'speech',return_value=row):
            self.assertGreater(p.frame(1,0)['mouth'],0)
            row['public']=False
            self.assertEqual(p.frame(1.05,0)['mouth'],0)
            row['public']=True
            p.event(dict(n=1,name='mute',data=dict(on=True)))
            self.assertEqual(p.frame(1.1,0)['mouth'],0)

    async def test_broadcast_during_residency_check_blocks_prompt(self):
        calls=[]
        live=False
        async def request(client,url,path,body=None):
            nonlocal live
            calls.append(path)
            if path=='ps':
                if len(calls)==3:
                    live=True
                    return dict(models=[dict(name='fixture')])
                return dict(models=[])
            return {'done':True}
        def guard():
            if live:
                raise RuntimeError('live')
        with patch.object(bench,'request',request):
            with self.assertRaisesRegex(RuntimeError,'live'):
                await bench.run_one(None,'','fixture',7321,guard)
        self.assertEqual(calls,['ps','generate','ps','generate','ps'])

    async def test_no_phantom_queue_when_launch_fails(self):
        config=sys.modules['config']
        with patch.object(bench,'selected',{'local'}),patch.object(bench,'process',None),patch.object(
                bench.subprocess,'Popen',side_effect=OSError('unavailable')),patch.object(
                config,'URL','http://127.0.0.1:9'),patch.object(config,'PORT',8766,create=True):
            result=await bench.act('run',None)
            self.assertIn('failed',result.lower())
            self.assertNotIn('Queued',bench.read(self.data/'brain-test/status.json')['status'])

    async def test_active_simulator_cancel_reaps_child(self):
        spawned=[]
        create=asyncio.create_subprocess_exec
        async def capture(*args,**kwargs):
            child=await create(*args,**kwargs)
            spawned.append(child)
            return child
        with patch.object(sim,'job',None),patch.object(sim,'status','ready'),patch.object(
                asyncio,'create_subprocess_exec',capture):
            await sim.act('sim.run',1)
            async with asyncio.timeout(5):
                while not spawned:
                    await asyncio.sleep(.02)
            await sim.act('sim.cancel',None)
            self.assertIsNotNone(spawned[0].returncode)
            self.assertFalse((self.data/'diagnostics/simulation.json').exists())

    async def test_invalid_title_file_and_private_diagnostics(self):
        p=self.perf_center
        path=p.titles.path
        path.parent.mkdir(exist_ok=True,parents=True)
        path.write_text('{"Other game":{"brain":"uninstalled","fps":"0","work":"unrecognized"}}')
        self.assertEqual(p.perf_games.Profiles(path,self.brains.profiles()).saved['Other game'],{})
        for i in range(5000):
            p.history.add(dict(cpu=1,game='secret',speech='private',path='sensitive'),i)
        self.assertEqual(len(p.history.rows),3600)
        await p.diagnostic('diagnostics',None)
        report=(self.data/'diagnostics/session.json').read_text()
        for marker in ('secret','private','sensitive'):
            self.assertNotIn(marker,report)
