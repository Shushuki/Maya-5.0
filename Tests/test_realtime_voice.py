"""RealtimeTTS and RealtimeSTT as stand-ins in a real second process, the way they run on the PC. No device and no internet."""
import os
os.environ['HUD_SFX'] = '0'
import queue
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock,patch
import numpy as np
import hearing,main,ms_tts,qwen_tts,realtime,voice
import realtime_setup
from fish_tts import FishError

FAKE_TTS = '''
import os,time,threading
print('noise that must not reach the pipe')
class KokoroEngine:
    engine_name='kokoro'
    def __init__(self,voice,default_speed): self.voice=voice
    def get_stream_info(self): return (8,1,24000)
class TextToAudioStream:
    def __init__(self,engine,muted=False): assert muted; self.text='';self.halt=False
    def feed(self,text): self.text+=text; return self
    def stop(self): self.halt=True
    def play(self,muted=False,on_audio_chunk=None,**kw):
        assert muted
        text,self.text,self.halt=self.text,'',False
        if 'crash' in text: os._exit(3)
        if 'broken' in text: raise RuntimeError('no phonemes')
        for _ in range(3 if len(text)<60 else 400):
            if self.halt: return
            on_audio_chunk(len(text).to_bytes(2,'little')*2048); time.sleep(.005)
'''
FAKE_STT = '''
import time,queue
class AudioToTextRecorder:
    """Loud sound is speech: 1000 is the name, 2000 other words. Half a second of silence ends a sentence."""
    def __init__(self,**o):
        assert o['use_microphone'] is False and o['wake_words'] and o['wakeword_backend']=='pvporcupine'
        self.o=o;self.q=queue.Queue();self.wakeword_detected=False;self.stop=False
    def feed_audio(self,data): self.q.put(data)
    def abort(self): self.stop=True
    def text(self):
        said=quiet=0;self.stop=False
        while not self.stop:
            try: level=int.from_bytes(self.q.get(timeout=.02)[:2],'little')
            except queue.Empty: continue
            if not self.wakeword_detected:
                if level==1000: self.wakeword_detected=True;self.o['on_wakeword_detected']()
                continue
            if level==2000:
                if not said: self.o['on_vad_start']();self.o['on_recording_start']()
                said+=1;quiet=0
                if said==10: self.o['on_realtime_transcription_update']('Maya, what time')
            elif said:
                quiet+=1
                if quiet>=16:
                    self.wakeword_detected=False;self.o['on_recording_stop']();return 'Maya, what time is it?'
        return ''
'''

def until(check,seconds=6):
    end = time.monotonic()+seconds
    while time.monotonic()<end:
        if check():
            return True
        time.sleep(.005)
    return False

class Out:
    """A loudspeaker that really takes as long as the sound lasts."""
    made = []
    latency = .05
    def __init__(self,samplerate=0,**kw):
        self.rate,self.blocks,self.times,self.aborted = samplerate,[],[],None
        Out.made.append(self)
    def start(self): pass
    def write(self,raw):
        time.sleep(len(raw)/2/self.rate)
        self.blocks.append(raw)
        self.times.append(time.perf_counter())
    def stop(self): pass
    def abort(self): self.aborted = time.perf_counter()
    def close(self): pass

class Base(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory();self.addCleanup(d.cleanup)
        (Path(d.name)/'RealtimeTTS.py').write_text(FAKE_TTS);(Path(d.name)/'RealtimeSTT.py').write_text(FAKE_STT)
        Out.made,self.events,self.level = [],[],0
        self.sd = types.SimpleNamespace(RawOutputStream=Out,RawInputStream=self.mic)
        self.tts = realtime.Voice()
        for p in (patch.dict(os.environ,PYTHONPATH=d.name),patch.object(realtime,'python',lambda:Path(sys.executable)),patch.multiple(realtime,TTS_ENGINE='realtime',STT_ENGINE='realtime',tts=self.tts,_ears=None,_tries=0),
                  patch.dict(sys.modules,sounddevice=self.sd),patch.object(ms_tts,'load',lambda:{}),patch.object(voice,'read_key',lambda:''),patch.object(qwen_tts,'ready',lambda lang='en':False),patch.object(qwen_tts,'look_later',lambda:None)):
            p.start();self.addCleanup(p.stop)
        self.addCleanup(lambda:self.tts.line and self.tts.line.close())
        self.addCleanup(lambda:realtime._ears and realtime._ears.close())
    def mic(self,**kw):
        test = self
        class In:
            def __enter__(s): return s
            def __exit__(s,*a): pass
            def start(s): pass
            def stop(s): pass
            def read(s,n):
                time.sleep(.004)                      # five times as fast as a real one
                return np.full(n,test.level,np.int16).tobytes(),False
        return In()
    def voice(self):
        v = voice.Voice(lambda k,d:self.events.append((k,d,time.perf_counter())))
        v.output = True
        self.addCleanup(v.close)
        return v
    def kinds(self,kind): return [d for k,d,_ in self.events if k==kind]
    def speaking(self):
        self.tts.look_later()
        self.assertTrue(until(self.tts.ready),self.tts.line and self.tts.line.trouble)

class Speaks(Base):
    def test_sentences_follow_without_a_pause(self):
        self.speaking()
        v = self.voice()
        for s in ('One.','Two is longer.','Three is longer still.'):
            v.speak(s)
        self.assertTrue(until(lambda:sum(map(len,Out.made[0].blocks))==3*3*4096 if Out.made else False))
        self.assertEqual(len(Out.made),1)                                        # one stream for all three
        self.assertEqual(sorted({int.from_bytes(b[:2],'little') for b in Out.made[0].blocks}),[4,14,22])
        self.assertLess(max(b-a for a,b in zip(Out.made[0].times,Out.made[0].times[1:])),.15)
        self.assertEqual(Out.made[0].rate,24000)
        self.assertTrue(until(lambda:self.kinds('playing')[-1:]==[False]))
        self.assertRegex(self.kinds('spoken')[0],r'^en / Kokoro local / first sound after \d\.\d\ds$')
        self.assertFalse(self.kinds('output'))

    def test_breaking_in_is_silent_within_a_tenth(self):
        self.speaking()
        for stop in ('interrupt_speech','stop_speaking','stop'):
            Out.made,self.events = [],[]
            v = self.voice()
            v.speak('This is a very long story about a king and his seven horses, and it goes on for ever.')
            v.speak('And this must never be heard.')
            self.assertTrue(until(lambda:v.playing and len(Out.made[0].blocks)>5))
            begun = time.perf_counter()
            getattr(v,stop)()
            self.assertEqual(self.kinds('playing')[-1],False)                    # the page knows before the loudspeaker does
            self.assertTrue(until(lambda:Out.made[0].aborted,1))
            self.assertLess(Out.made[0].aborted-begun,.1,stop)
            self.assertTrue(until(lambda:any('breaking in' in x for x in self.kinds('spoken'))))
            n = len(Out.made[0].blocks)
            time.sleep(.2)
            self.assertEqual((len(Out.made),len(Out.made[0].blocks)),(1,n))
            v.speak('Again.')                                                    # and he can speak again
            self.assertTrue(until(lambda:len(Out.made)==2 and Out.made[1].blocks))
            self.assertEqual(int.from_bytes(Out.made[1].blocks[0][:2],'little'),6)
            v.close()

    def test_falls_back_to_ryan(self):
        said = []
        def ryan(key,text,lang,write,stopped):
            said.append(text)
            write(bytes(2048))
        self.speaking()
        with patch.object(ms_tts,'load',lambda:dict(edge=True)),patch.object(ms_tts,'play',ryan):
            v = self.voice();v.fish = True
            v.speak('This is broken.');v.speak('And this too.')
            self.assertTrue(until(lambda:said and 'And this too.' in ' '.join(said)))
            v.speak('Now crash please.')
            self.assertTrue(until(lambda:'Now crash please.' in said))
            self.assertTrue(until(lambda:self.tts.line.gone.is_set()))
            v.realtime = False                                                   # the button on the page: Ryan
            v.speak('By choice.')
            self.assertTrue(until(lambda:'By choice.' in said))
        self.assertFalse(self.kinds('output'))                                   # the voice was never switched off

    def test_private_stays_here(self):
        """A private sentence that the fast voice cannot say goes to the local voice, never to the cloud."""
        self.speaking()
        cloud,local = [],[]
        def ryan(key,text,*a): cloud.append(text)
        piper = types.SimpleNamespace(config=types.SimpleNamespace(sample_rate=22050),synthesize=lambda text:local.append(text) or [])
        with patch.object(ms_tts,'load',lambda:dict(edge=True)),patch.object(ms_tts,'play',ryan),patch.dict(sys.modules,piper=types.SimpleNamespace(PiperVoice=types.SimpleNamespace(load=lambda p:piper))):
            v = self.voice();v.fish = True
            v.audio.put((v.epoch,'This is broken.',True,'en'));v.audio.put((v.epoch,'Your mail says hello.',False,'en'))
            self.assertTrue(until(lambda:any('mail' in x for x in local)))
        self.assertFalse(any('mail' in x for x in cloud))

    def test_not_installed(self):
        with patch.object(realtime,'python',lambda:Path('/nowhere/python')):
            self.tts.look_later()
            self.assertIsNone(self.tts.line)
            self.assertIsNone(realtime.ears())
        with patch.object(realtime,'TTS_ENGINE',''),patch.object(realtime,'STT_ENGINE',''):
            self.assertFalse(self.tts.wanted())
            self.assertIsNone(realtime.ears())
        self.assertFalse(self.tts.ready('nb'))                                   # Norwegian keeps its own voice

class Hears(Base):
    def setUp(self):
        super().setUp()
        os.environ['REALTIME_WAKE_WORD'] = 'computer'                            # Maya is not in the list of that program
        self.addCleanup(os.environ.pop,'REALTIME_WAKE_WORD',None)
    def listening(self,**more):
        self.assertTrue(until(lambda:realtime.ears().alive()))
        v = self.voice();v.enabled = True
        vad = types.SimpleNamespace(Vad=lambda n:types.SimpleNamespace(is_speech=lambda raw,rate:raw[:2]!=b'\0\0'))
        for p in (patch.dict(sys.modules,webrtcvad=vad),patch.dict(os.environ,more)):
            p.start();self.addCleanup(p.stop)
        t = threading.Thread(target=v.listen,daemon=True);v.reader = t;t.start()
        self.addCleanup(lambda:(v.closed.set(),t.join(3)))
        self.assertTrue(until(lambda:any('RealtimeSTT' in x for x in self.kinds('log'))))
        return v
    def say(self,level,seconds=.25):
        self.level = level
        time.sleep(seconds)
        self.level = 0

    def test_only_after_his_name(self):
        v = self.listening()
        self.say(2000,.5)                                                        # a game or a friend on Discord
        time.sleep(.3)
        self.assertEqual((self.kinds('speech'),self.kinds('record')),([],[]))
        self.say(1000,.05);self.say(2000)
        self.assertTrue(until(lambda:self.kinds('speech')))
        self.assertEqual(self.kinds('speech'),[(0,'what time is it?')])          # without the name
        self.assertEqual(self.kinds('record'),[True,False])
        self.assertIn('what time',self.kinds('partial'))
        self.assertEqual(self.kinds('partial')[-1],'')

    def test_the_button_and_a_question(self):
        v = self.listening()
        v.push()
        self.assertTrue(until(lambda:self.kinds('record')==[True]))
        self.say(2000)
        self.assertTrue(until(lambda:self.kinds('speech')))
        v.push()
        self.assertTrue(until(lambda:self.kinds('record')[-1] is True))
        v.protected.set()                                                        # an action runs: what is said now does not count
        self.assertTrue(until(lambda:self.kinds('record')[-1] is False))
        self.say(2000);time.sleep(.3)
        self.assertEqual(len(self.kinds('speech')),1)

    def test_speaking_over_him(self):
        self.speaking()
        v = self.listening(INTERRUPT='voice')
        v.echo.back = .1                                                         # what the loudspeakers give back, learnt before
        v.speak('This is a very long story about a king and his seven horses, and it goes on for ever.')
        self.assertTrue(until(lambda:v.playing and len(Out.made[0].blocks)>5))
        begun = time.perf_counter()
        self.level = 2000
        self.assertTrue(until(lambda:Out.made[0].aborted,2))
        self.assertLess(Out.made[0].aborted-begun,.3)                            # hearing that it is speech, and then the stop
        self.assertTrue(v.quiet)
        time.sleep(.2);self.level = 0
        self.assertTrue(until(lambda:self.kinds('speech')))                      # and the new command was caught
        order = [(k,d) for k,d,_ in self.events if k in ('playing','record')]
        self.assertLess(order.index(('playing',False)),order.index(('record',True)))       # speaking, then listening

    def test_the_usual_ears_take_over(self):
        self.assertTrue(until(lambda:realtime.ears().alive()))
        v = self.voice()
        used = []
        def usual(): used.append(1);v.enabled = False
        with patch.object(v,'listen_usual',usual),patch.dict(sys.modules,webrtcvad=None):
            v.enabled = True
            v.listen()                                                           # it cannot start here
        self.assertEqual(used,[1])
        self.assertIn('I use the usual hearing',self.kinds('log')[-1])


class Echo(unittest.TestCase):
    def test_his_own_voice(self):
        e = realtime.Echo()
        rng = np.random.default_rng(1)
        def run(n,back,extra=0,start=0):
            hits = 0
            for i in range(n):
                t,loud = start+i*.02,1500+1200*np.sin(i/3)
                e.out(loud,t)
                hits += e.user(loud*back*rng.uniform(.6,1.2)+extra,t)
            return hits
        self.assertEqual(run(300,.3),0)                                          # loudspeakers, nobody else
        self.assertGreater(run(20,.3,4000,10),12)                                # somebody speaks close to the microphone
        self.assertEqual(run(200,.36,0,20),0)                                    # a little louder than before
        quiet = realtime.Echo();quiet.seen = [.001]*39
        quiet.out(1500,0);quiet.user(2,0)
        self.assertTrue(quiet.user(700,.02))                                     # a headset: every word counts

class Page(unittest.IsolatedAsyncioTestCase):
    async def test_the_button(self):
        s = main.Session.__new__(main.Session)
        shown = []
        async def emit(k,d): shown.append((k,d))
        s.emit,s.qwen = emit,False
        s.voice = types.SimpleNamespace(key=dict(edge=True),service='microsoft',fish=True,private=False,realtime=True,stop=lambda:None,fast=lambda lang='en':s.voice.realtime)
        with patch.object(main.realtime.tts,'ready',lambda lang='en':True),patch.object(main.activity,'save'):
            await s.show_provider()
            self.assertEqual((shown[-1][1]['enabled'],shown[-1][1]['local']),(False,'Kokoro'))
            await s.receive('fishSet',True)
            self.assertEqual((shown[-1][1]['enabled'],shown[-1][1]['name'],s.voice.realtime),(True,'Ryan',False))
            await s.receive('fishSet',False)
            self.assertEqual((shown[-1][1]['enabled'],s.voice.realtime,s.voice.fish),(False,True,True))      # Ryan stays the second choice

class Setup(unittest.TestCase):
    def test_settings(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d)/'.env'
            f.write_text('MODEL=a\nINTERRUPT=wake\n')
            realtime_setup.put(f,TTS_ENGINE='realtime',INTERRUPT='voice')
            self.assertEqual(f.read_text(),'MODEL=a\nINTERRUPT=voice\nTTS_ENGINE=realtime\n')

if __name__=='__main__':
    unittest.main()
