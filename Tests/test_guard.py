"""Maya 5.0: quiet, microphone, privacy and emergency work without the brain, without the page and when the program hangs. OBS is a small stand-in."""
import asyncio
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import conftest
import guard
import speech_gate
import stage

class Refusal(Exception):
    code = 604
class Obs:
    def __init__(self,scenes=('Gameplay','Privacy','Be Right Back'),now='Gameplay',muted=('Desk',),broken=''):
        self.scenes,self.now,self.sound,self.broken,self.calls = list(scenes),now,dict(Mic=False,Desktop=False,Desk=False),broken,[]
        for n in muted: self.sound[n] = True
    def disconnect(self): pass
    def send(self,what,data=None,raw=True):
        self.calls.append(what)
        if what==self.broken: raise OSError('gone')
        if what=='GetSceneList': return dict(scenes=[dict(sceneName=s) for s in self.scenes],currentProgramSceneName=self.now)
        if what=='SetCurrentProgramScene': self.now = data['sceneName']
        if what=='GetInputList': return dict(inputs=[dict(inputName=n) for n in ('Picture',*self.sound)])
        if what in ('GetInputMute','SetInputMute'):
            if data['inputName'] not in self.sound: raise Refusal('no sound')
            if what=='GetInputMute': return dict(inputMuted=self.sound[data['inputName']])
            self.sound[data['inputName']] = data['inputMuted']
        return {}
class Own(unittest.TestCase):
    def setUp(self):
        self.obs = Obs()
        self.voice = SimpleNamespace(enabled=True)
        self.enterContext(patch.object(guard,'FILE',Path(tempfile.mkdtemp())/'guard.json'))
        self.enterContext(patch.multiple(guard,on=False,_row={},loop=None,tell=None,_obs=lambda:self.obs))
        self.enterContext(patch.multiple(stage,private=False,_silent=0.,session=lambda:SimpleNamespace(voice=self.voice)))
class Privacy(Own):
    def test_another_collection_since_then(self):
        guard.privacy(); guard._row.update(scene='Old scene',inputs=['Old game',*self.obs.sound]); self.obs.scenes = ['Starting Soon','Gameplay','Privacy']; self.obs.now = 'Privacy'
        said = guard.privacy(False)
        self.assertNotIn('Old',said); self.assertIn('Starting Soon',said); self.assertEqual('Starting Soon',self.obs.now); self.assertFalse(guard.on)
        self.assertFalse(any(self.obs.sound.values()))
    def test_prepare_says_only_privacy(self):
        import prepare_stream
        with patch.object(guard,'on',True): self.assertIn('End privacy first',prepare_stream.say(dict(rows=[dict(name='x',state='red',text='y')])))
    def test_picture_and_sound_and_back(self):
        before = speech_gate.epoch
        told = guard.privacy(True)
        self.assertEqual(self.obs.now,'Privacy');self.assertTrue(all(self.obs.sound.values()));self.assertIn('every sound',told)
        self.assertTrue(stage.hushed());self.assertGreater(speech_gate.epoch,before);self.assertEqual(self.obs.calls[:2],['GetSceneList','SetCurrentProgramScene'])
        guard.privacy(True)                  # pressed twice: nothing is forgotten
        guard.privacy(False)
        self.assertEqual(self.obs.now,'Gameplay');self.assertEqual(self.obs.sound,dict(Mic=False,Desktop=False,Desk=True));self.assertFalse(stage.hushed())
    def test_a_command_does_not_end_it(self):
        guard.privacy(True);stage.hush(0)
        self.assertTrue(stage.hushed());self.assertTrue(guard.on)
    def test_honest_without_a_scene(self):
        self.obs = Obs(scenes=('Gameplay','Webcam'))
        self.assertIn('may still see',guard.privacy(True));self.assertEqual(self.obs.now,'Gameplay');self.assertTrue(all(self.obs.sound.values()))
        self.obs = Obs(scenes=('Gameplay','Be Right Back'));guard.on = False;guard.privacy(True);self.assertEqual(self.obs.now,'Be Right Back')
    def test_without_obs(self):
        def gone(): raise OSError('closed')
        with patch.object(guard,'_obs',gone):
            self.assertIn('hide the picture there yourself',guard.privacy(True))
        self.assertTrue(guard.on);self.assertTrue(stage.hushed())
        guard.privacy(False);self.assertFalse(guard.on)
    def test_stays_on_when_obs_is_gone_later(self):
        guard.privacy(True)
        def gone(): raise OSError('closed')
        with patch.object(guard,'_obs',gone):
            self.assertIn('stays on',guard.privacy(False))
        self.assertTrue(guard.on)
    def test_the_sound_goes_off_when_the_scene_fails(self):
        self.obs = Obs(broken='SetCurrentProgramScene');told = guard.privacy(True)
        self.assertTrue(all(self.obs.sound.values()));self.assertNotIn('OBS shows',told)
    def test_a_crash_does_not_end_it(self):
        guard.privacy(True);guard.on = False;guard._row.clear();stage.private = False
        guard.wake();self.assertTrue(guard.on)
        guard.privacy(False);self.assertEqual(self.obs.now,'Gameplay');self.assertFalse(guard.FILE.exists())
class Hangs(Own):
    def test_silence_while_the_program_hangs(self):
        loop = asyncio.new_event_loop();stuck = threading.Event()
        t = threading.Thread(target=lambda:(asyncio.set_event_loop(loop),loop.call_soon(stuck.wait),loop.call_soon(loop.stop),loop.run_forever()),daemon=True);t.start();time.sleep(.05)
        guard.loop = loop;epoch = speech_gate.epoch;began = time.monotonic()
        async def never(*a): return None
        with patch.object(stage,'session',lambda:SimpleNamespace(voice=self.voice,emergency=never,receive=never)):
            guard._press('emergency');guard._press('mic');guard._press('privacy')
        self.assertLess(time.monotonic()-began,1);self.assertGreater(speech_gate.epoch,epoch);self.assertTrue(stage.hushed());self.assertFalse(self.voice.enabled);self.assertEqual(self.obs.now,'Privacy')
        stuck.set();t.join(2)
    def test_a_key_never_opens_anything(self):
        self.voice.enabled = False;guard._press('mic');self.assertFalse(self.voice.enabled)
        guard._press('privacy');guard._press('privacy');self.assertTrue(guard.on)
class Words(unittest.TestCase):
    def test_words(self):
        for s in ('privacy mode','Maya, privacy mode on','hide everything','Hey Maya, go private now','switch to the privacy screen','privacy'): self.assertIs(guard.asked(s),True,s)
        for s in ('privacy mode off','Maya, end privacy','turn off the privacy screen','leave privacy mode please'): self.assertIs(guard.asked(s),False,s)
        for s in ('what is privacy','do you like privacy mode','hide everything about my birthday from mom','is privacy mode on?',"don't go private",'he said hide everything','','she has a seizure'): self.assertIsNone(guard.asked(s),s)
if __name__=='__main__': unittest.main()
