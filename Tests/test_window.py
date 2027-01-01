"""The line between the program and the window of 4.0: the right state, nothing private by accident, and her voice never waits for it."""
import asyncio
import sys
import time
import unittest
from types import SimpleNamespace
from unittest.mock import Mock,patch

import conftest
import numpy as np
import registry
registry.discover()
import speech_gate
import window

class Line(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.sent = []
        async def send(d):
            self.sent.append((d['kind'],d['data']))
        self.ws = SimpleNamespace(closed=False,send_json=send)
        self.wire = window.Wire(self.ws)
        p = patch.multiple(window,page=self.wire,now=window.Now(),watchers=set())
        p.start();self.addCleanup(p.stop)
        window.now.mode = dict(name='companion',hide=False)
    async def tell(self,kind,data=None):
        await self.wire.send_json(dict(kind=kind,data=data))
        out,self.sent = self.sent,[]
        return out

    async def test_states_in_the_words_of_the_window(self):
        for said,shown in (('Thinking','thinking'),('Working','executing'),('Looking','researching'),('Planning','thinking'),('Standing by','idle'),('Something new','thinking')):
            self.assertEqual(await self.tell('state',said),[('state',shown)])
        self.assertEqual(await self.tell('state','Something else'),[])        # the same state is not told twice
        self.assertEqual(await self.tell('record',True),[('state','listening')])

    async def test_speaking_means_that_it_is_heard(self):
        self.assertEqual(await self.tell('playing',True),[])
        self.assertEqual(window.now.state(),'idle')
        with patch.object(speech_gate,'now',(np.ones(100),24000,time.monotonic())):
            self.assertEqual(window.now.state(),'speaking')
        window._sentence(False,'',False,False,True)
        self.assertEqual(window.now.state(),'speaking')                       # a breath
        window._sentence(False,'',False,False,False)
        self.assertEqual(window.now.state(),'interrupted')
        window.now.base = 'thinking'
        self.assertEqual(window.now.state(),'thinking')

    async def test_level_is_the_sound_of_now(self):
        rate = 24000
        sound = np.concatenate([np.zeros(rate),np.sin(np.arange(rate)/9)*.3,np.zeros(rate)])
        with patch.object(speech_gate,'now',(sound,rate,100.)):
            self.assertEqual(window.level(100.5),0)
            self.assertGreater(window.level(101.5),.5)
            self.assertEqual(window.level(102.5),0)
            self.assertEqual(window.level(109),0)
        self.assertEqual(window.level(),0)

    async def test_private_question_and_answer(self):
        kind,data = (await self.tell('user','my password is on the fridge'))[0]
        self.assertTrue(data['private'])
        await self.tell('start','')
        self.assertTrue((await self.tell('token','Not there.'))[0][1]['private'])
        self.assertFalse((await self.tell('user','what time is it'))[0][1]['private'])
        self.assertFalse((await self.tell('token','Nine.'))[0][1]['private'])

    async def test_what_viewers_hear_has_a_mark(self):
        await self.tell('user','my password is on the fridge')
        mark = window.heard_by_all.set(True)
        try:
            data = (await self.tell('token','Hello chat.'))[0][1]
        finally:
            window.heard_by_all.reset(mark)
        self.assertTrue(data['public'] and not data['private'])
        self.assertFalse((await self.tell('token','Only for Robin.'))[0][1]['public'])

    async def test_quiet_line_says_nothing_while_others_look(self):
        self.assertEqual(await self.tell('log','Understood as · x'),[('log','Understood as · x')])
        window.now.mode = dict(name='cohost',hide=True)
        self.assertEqual(await self.tell('log','Understood as · x'),[('log','')])
        self.assertEqual(await self.tell('partial','my address is'),[('partial','')])

    async def test_an_answer_of_a_tool_is_private_in_the_window(self):
        asked = dict(id='a',name='send_mail',args=dict(to='x'))
        self.assertTrue((await self.tell('approval',asked))[0][1]['private'])
        self.assertEqual(await self.tell('approval',None),[('approval',None)])

    async def test_the_health_log_goes_through_as_it_is(self):
        data = dict(timer=None,trouble=False)
        self.assertEqual(await self.tell('tracker',data),[('tracker',data)])        # nobody else looks

    async def test_others_see_only_a_clock(self):
        data = dict(timer=dict(start=1,limit=300,called=False),trouble=True,say='Timer started',answer='a word',full=dict(rows=[1]),open=True)
        old = window.Classic(self.ws)
        with patch.object(window,'covered',True):
            for wire in (self.wire,old):
                await wire.send_json(dict(kind='tracker',data=data))
            await old.send_json(dict(kind='partial',data='she has'))
            await old.send_json(dict(kind='log',data='The health log had a problem: OSError'))
        self.assertEqual(self.sent,[('tracker',dict(timer=data['timer']))]*2+[('partial',''),('log','')])
        self.sent.clear()
        await old.send_json(dict(kind='tracker',data=data))
        self.assertEqual(self.sent,[('tracker',data)])

    async def test_cards(self):
        self.assertEqual(await self.tell('visualizer',dict(id=1,mode='brief',title='Bread',loading=True)),[('state','researching')])
        card = dict(id=1,mode='brief',title='Bread',points=['Flour','Water'],text='')
        self.assertEqual((await self.tell('visualizer',card))[0][1]['text'],'Flour\nWater')
        self.assertEqual(await self.tell('visualizer',card),[])               # sent again with a picture
        self.assertEqual(await self.tell('visualizer',None),[])
        self.assertIn('classic window',(await self.tell('visualizer',dict(id=2,mode='render',title='A fox',text='')))[0][1]['text'])
        plan = dict(title='A trip',state='running',steps=[dict(do='Look',who='Research',state='running'),dict(do='Write',who='Maya',state='waiting')])
        self.assertEqual(await self.tell('task',plan),[])
        plan['steps'][0]['state'] = 'done'
        self.assertIn('Step 1 of 2',(await self.tell('task',plan))[0][1]['text'])
        self.assertEqual(await self.tell('task',plan),[])

    async def test_panels_of_the_old_window_stay_out(self):
        for kind in ('stats','catalog','team','provider','look','armory','talkKey','autoGaming','memories','phone'):
            self.assertEqual(await self.tell(kind,dict(x=1)),[],kind)

    async def test_the_picture_for_obs_gets_no_words(self):
        seen = []
        async def send(d):
            seen.append(d['kind'])
        window.watchers.add(Mock(send_json=send))
        for kind,data in (('user','x'),('start',''),('token','y'),('state','Thinking'),('log','z'),('reminder','w'),('visualizer',dict(id=1,title='t',text='u'))):
            await self.tell(kind,data)
        self.assertEqual(seen,['state'])

class Modes(unittest.TestCase):
    def go(self,want,now,talks=True):
        with patch('activity.preferences',return_value=dict(small_talk=talks)):
            return window.sentences(want,now)
    def test_from_one_to_the_other(self):
        self.assertEqual(self.go('quiet','companion'),['small talk off'])
        self.assertEqual(self.go('companion','quiet',False),['small talk on'])
        self.assertEqual(self.go('practice','companion'),['start practice'])
        self.assertEqual(self.go('companion','practice'),['stop practice'])
        self.assertEqual(self.go('companion','practice',False),['stop practice','small talk on'])
        self.assertEqual(self.go('quiet','practice',False),['stop practice'])
        self.assertEqual(self.go('quiet','quiet'),[])
    def test_the_program_knows_these_sentences(self):
        practice,talk = sys.modules['jarvis_plugin_maya_practice'],sys.modules['jarvis_plugin_small_talk']
        for words in ('start practice','stop practice'):
            self.assertTrue(practice.START.fullmatch(words) or practice.STOP.fullmatch(words))
        for words in ('small talk on','small talk off'):
            self.assertTrue(talk.parse(words))
    def test_recording_hides_too(self):
        obs = sys.modules['jarvis_plugin_obs_tools']
        with patch.object(obs,'status',dict(recording=True)):
            self.assertTrue(window.mode()['hide'])
            self.assertFalse(window.mode()['streaming'])
        with patch.object(obs,'_seen_live',True):
            self.assertTrue(window.mode()['streaming'])

class Voice(unittest.TestCase):
    def test_a_broken_window_does_not_stop_her_voice(self):
        def broken(*a):
            raise RuntimeError
        with patch.object(speech_gate,'_sound',lambda *a:1),patch.object(speech_gate,'ear',broken),patch.object(speech_gate,'muted',lambda:False):
            self.assertTrue(speech_gate.play(np.zeros(2400),24000))
    def test_begin_and_end(self):
        told = []
        with patch.object(speech_gate,'_sound',lambda *a:1),patch.object(speech_gate,'ear',lambda *a:told.append(a)),patch.object(speech_gate,'muted',lambda:False):
            speech_gate.about(text='Hi.',public=True)
            speech_gate.play(np.zeros(2400),24000)
        self.assertEqual(told,[(True,'Hi.',False,True,False),(False,'',False,False,True)])

class Files(unittest.TestCase):
    def test_the_built_window_is_the_source(self):
        import importlib.util
        import config
        place = config.INTERFACE.parent/'interface-src/maya4/build.py'
        spec = importlib.util.spec_from_file_location('build4',place)
        build = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(build)
        for name,text in build.build().items():
            self.assertEqual((config.INTERFACE/'maya4'/name).read_text('utf-8'),text,name)

if __name__=='__main__':
    unittest.main()
