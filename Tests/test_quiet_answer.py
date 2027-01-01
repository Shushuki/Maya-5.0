"""While a stream or a recording runs, the answers of the health log stand in Robin's window and are not spoken. A store of its own, and invented entries."""
import asyncio
import hashlib
import json
import queue
import time
import types
import unittest
from pathlib import Path
from unittest.mock import AsyncMock,Mock,patch
import test_seizure_tracker as base
import conversation,practice,quiet_answer as q,speech_gate,stage,window
import sys
t = base.t
obs = sys.modules['jarvis_plugin_obs_tools']

class Ears:
    """Robin's window. sees: it is visible. answers: it says so."""
    closed = False
    def __init__(self,sees=True,answers=True): self.sees,self.answers,self.got = sees,answers,[]
    async def send_json(self,p):
        if self.closed: raise ConnectionError
        self.got.append(p)
        if p['kind']=='quietAnswer' and 'id' in p['data'] and self.answers: q.seen(dict(id=p['data']['id'],visible=self.sees))
    def read(self): return [p['data']['text'] for p in self.got if p['kind']=='quietAnswer' and 'text' in p['data']]
def robin(ws=None,sound=True):
    v = types.SimpleNamespace(audio=queue.Queue(),epoch=0,output=sound,quiet=False,enabled=False,playing=False,cut=0,interrupt_speech=lambda:setattr(v,'cut',v.cut+1))
    ws = ws or Ears()
    return types.SimpleNamespace(voice=v,ws=window.Wire(ws),task=None,ears=ws)

class Quiet(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        base_ = next(c for c in vars(base).values() if isinstance(c,type) and issubclass(c,unittest.TestCase) and 'setUp' in vars(c)); base_.setUp(self)
        for p in (patch.object(obs,'status',dict(on=True,live=False,recording=False)),patch.object(obs,'_seen_live',False),patch.object(obs,'_seen_recording',False),patch.object(obs,'_screen',None),
                  patch.object(stage,'showing',lambda:self.show),patch.object(q,'WAIT',.15),patch.object(obs,'screen_now',lambda:self.film()),patch.object(q,'note',side_effect=self.note)): p.start(); self.addCleanup(p.stop)
        self.show,self.notes,self.note_works,self.film = '',[],True,lambda:bool(obs._screen)
    def note(self,text,*a): self.notes.append(text); return self.note_works
    async def ask(self,here,text='start the seizure timer'):
        began = time.perf_counter(); self.assertTrue(await t.hear(here,text)); self.took = time.perf_counter()-began
        self.done = bool(t.active())                       # carried out before the answer is anywhere
        while q._jobs: await asyncio.gather(*q._jobs)
        out = []
        while not here.voice.audio.empty(): out.append(here.voice.audio.get()[1])
        return out
    def streams(self,screen=False,**k):
        obs.status = dict(on=True,live=True,recording=False,**k); obs._seen_live,obs._screen = True,screen
    async def test_at_home_as_always(self):
        here = robin(); said = await self.ask(here); self.assertEqual(len(said),1); self.assertIn('Timer started',said[0]); self.assertEqual(here.ears.read(),[]); self.assertTrue(self.done)
    async def test_stream_and_recording(self):
        for kind in ('live','recording'):
            with self.subTest(kind):
                self.streams()
                if kind=='recording': obs.status = dict(on=True,live=False,recording=True); obs._seen_live,obs._seen_recording = False,True
                here = robin(); self.assertEqual(await self.ask(here),[]); self.assertTrue(self.done)
                self.assertEqual(len(here.ears.read()),1); self.assertRegex(here.ears.read()[0],'Timer started|timer is running'); self.assertEqual(here.voice.cut,1); self.assertEqual(self.notes,[])
    async def test_the_command_waits_for_nothing(self):
        """The window says nothing for three seconds. The timer runs long before that."""
        self.streams()
        with patch.object(q,'WAIT',3): self.assertEqual(len(await self.ask(robin(Ears(answers=False)))),1)
        self.assertTrue(self.done); self.assertLess(self.took,1.5)
    async def test_viewers_get_nothing(self):
        self.streams(); eye = Mock(send_json=AsyncMock()); window.watchers.add(eye); self.addCleanup(window.watchers.discard,eye)
        with patch.object(speech_gate,'ear',side_effect=AssertionError('it was spoken')):
            await self.ask(robin()); self.assertEqual(eye.send_json.await_count,0); self.assertEqual([x for x in conversation.turns if 'imer' in x.text],[])
    async def test_obs_is_lost(self):
        for live,rec in ((True,False),(False,True)):
            obs._seen_live,obs._seen_recording,obs._screen = live,rec,False; obs.status = dict(on=False); self.film = Mock(side_effect=obs.Problem('gone')); self.notes.clear()
            here = robin(); self.assertEqual(await self.ask(here),[]); self.assertEqual(len(self.notes),1)         # nobody knows what the scene shows, so the note
            self.note_works = False; self.assertEqual(len(await self.ask(robin())),1); self.note_works = True
    async def test_a_show_and_nobody_knows(self):
        obs.status = dict(on=False); self.show = 'cohost'; self.assertEqual(await self.ask(robin()),[])
        obs.status = dict(on=True,live=False,recording=False); self.assertEqual(len(await self.ask(robin())),1)
        obs.status = dict(on=False); self.show = 'practice'; self.assertEqual(len(await self.ask(robin())),1)
    async def test_no_window_so_she_says_it(self):
        self.streams(); shut = Ears(); shut.closed = True
        for ears in (shut,Ears(sees=False),Ears(answers=False)): self.assertEqual(len(await self.ask(robin(ears))),1)
        broken = robin(); broken.ws.send = AsyncMock(side_effect=ConnectionError); self.assertEqual(len(await self.ask(broken)),1)
        with patch.object(q,'watched',side_effect=RuntimeError): self.assertEqual(len(await self.ask(robin())),1)
        self.assertEqual(self.notes,[]); self.assertEqual(await self.ask(robin(shut,sound=False)),[]); self.assertEqual(len(self.notes),1)       # no window and no sound
    async def test_obs_shows_the_screen(self):
        self.streams(screen=True); here = robin(); self.assertEqual(await self.ask(here),[]); self.assertEqual(here.ears.read(),[]); self.assertEqual(len(self.notes),1)
        self.note_works = False; self.assertEqual(len(await self.ask(robin())),1)
        obs._screen = None; self.assertTrue(obs.shows_screen())
    async def test_the_scene_changes(self):
        self.streams(screen=False); self.film = lambda:True; here = robin(); self.assertEqual(await self.ask(here),[]); self.assertEqual((here.ears.read(),len(self.notes)),([],1))      # changed since the last look
        self.film = Mock(side_effect=obs.Problem('gone')); here = robin(); await self.ask(here); self.assertEqual((here.ears.read(),len(self.notes)),([],2))                            # OBS does not say it
        self.film = lambda:False; here = robin(); await self.ask(here); self.assertEqual(len(here.ears.read()),1)
        with patch.object(obs,'look',lambda:dict(on=True,live=True,recording=False,scene='Screen')),patch.object(obs,'_captures',lambda s:True),patch.object(obs,'emit',None): await obs.refresh()
        self.assertEqual(here.ears.got[-1],dict(kind='quietAnswer',data=dict(gone=True)))
    async def test_the_call_of_the_timer_stays(self):
        self.streams(); t.act('start',dict(back=600,note='')); here = robin(); here.voice.playing = True
        with patch.object(t,'session',lambda:here),patch.object(t.reminders,'notify') as told: await asyncio.to_thread(t.call,'10 minutes. The usual advice is to call 1 1 3 now.',t.active())
        self.assertEqual(here.voice.audio.get_nowait()[1],'10 minutes. The usual advice is to call 1 1 3 now.'); told.assert_called_once(); self.assertEqual(here.ears.read(),[])
    async def test_what_the_scene_shows(self):
        scenes = dict(A=[dict(inputKind='game_capture',sourceName='Game')],B=[dict(inputKind='monitor_capture_v2',sourceName='Screen')],C=[dict(sourceName='B',isGroup=False)],D=[dict(inputKind='window_capture',sourceName='W')],
            E=[dict(inputKind='monitor_capture',sourceName='Screen',sceneItemEnabled=False)],F=[dict(sourceName='G',isGroup=True)],G=[dict(inputKind='monitor_capture',sourceName='S')])
        with patch.object(obs,'ask',lambda what,**k:dict(sceneItems=scenes[k['sceneName']]) if 'SceneItemList' in what else dict(inputSettings=dict(window=self.win))):
            self.win = 'Maya:Chrome_WidgetWin_1:chrome.exe'; self.assertEqual({s:obs._captures(s) for s in scenes},dict(A=False,B=True,C=True,D=True,E=False,F=True,G=True)); self.win = 'Notepad:x:notepad.exe'; self.assertFalse(obs._captures('D'))
    def test_the_plugin_is_as_it_was(self):
        here = Path(__file__).parent; self.assertEqual(hashlib.sha256((here.parent/'Source/plugins/seizure_tracker.py').read_bytes()).hexdigest(),(here/'health_plugin.sha256').read_text().split()[0])
class Note(unittest.TestCase):
    def test_windows_keeps_it_out_of_pictures(self):
        """The real note, far outside of the screens."""
        self.assertTrue(q.note('An invented answer.',(-9000,-9000),.2)); time.sleep(.5)
if __name__=='__main__': unittest.main()
