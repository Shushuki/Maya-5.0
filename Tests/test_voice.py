"""Exercise audio control flow with synthetic frames and no device access."""
import os
os.environ['HUD_SFX'] = '0'      # the recordings here run faster than a real beep
import unittest
import sys
import types
import numpy  # Load before mocking sys.modules to preserve native extension state.
from unittest.mock import patch,MagicMock
import hearing
from voice import Voice

class Audio(unittest.TestCase):
    def setUp(self):
        hearing._CACHED_LOAD = None        # not the stand-in of the test before

    def test_ptt_and_barge_in(self):
        for barge in (False,True):
            events = []
            def post(k,v):
                events.append((k,v))
                if k=='speech':
                    voice.closed.set()
            voice = Voice(post)
            voice.enabled = True
            voice.playing = barge
            if not barge:
                voice.trigger.set()
            sd = MagicMock()
            stream = sd.RawInputStream.return_value.__enter__.return_value
            stream.read.return_value = (bytes(640),False)
            vad = MagicMock()
            vad.Vad.return_value.is_speech.side_effect = [True]*20+[False]*40
            stt = MagicMock()
            stt.WhisperModel.return_value.transcribe.return_value = ([types.SimpleNamespace(text='Maya, test')],None)
            with patch.dict(sys.modules,{'sounddevice':sd,'webrtcvad':vad,'faster_whisper':stt}),patch.dict('os.environ',WAKE='0'):
                voice.listen()
            voice.close()
            self.assertIn(('barge',0),events)
            self.assertIn(('record',False),events)
            self.assertIn(('speech',(0,'test')),events)
            self.assertTrue([v for k,v in events if k=='heard' and v.startswith('base.en / ')])

    def test_his_own_beep_is_not_speech(self):
        """While a signal sounds, nothing starts a sentence and the wake word is not heard. The sound itself is kept, so no word is lost."""
        for beep in (True,False):
            events = []
            logs = []
            voice = Voice(lambda k,v:(events.append(k),logs.append((k,v))))
            voice.enabled = True
            frames = iter(range(300))
            def read(n):
                if next(frames,None) is None:
                    voice.closed.set()
                return bytes(640),False
            sd,vad,wake = MagicMock(),MagicMock(),MagicMock()
            stt = MagicMock()
            stt.WhisperModel.return_value.transcribe.return_value = ([],None)
            sd.RawInputStream.return_value.__enter__.return_value.read.side_effect = read
            vad.Vad.return_value.is_speech.return_value = True
            wake.Model.return_value.predict.return_value = {'j':.9}
            with patch.dict(sys.modules,{'sounddevice':sd,'webrtcvad':vad,'faster_whisper':stt,'openwakeword':MagicMock(),'openwakeword.model':wake}),patch.dict('os.environ',WAKE='1'),patch('voice.sfx.sounding',lambda:beep):
                voice.listen()
            voice.close()
            self.assertEqual('barge' in events,not beep,logs)

    def test_only_the_wake_word(self):
        """"Hey Maya", a pause, and then the command."""
        events=[]
        voice=Voice(lambda k,v:events.append((k,v)) or (k=='speech' and voice.closed.set()))
        voice.enabled=True
        sd=MagicMock();n=iter(range(400))
        def read(_):
            if next(n,None) is None:
                voice.closed.set()
            return bytes(640),False
        sd.RawInputStream.return_value.__enter__.return_value.read.side_effect=read
        vad=MagicMock();vad.Vad.return_value.is_speech.side_effect=lambda raw,rate,n=iter([True]*20+[False]*60+[True]*20+[False]*900):next(n)
        texts=iter(['Hey Maya.','what time is it']);stt=MagicMock()
        def hear(samples,**kw):
            return ([types.SimpleNamespace(text='' if kw.get('beam_size')==3 and not samples.any() and len(samples)==16000 and 'vad_filter' not in kw else next(texts,''))],None)
        stt.WhisperModel.return_value.transcribe.side_effect=hear
        wake=MagicMock();scores=iter([.9]);wake.Model.return_value.predict.side_effect=lambda x:{'hey_maya':next(scores,0)}
        mods={'sounddevice':sd,'webrtcvad':vad,'faster_whisper':stt,'openwakeword':MagicMock(),'openwakeword.model':wake}
        with patch.dict(sys.modules,mods),patch.dict('os.environ',WAKE='1',INTERRUPT='wake'):
            voice.listen()
        voice.close()
        self.assertIn(('log','Yes? I am listening.'),events)
        self.assertEqual([v[1] for k,v in events if k=='speech'],['what time is it'])

    def run_playing(self,score,setting,trigger=False):
        """Maya is talking and the microphone hears a second of speech."""
        events=[]
        voice=Voice(lambda k,v:events.append((k,v)))
        voice.enabled=voice.playing=True
        if trigger:
            voice.trigger.set()
        sd=MagicMock()
        reads=iter(range(200))
        def read(n):
            if next(reads,None) is None:
                voice.closed.set()
            return bytes(640),False
        sd.RawInputStream.return_value.__enter__.return_value.read.side_effect=read
        vad=MagicMock()
        vad.Vad.return_value.is_speech.side_effect=lambda raw,rate,n=iter([True]*50+[False]*400):next(n)
        stt=MagicMock()
        stt.WhisperModel.return_value.transcribe.return_value=([types.SimpleNamespace(text='hello')],None)
        wake=MagicMock()
        wake.Model.return_value.predict.return_value={'hey_maya':score}
        mods={'sounddevice':sd,'webrtcvad':vad,'faster_whisper':stt,'openwakeword':MagicMock(),'openwakeword.model':wake}
        with patch.dict(sys.modules,mods),patch.dict('os.environ',WAKE='1',INTERRUPT=setting):
            voice.listen()
        voice.close()
        return 'barge' in [k for k,_ in events]

    def test_caps_lock(self):
        import voice as v
        for settings,want in (({},'Caps Lock'),(dict(HOTKEY='f8'),'Caps Lock'),(dict(HOTKEY='f9'),'F9'),(dict(HOTKEY='f8',TALK_KEY='f8'),'F8')):
            with patch.object(v,'env',lambda n,d='',s=settings:s.get(n,d)):
                self.assertEqual(v.spoken_key(),want)
        import threading
        self.assertEqual(v.CAPS,0x14)                            # switched on, as Robin uses it
        pushed,shift = [],[False]
        class Swallow(Exception): pass
        def swallow(): raise Swallow
        check = Voice.caps(types.SimpleNamespace(push=lambda:pushed.append(1)),swallow,lambda:shift[0])
        def key(msg,vk=0x14,flags=0):
            try:
                check(msg,types.SimpleNamespace(vkCode=vk,flags=flags))
            except Swallow:
                return True
            finally:
                for t in threading.enumerate():
                    if t is not threading.current_thread() and t.daemon and 'push' in t.name or '(<lambda>)' in t.name:
                        t.join(1)
            return False
        self.assertEqual([key(0x100),key(0x100),key(0x101)],[True]*3)             # held: one time only, and no capital letters
        self.assertEqual(len(pushed),1)
        self.assertEqual([key(0x100,65),key(0x101,65),key(0x100,flags=0x10)],[False]*3)
        shift[0] = True
        self.assertFalse(key(0x100))
        shift[0] = False
        self.assertFalse(key(0x101))                                              # the release belongs to its press
        self.assertEqual(len(pushed),1)
        self.assertTrue(key(0x104))
        self.assertEqual(len(pushed),2)
        key(0x105)
        with patch.object(v,'CAPS',0):
            self.assertFalse(key(0x100)); self.assertFalse(key(0x101)); self.assertEqual(len(pushed),2)

    def test_both_talk_keys(self):
        import voice as v
        made,posted,pushed = [],[],[]
        def listener(**k): made.append(k); return types.SimpleNamespace(start=lambda:None)
        kb = types.SimpleNamespace(Key=types.SimpleNamespace(caps_lock='caps'),Listener=listener)
        ms = types.SimpleNamespace(Button=types.SimpleNamespace(x1='x1'),Listener=listener)
        me = Voice(lambda k,t:posted.append(t)); me.push = lambda:pushed.append(1)
        with patch.dict(sys.modules,{'pynput':types.SimpleNamespace(keyboard=kb,mouse=ms)}),patch.object(v,'env',lambda n,d='':d): me.hotkeys()
        self.assertEqual(posted,['Hotkeys ready · Caps Lock / Mouse 4'])
        click = made[1]['on_click']; click(0,0,'x1',True); click(0,0,'x1',False); click(0,0,'left',True); self.assertEqual(len(pushed),1)

    def test_own_voice_does_not_interrupt(self):
        self.assertFalse(self.run_playing(0,'wake'))
        self.assertTrue(self.run_playing(.9,'wake'))
        self.assertTrue(self.run_playing(0,'wake',trigger=True))
        with patch.object(Voice,'over_him',lambda self,loud:True):
            self.assertTrue(self.run_playing(0,'voice'))
        with patch.object(Voice,'over_him',lambda self,loud:False):       # only his own voice comes back from the loudspeakers
            self.assertFalse(self.run_playing(0,'voice'))

if __name__=='__main__':
    unittest.main()

