"""The emergency stop, and lists that must not grow for ever. No sound, no brain, no OBS. python -m unittest test_emergency"""
import asyncio
import json
import sys
import threading
import time
import types
import unittest
from unittest.mock import AsyncMock,Mock,patch
import conftest
import test_stream_safety as safe
import delivery,emergency,main,solo_show,speech_gate,stage,twitch_chat
from test_stream_safety import P,body,games,show,small,suite,tube
engine_ = P('maya_engine')
health = P('seizure_tracker')

class Words(unittest.TestCase):
    def test_what_counts(self):
        for s in ('emergency stop','Emergency stop!','Maya, emergency stop.','hey maya emergency stop now','emergency, stop','panic stop','Emergency stop, emergency stop!','emergency stop the stream','EMERGENCY STOP your show please'):
            self.assertTrue(emergency.asked(s),s)
            self.assertEqual(main.sys.modules['agent'].direct(s),('emergency_stop',{}),s)
        for s in ('what is an emergency stop','the truck has an emergency stop button','stop','stop the show','emergency','this is an emergency','do not emergency stop',''):
            self.assertFalse(emergency.asked(s),s)
    def test_the_health_log_comes_first(self):
        for s in ('she has a seizure','seizure started','the attack is over','Attack is finished','emergency, she has a seizure','stop the seizure timer'):
            self.assertFalse(emergency.asked(s),s)
        self.assertIsNone(health.parse('emergency stop'))
        agent = sys.modules['agent']
        self.assertNotEqual((agent.direct('she has a seizure') or ('',))[0],'emergency_stop')

class Stop(safe.Show):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.addCleanup(stage.hush,0)
        class Loud:              # its quiet switch does not work, so only the emergency stop itself keeps her silent
            quiet = property(lambda me:False,lambda me,value:me.wanted.append(value))
            wanted,output,talked,playing,interrupt_speech = [],True,-99,False,staticmethod(speech_gate.stop)
        async def read(*a,**k): await asyncio.sleep(999)
        self.sess = self.page
        self.page.voice = Loud()
        for p in (patch.object(small,'rest',Mock()),patch.object(twitch_chat,'read',read)):
            p.start();self.addCleanup(p.stop)
    async def test_every_show_ends_without_a_goodbye(self):
        for name,begin in (('cohost',lambda:body.start_maya_vtuber('x')),('twitch',lambda:show.start_twitch_live('x')),('youtube',lambda:tube.start_youtube_live('abc'))):
            with self.subTest(name),patch.dict(sys.modules,{'pytchat':types.SimpleNamespace(create=Mock(side_effect=OSError))}),patch.object(solo_show,'tell',AsyncMock()) as tell:
                await begin()
                self.assertEqual(stage.showing(),name)
                await asyncio.sleep(.6)
                self.said.clear();self.sent.clear()
                epoch,began = speech_gate.epoch,time.monotonic()
                told = await emergency.stop()
                self.assertLess(time.monotonic()-began,3)
                self.assertGreater(speech_gate.epoch,epoch)
                self.assertEqual(stage.showing(),'')
                self.assertIn('is over',told);self.assertIn('did not touch the stream',told);self.assertIn('off the screen',told)
                await asyncio.sleep(1.2)
                self.assertEqual(self.said,[]);tell.assert_not_awaited()
                self.assertEqual(self.sess.voice.wanted[-1:],[True])
                # Only her texts, never the stream or a sound of OBS
                self.assertLessEqual({w for w,_ in self.sent},{'GetCurrentProgramScene','GetVideoSettings','GetSceneItemList','SetInputSettings','SetSceneItemTransform','SetSceneItemEnabled'})
                self.assertFalse(any(d.get('sceneItemEnabled') for w,d in self.sent if w=='SetSceneItemEnabled'))
                stage.hush(0)
    async def test_nothing_more_until_the_next_show(self):
        with patch.object(stage,'check',AsyncMock(return_value=True)):
            stage.hush()
            self.assertEqual(await stage.say('Hello chat.',own=True,asked=True),'stopped')
            suite.set_obs_overlay_state(['maya_subtitle_text'],{'maya_subtitle_text':'late'},object())
            await asyncio.sleep(.3)
            self.assertFalse([d for w,d in self.sent if 'late' in str(d)])
            self.real_kokoro('Hello.')
            self.assertEqual(self.said,[])
            self.assertEqual(stage.claim('twitch'),'')
            self.assertFalse(stage.hushed())
            stage.release('twitch')
    async def test_votes_trivia_and_topics(self):
        body._ACTIVE_POLL = dict(question='q',options=['a','b'],votes={},end_time=time.monotonic()+30)
        games._ACTIVE_GAME = dict(question='q',answer='a',aliases=['a'],end_time=time.monotonic()+30)
        await suite.toggle_topic_loop('start',30)
        task = suite._TOPIC_TASK
        with patch.object(suite,'_PINNED_BINGO',True):
            told = await emergency.stop()
            self.assertFalse(suite._PINNED_BINGO)
        await asyncio.sleep(0)
        self.assertIn('No show of mine',told)
        self.assertIsNone(body._ACTIVE_POLL);self.assertIsNone(games._ACTIVE_GAME);self.assertTrue(task.cancelled())
        self.assertEqual(self.shown(),[])
    async def test_obs_is_closed_or_hangs(self):
        with patch.object(suite,'_obs_connect',side_effect=ConnectionRefusedError):
            self.assertIn('could not reach OBS',await emergency.stop())
    async def test_a_show_that_hangs(self):
        async def deaf():
            while True:
                try: await asyncio.sleep(60)
                except asyncio.CancelledError: await asyncio.sleep(.5);return
        stage.claim('twitch');task = asyncio.create_task(deaf());await asyncio.sleep(0)
        stage.started('twitch',task,Mock(side_effect=RuntimeError))
        self.assertEqual(await stage.drop_show(3),'twitch');self.assertTrue(task.done())
    async def test_in_the_page(self):
        """In the middle of an action, with an old recording, with a question open: always."""
        s = main.Session.__new__(main.Session)
        s.emit,s.interrupt,s.meant = AsyncMock(),AsyncMock(),AsyncMock(return_value=False)
        s.voice = types.SimpleNamespace(stop=Mock(),quiet=False,unasked=None,input_version=9)
        s.gate = types.SimpleNamespace(pending=[1]);s.busy = True;s.command_lock = asyncio.Lock()
        await s.command_lock.acquire()
        with patch.object(emergency,'stop',AsyncMock(return_value='I am silent.')) as stop:
            await asyncio.wait_for(s.receive('speech',(3,'Emergency stop.')),2)
            await asyncio.wait_for(s.receive('question','emergency stop'),2)
            self.assertEqual(stop.await_count,2)
        s.voice.stop.assert_called();self.assertIn(('token','I am silent.'),[c.args for c in s.emit.await_args_list])

class Bounds(safe.Show):
    async def test_the_bingo_card_in_a_busy_chat(self):
        saves = Mock(side_effect=suite._save_bingo)
        with patch.object(suite,'_save_bingo',saves),patch.dict(suite._JOINED,clear=True),patch.object(suite,'_JOIN_SAVED',-1e9):
            for n in range(1500): await suite.viewership_bingo('join',f'viewer{n}')
            self.assertLess(saves.call_count,15)
            await suite.viewership_bingo('join','viewer7')
        self.assertLessEqual(len(json.loads(suite.BINGO_FILE.read_text('utf-8'))['players']),500)
    async def test_a_voice_that_hangs(self):
        gate = threading.Event();self.addCleanup(gate.set)
        kv = types.SimpleNamespace(prepare=lambda *a:None,sound=lambda s:gate.wait(5) and None)
        with patch.object(small,'her_voice',lambda:kv),patch.object(stage,'SOUND',.2),patch.object(stage,'gap',AsyncMock(return_value=True)),patch.object(stage,'bad',lambda t:''):
            self.assertEqual(await stage.say('Hello chat.',own=True),'late')

class Delivery(unittest.TestCase):
    def test_wrong_data_is_left_out(self):
        self.assertEqual(delivery.fit(None),{});self.assertEqual(delivery.fit('fast'),{})
        self.assertEqual(delivery.fit(dict(speed=9,energy='high',pause=float('nan'),intensity=True,emotion='murder',gesture='nod',reaction=['laugh'],text='say this')),dict(speed=1.2,gesture='nod'))
    def test_every_face(self):
        for m in stage.MOODS:
            for soft in (False,True):
                d = delivery.of(m,'nod','story',soft)
                self.assertEqual(d,delivery.fit(d));self.assertEqual(d['emotion'],m)
        self.assertNotIn('reaction',delivery.of('laughing',soft=True))

class NeverSpoken(safe.Show):
    async def test_only_the_text(self):
        for future in (False,True):
            heard,got = [],[]
            kv = types.SimpleNamespace(prepare=lambda *a:None,sound=lambda s:heard.append(s))
            if future: kv.deliver = got.append
            with patch.object(small,'her_voice',lambda:kv),patch.object(stage,'gap',AsyncMock(return_value=True)),patch.object(stage,'bad',lambda t:''):
                await stage.say('Hello chat.',own=True,delivery=dict(speed=1.1,energy=5,text='secret'))
            self.assertEqual(heard,['Hello chat.']);self.assertEqual(got,[dict(energy=1.,speed=1.1)] if future else [])

if __name__=='__main__':
    unittest.main()
