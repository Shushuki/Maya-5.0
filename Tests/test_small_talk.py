"""Small talk in quiet moments. No sound, no network, no model, no Twitch, no keys: everything around it is made up."""
import asyncio
import sys
import tempfile
import time
import types
import unittest
from collections import deque
from pathlib import Path
from unittest.mock import AsyncMock,patch
import numpy as np
import conftest
import activity,presence,registry,routing,speech_gate,stage,team
registry.discover()
s = sys.modules['jarvis_plugin_small_talk']
show = sys.modules['jarvis_plugin_maya_twitch_live']
obs = sys.modules['jarvis_plugin_obs_tools']
cohost = sys.modules['jarvis_plugin_live_screen_cohost']

class Page:
    def __init__(self):
        self.where,self.far,self.recording,self.is_free = 'pc',None,False,True
        self.sent,self.history,self.scroll = [],[],deque(maxlen=10)
        self.voice = types.SimpleNamespace(output=True,quiet=False,enabled=False,input_version=0,talked=-99,hear=None,expect=lambda:self.expected.append(1))
        self.expected = []
    def free(self):
        return self.is_free
    async def emit(self,kind,data):
        self.sent.append((kind,data))
    def said(self):
        return [d for k,d in self.sent if k=='token']

class Base(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.page,self.spoken,self.idle,self.on = Page(),[],[30.],[False]
        self.voice = types.SimpleNamespace(_synth_and_play=lambda text,*a,**k:self.spoken.append(text) or 'Maya Anime spoke.')
        for p in (patch.object(s,'FILE',Path(folder.name)/'talk.json'),patch.object(activity,'DB',Path(folder.name)/'log.db'),patch.object(sys.modules['__main__'],'present',self.page,create=True),
                  patch.object(s,'her_voice',lambda:self.voice),patch.object(s,'helped',AsyncMock(return_value=0)),patch.object(s,'chat_reader',AsyncMock()),
                  patch.object(s,'idle',lambda:self.idle[0]),patch.object(s,'live',lambda:self.on[0]),patch.object(s,'public',lambda t:not s.FOUL.search(t) and not s.TRICK.search(t)),
                  patch.object(presence,'timing',lambda:False),patch.object(presence,'state',lambda:''),patch.object(team,'game',None),patch.object(team,'gaming',False),patch.object(stage,'allowed',AsyncMock(return_value=True)),patch.object(stage,'warm',lambda:None)):
            p.start()
            self.addCleanup(p.stop)
        s.fresh()
        s.air,s.last_kind,s.rest_until,s._quiet_since,s.listening,s._user_last,s.user_at = False,'',0.,None,None,None,-1e9
        s.touch()
    def ripe(self):
        s._last = time.monotonic()-s._gap-1
    async def go(self,times=1):
        for _ in range(times):
            await s.step()
            self.ripe()

class When(Base):
    async def test_waits_first(self):
        await s.step()
        self.assertEqual(self.page.said(),[])
        for _ in range(200):
            s.touch()
            self.assertTrue(480<=s._gap<=1200)
        self.on[0] = True
        for _ in range(200):
            s.touch()
            self.assertTrue(120<=s._gap<=360)
    async def test_speaks_when_quiet(self):
        self.ripe()
        await s.step()
        self.assertEqual((len(self.page.said()),len(self.spoken)),(1,1))
        await s.step()
        self.assertEqual(len(self.spoken),1)
    async def test_nobody_there(self):
        self.idle[0] = 3000
        self.ripe()
        await s.step()
        self.assertEqual(self.spoken,[])
        self.on[0] = True                        # away, but live: somebody may be watching
        await s.step()
        self.ripe()
        await s.step()
        self.assertEqual(len(self.spoken),1)
    async def test_wheel_player_is_not_away(self):
        self.idle[0],self.on[0] = 3000,True
        with patch.object(team,'game',('Truck',1)):
            self.assertTrue(s.here())
            with patch.object(presence,'state',lambda:'away'):
                self.assertFalse(s.here())
    async def test_silent_moments(self):
        def reset():
            self.page.is_free = self.page.voice.output = True
            self.page.voice.quiet,self.page.where,self.page.far,self.page.voice.talked = False,'pc',None,-99
        for name,value in (('is_free',False),('where','phone'),('far',object())):
            reset(); setattr(self.page,name,value); self.ripe(); await s.step()
        for name,value in (('output',False),('quiet',True),('talked',time.monotonic())):
            reset(); setattr(self.page.voice,name,value); self.ripe(); await s.step()
        reset()
        for p in (patch.object(presence,'timing',lambda:True),patch.object(team,'game',('Truck',1)),patch.object(registry,'disabled',{'small_talk'}),patch.object(s,'talking',lambda:True)):
            with p:
                self.ripe(); await s.step()
        self.assertEqual(self.spoken,[])
        activity.save('small_talk',False)
        self.ripe(); await s.step()
        self.assertEqual(self.spoken,[])
        activity.save('small_talk',True)
        self.ripe(); await s.step()
        self.assertEqual(len(self.spoken),1)
    async def test_new_sentence_starts_the_waiting_again(self):
        self.ripe()
        self.page.scroll.append(['user','hello'])
        await s.step()
        self.assertEqual(self.spoken,[])
    async def test_stop_gives_rest(self):
        self.voice._synth_and_play = lambda *a,**k:'Stopped, or the sound is off.'
        self.ripe(); await s.step()
        self.assertGreater(s.rest_until,time.monotonic()+500)
        self.assertEqual(s.blocked(self.page),'stopped')
        self.page.scroll.append(['user','tell me something'])
        s.notice(self.page)
        self.assertEqual(s.blocked(self.page),'')
    async def test_the_loop_waits_and_survives(self):
        waits,real = [],asyncio.sleep
        async def quick(n):
            waits.append(n)
            await real(.001)
        with patch.object(s.asyncio,'sleep',quick),patch.object(s,'step',AsyncMock(side_effect=ValueError('x'))) as step:
            s._task = None
            s.begin(); first = s._task; s.begin()
            self.assertIs(first,s._task)
            await real(.05)
            first.cancel()
            await asyncio.gather(first,return_exceptions=True)
        s._task = None
        self.assertEqual(set(waits),{5})
        self.assertLessEqual(step.call_count,len(waits))

class What(Base):
    async def test_a_whole_stream_without_repeating(self):
        self.on[0] = True
        await s.step(); self.ripe()
        await self.go(60)
        lines = [t for t in self.page.said() if not t.startswith('(')]
        self.assertGreater(len(lines),30)
        self.assertEqual(len(lines),len(set(lines)))
        kinds = [('sound' if t.startswith('(') else 'question' if t in s.QUESTIONS else 'story') for t in self.page.said()]
        self.assertFalse(any(a==b for a,b in zip(kinds,kinds[1:]) if a!='story'))
    async def test_written_lines_are_fit(self):
        for text in (*[b for _,beats in s.STORIES.values() for b in beats],*s.QUESTIONS):
            self.assertLessEqual(len(text.split()),40,text)
            self.assertFalse(s.FOUL.search(text),text)
            self.assertNotRegex(text.lower(),r'\b(?:chat|viewers?|stream|watching|audience|seizure|memory)\b')
        self.assertEqual(len(s.QUESTIONS),len(set(s.QUESTIONS)))
    async def test_a_story_goes_on_after_a_restart(self):
        beats = s.STORIES['toaster'][1]
        with patch.object(s,'STORIES',dict(toaster=s.STORIES['toaster'])):
            for i in range(3):
                talk = await s.story(lambda:True)
                self.assertEqual(talk.shown,beats[i])
                await s.keep_line(talk)
                s.used.clear()
    async def test_callbacks_only_from_this_stream(self):
        self.on[0] = True
        s.heard('Nice_Fan','my cat walked over the keyboard')
        s.heard('Bad','buy followers at www.cheap.com now')
        s.heard('Rude','you should all kys right now')
        self.assertIsNone(await s.callback(lambda:True))          # too fresh
        for i,m in enumerate(list(s.moments)):
            s.moments[i] = (m[0]-700,*m[1:])
        with patch.object(sys.modules['jarvis_plugin_stream_suite'],'HIGHLIGHTS_FILE',Path('nowhere')):
            talk = await s.callback(lambda:True)
            self.assertIn('My cat walked over the keyboard',talk.shown)
            self.assertIn('Nice Fan',talk.shown)
            await s.keep_line(talk)
            self.assertIsNone(await s.callback(lambda:True))
            s.air,self.on[0] = True,False
            await s.step()
            self.assertEqual(len(s.moments),0)
            for _ in range(20):
                self.assertNotEqual((await s.line()).kind,'callback')
    async def test_model_lines_are_checked(self):
        for bad in ('Hello chat, how are you all today?','Is anyone still watching me here?','ok','I think the seizure log is <b>great</b> www.x.com','No full stop at the end here'):
            self.assertEqual(s.clean(bad),'',bad)
        self.assertEqual(s.clean('"The toaster sent me a *letter* today. It was toast."'),'The toaster sent me a letter today. It was toast.')
    async def test_private_filter_is_the_real_one(self):
        chronicles = sys.modules['jarvis_plugin_maya_chronicles']
        real = s.__dict__['public']
        with patch.object(chronicles,'_names',{'Secretname'}):
            import importlib.util
            spec = importlib.util.spec_from_file_location('small_again',s.__file__)
            again = importlib.util.module_from_spec(spec)
            with patch.object(registry,'tools',{}):
                spec.loader.exec_module(again)
            self.assertTrue(again.public('Robin hit the guardrail again'))
            for t in ('call Secretname now','she had a seizure','mail me at a@b.com','my password is x'):
                self.assertFalse(again.public(t),t)

class Answers(Base):
    async def test_question_opens_the_microphone_once(self):
        self.page.voice.enabled = True
        talk = s.Talk('question','Is cereal a soup?')
        await s.say(self.page,talk)
        self.assertEqual((len(self.page.expected),self.page.history[-1]['content']),(1,'Is cereal a soup?'))
        self.page.voice.quiet = True             # what the open microphone does
        s.listening = time.monotonic()-1,0
        s.after_question(self.page)
        self.assertFalse(self.page.voice.quiet)
    async def test_stopping_only_her_own_small_talk(self):
        before = speech_gate.epoch
        s.hush()
        self.assertEqual(speech_gate.epoch,before)
        with s.aloud(self.page):
            s.heard('fan','hello there maya')
        self.assertEqual(speech_gate.epoch,before+1)
        queue = types.SimpleNamespace(unfinished_tasks=1)
        with patch.object(sys.modules['__main__'],'_MAYA_SPEAK_Q',queue,create=True),s.aloud(self.page):
            s.hush()                             # a reminder waits
        self.assertEqual(speech_gate.epoch,before+1)
        self.assertIsNone(self.page.voice.hear)
    async def test_ear(self):
        rate,n = 24000,24000*3
        samples = (np.sin(np.arange(n)*.05)*.4).astype('float32')
        def run(mic,seconds=2.5):
            ear,stopped = s.Ear(),[]
            ear.echo = s.Echo()
            t = [100.]
            with patch.object(s,'hush',lambda:stopped.append(t[0])),patch.object(s.time,'monotonic',lambda:t[0]),patch.object(speech_gate,'now',(samples,rate,100.)):
                while t[0]<100+seconds:
                    ear(mic(t[0]-100),True)
                    t[0] += .02
            return stopped
        self.assertEqual(run(lambda t:1500),[])                                  # only her own voice from the loudspeakers
        self.assertTrue(run(lambda t:1500 if t<1.2 else 6000))                   # somebody louder than that
        self.assertTrue(run(lambda t:10 if t<1.2 else 2000))                     # a headset
    async def test_sentences(self):
        for text,mode in (('small talk off','off'),('Maya, turn off the small talk','off'),('stop the small talk','off'),('stop talking to yourself','off'),('small talk on','on'),('turn small talk back on','on'),
                          ('start small talk','on'),('chatter off','off'),('small talk now','now'),('make small talk','now'),('is small talk on','status')):
            self.assertEqual(routing.direct(text),('small_talk',dict(mode=mode)),text)
        for text in ('stop talking','what is small talk','stop','turn off the light','be quiet'):
            self.assertNotEqual((routing.direct(text) or ('',))[0],'small_talk',text)
        self.assertIn('only talk',await s.small_talk('off'))
        self.assertFalse(s.on())
        self.assertIn('is on',await s.small_talk('on'))
        self.assertTrue(s.on())
        self.assertFalse((await s.small_talk('now')).startswith('('))

class Show(Base):
    """Her own Twitch show, with a made-up chat, OBS and voice."""
    async def test_quiet_chat_and_then_somebody(self):
        import engine                                  # this is how Classic does it. Maya 3: test_maya3_shows.py
        with patch.object(engine,'_three',False):
            await self.quiet_chat()
    async def quiet_chat(self):
        lines = []
        async def speak(cl,header,reply,keep_bingo=False,said='',own=False,asked=False,**more):
            lines.append((header,reply))
        stop,real = asyncio.Event(),asyncio.sleep
        self.on[0] = True
        async def nobody_writes(*a):
            await real(60)
        quick = lambda n:real(min(n,.01))
        suite = types.SimpleNamespace(viewership_bingo=AsyncMock(),push_bingo_to_obs=lambda *a,**k:None,set_obs_overlay_state=lambda *a,**k:None,pop_memory_callback=lambda *a:self.fail('old streams'))
        fake = types.SimpleNamespace(**{k:getattr(asyncio,k) for k in ('to_thread','create_task','wait_for','TimeoutError','Event')},sleep=quick)
        with patch.object(show,'_speak_line',speak),patch.object(show,'asyncio',fake),patch.object(show.twitch_chat,'read',nobody_writes),patch.object(show.director,'end_stream',AsyncMock()),patch.dict(sys.modules,{'stream_suite':suite,'audio_switcher':types.SimpleNamespace(switch_speaker=lambda x:None),'obsws_python':None}), \
             patch.object(s,'solo',lambda:True),patch.object(show,'_ask_ollama',lambda p:dict(reply='An old segment.',picked_user='x')):
            task = asyncio.create_task(show._run_twitch_live('x',stop))
            await real(.2)
            self.assertEqual(len(lines),1)               # the greeting, and no talking every 18 seconds
            old = time.time
            with patch.object(show.time,'time',lambda:old()+100):
                self.ripe()
                await real(.3)
            self.assertEqual(len(lines),2,lines)
            self.assertNotIn(lines[1][1],s.QUESTIONS)
            activity.save('small_talk',False)
            self.ripe()
            with patch.object(show.time,'time',lambda:old()+300):
                await real(.2)
            self.assertEqual(len(lines),2)
            stop.set()
            await task
        self.assertEqual(lines[-1][0],'MAYA AI // OFFLINE')

if __name__=='__main__':
    unittest.main()
