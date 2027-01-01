"""Live hearing: the separate process with a stand-in engine, when a sentence is over, and who may decide alone."""
import os
os.environ['HUD_SFX'] = '0'      # the recordings here run faster than a real beep
import hashlib
import io
import os
import sys
import tarfile
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock,patch
import numpy as np
import hearing,live,registry,reminders
from voice import Voice

registry.discover()
FAKE='''
import os,sys
print("noise that must not break anything")
WORDS="Hey Maya, what time is it?".split()
class S:
    n=0;pad=0;todo=False
    def accept_waveform(self,rate,x):
        assert rate==16000
        if abs(x).max(initial=0)>.01: self.n+=len(x)
        elif len(x)>=9600: self.pad=1
        self.todo=True
class OnlineRecognizer:
    @classmethod
    def from_transducer(cls,**k):
        assert k["feature_dim"]==128 and k["tokens"].endswith("tokens.txt") and k["encoder"].endswith("encoder.int8.onnx"),k
        return cls()
    def create_stream(self): return S()
    def is_ready(self,s): return s.todo
    def decode_stream(self,s):
        s.todo=False
        if os.environ.get("CRASH") and s.n: os._exit(3)
    def get_result(self,s): return " ".join(WORDS[:max(0,s.n//1600-(0 if s.pad else 1))])
'''
def loud(frames): return (np.ones(320*frames)*9000).astype(np.int16).tobytes()

class Process(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup)
        (Path(d.name)/'sherpa_onnx.py').write_text(FAKE)
        p=patch.dict(os.environ,PYTHONPATH=d.name+os.pathsep+os.environ.get('PYTHONPATH',''));p.start();self.addCleanup(p.stop)
    def engine(self):
        e=live.Engine();self.addCleanup(lambda:(e.close(),e.process.wait(5),e.process.stdout.close()))
        return e
    def test_words_arrive_live(self):
        e=self.engine();self.assertTrue(e.ready.wait(20))
        seen=[];e.shown=seen.append
        for _ in range(2):                      # every sentence starts empty
            e.start(loud(5));seen.clear()
            for _ in range(25): e.feed(loud(1))
            self.assertEqual(e.flush(5),'Hey Maya, what time is it?')
            self.assertGreater(len(seen),2);self.assertTrue(seen[0].startswith('Hey'))
        e.start();self.assertEqual(e.flush(5),'')
    def test_crash_is_noticed(self):
        with patch.dict(os.environ,CRASH='1'): e=self.engine()
        self.assertTrue(e.ready.wait(20));e.start()
        begin=time.time()
        for _ in range(10): e.feed(loud(1))
        self.assertIsNone(e.flush(5));self.assertLess(time.time()-begin,4);self.assertFalse(e.alive())

class Rules(unittest.TestCase):
    def test_when_a_sentence_is_over(self):
        for s,n in {'What time is it?':16,'Check my mail.':16,'':250,'Set a timer.':60,'Remind me':60,'Search for':60,'Set a timer for ten minutes.':16,'Put dentist on my calendar on':60,'Yes.':16,'Tell me about the':60,
                    'So I was thinking that maybe we could look at the thing we talked about yesterday evening again':32}.items():
            self.assertEqual(live.pause(s),n,s)
    def test_who_decides(self):
        for s in ('Check my mail.','What time is it?','Search for Steam in Gmail.','Go back.','Why is the sky blue?','Are you sure?','Set a timer for ten minutes.'):
            self.assertTrue(live.sure(s),s)
        for s in ('Remember that my favourite truck is a Canyon.','Put dentist on my calendar Friday at two.','Could you find me the thing we saw','Find the tallest waterfall in Norway and save it as a note.'):
            self.assertFalse(live.sure(s),s)
        reminders.waiting=('call Mom',time.time()+60)
        live.sure('at six');self.assertIsNotNone(reminders.waiting);reminders.waiting=None      # only looked, nothing used up
    def test_name(self):
        for s,want in {'Hey Maya, check my mail.':'check my mail.','Hey, Maya! What time is it?':'What time is it?','Hey Maya.':'','Maya, stop':'stop','and then he said hey Maya open YouTube':'open YouTube','Hi Maja, go back':'go back','Hey Meyer, go back':'go back','Hi Travis, go back':'Hi Travis, go back',
                       'check my mail':'check my mail','who is Travis Scott':'who is Travis Scott','remind me to call Jarvis':'remind me to call Jarvis'}.items():
            self.assertEqual(hearing.command(s),want,s)
    def test_settings_are_kept(self):
        with tempfile.TemporaryDirectory() as d,patch.object(hearing,'CHOICE',Path(d)/'h.json'),patch.object(live,'FOLDER',Path(d)/'m'):
            self.assertEqual(hearing.settings(),{});hearing.change(model='small.en');hearing.change(live=True)
            self.assertEqual((hearing.chosen(),hearing.settings()['live']),('small.en',True))
            self.assertFalse(live.wanted())          # the model files are missing
    def test_download(self):
        body={n:os.urandom(50) for n in live.FILES};body['../evil.txt']=b'x'
        raw=io.BytesIO()
        with tarfile.open(fileobj=raw,mode='w:bz2') as t:
            for n,b in body.items():
                i=tarfile.TarInfo('pack/'+n);i.size=len(b);t.addfile(i,io.BytesIO(b))
        raw=raw.getvalue();files={n:(50,hashlib.sha256(body[n]).hexdigest()) for n in live.FILES}
        class R(io.BytesIO): headers={'Content-Length':str(len(raw))}
        with tempfile.TemporaryDirectory() as d,patch.object(live,'FOLDER',Path(d)/'m'),patch.object(live,'FILES',files),patch('urllib.request.urlopen',lambda *a,**k:R(raw)),patch('builtins.print'):
            with self.assertRaisesRegex(OSError,'damaged'): live.download()
            self.assertEqual(os.listdir(Path(d)/'m'),[])
            with patch.object(live,'SHA',hashlib.sha256(raw).hexdigest()): live.download()
            self.assertEqual(sorted(os.listdir(Path(d)/'m')),sorted(files));self.assertFalse((Path(d)/'evil.txt').exists());self.assertTrue(live.there())

class Listening(unittest.TestCase):
    """The microphone loop with a scripted live engine."""
    def run_mic(self,speech,answers,wake_at=0,whisper='careful words',name='hey_maya'):
        hearing._CACHED_LOAD=None                   # not the stand-in of the test before
        events=[];voice=Voice(lambda k,v:events.append((k,v)));voice.enabled=True
        self.started=[];self.whisper=0;test=self;answers=list(answers)
        class E:
            shown=None
            def alive(self): return True
            def start(self,raw): test.started.append(len(raw)//640);return True
            def feed(self,raw): pass
            def flush(self,wait=1.5): return answers.pop(0) if len(answers)>1 else answers[0]
        self.reads=0
        def read(n):
            test.reads+=1
            if test.reads>len(speech)+500: voice.closed.set()
            return bytes(640),False
        sd=MagicMock();sd.RawInputStream.return_value.__enter__.return_value.read.side_effect=read
        vad=MagicMock();vad.Vad.return_value.is_speech.side_effect=lambda raw,rate:test.reads<=len(speech) and speech[test.reads-1]
        def hear(samples,**kw):
            if 'vad_filter' in kw: test.whisper+=1
            return ([types.SimpleNamespace(text='' if 'vad_filter' not in kw else whisper.pop(0) if isinstance(whisper,list) else whisper)],None)
        stt=MagicMock();stt.WhisperModel.return_value.transcribe.side_effect=hear
        wake=MagicMock();wake.Model.return_value.predict.side_effect=lambda x:{name:.9 if test.reads==wake_at else 0}
        done={}
        def post(k,v):
            events.append((k,v))
            if k=='speech': done.setdefault('at',test.reads);voice.closed.set()
        voice.post=post;engine=E()
        with patch.dict(sys.modules,{'sounddevice':sd,'webrtcvad':vad,'faster_whisper':stt,'openwakeword':MagicMock(),'openwakeword.model':wake}),patch.dict(os.environ,WAKE='1',INTERRUPT='wake'),patch.object(live,'engine',lambda:engine):
            voice.listen()
        voice.close()
        return [v[1] for k,v in events if k=='speech'],done.get('at'),events
    def test_clear_command_at_once(self):
        said,at,events=self.run_mic([True]*100+[False]*300,['Hey Maya, check my mail.'],wake_at=40)
        self.assertEqual((said,self.whisper),(['check my mail.'],0))
        self.assertEqual(at,116)                    # 0.32 s after the last word
        self.assertGreaterEqual(self.started[0],35) # the sound before the name was recognised is included
        self.assertTrue([v for k,v in events if k=='heard' and v.startswith('live / ')])
    def test_unfinished_sentence_waits(self):
        speech=[True]*60+[False]*40+[True]*40+[False]*300
        said,at,_=self.run_mic(speech,['Hey Maya, set a timer for','Hey Maya, set a timer for ten minutes.'],wake_at=20)
        self.assertEqual(said,['set a timer for ten minutes.']);self.assertEqual(at,156)
    def test_only_the_name_then_a_pause(self):
        said,_,events=self.run_mic([True]*30+[False]*120+[True]*40+[False]*300,['Hey Maya.','Hey Maya, what time is it?'],wake_at=20)
        self.assertEqual(said,['what time is it?']);self.assertIn(('log','Yes? I am listening.'),events)
    def test_careful_model_checks_names(self):
        said,_,_=self.run_mic([True]*100+[False]*300,['Hey Maya, remember that my favourite truck is a Canyon.'],wake_at=40,whisper='Hey Maya, remember that my favourite truck is a Scania.')
        self.assertEqual((said,self.whisper),(['remember that my favourite truck is a Scania.'],1))
    def test_short_yes_is_not_lost(self):
        said,at,events=self.run_mic([True]*20+[False]*400,[''],wake_at=8,whisper=' Yes.')
        self.assertEqual(said,['Yes.']);self.assertTrue([v for k,v in events if k=='heard' and v.startswith('second try')])
        said,_,events=self.run_mic([True]*20+[False]*400,[''],wake_at=8,whisper=' Thank you.')
        self.assertEqual(said,[])                                          # noise, and a made-up phrase
        self.assertEqual(self.run_mic([True]*40+[False]*300,['Yes.'],wake_at=8)[0],['Yes.']);self.assertEqual(self.whisper,0)     # heard at once: no second model
        _,_,events=self.run_mic([True]*6+[False]*600,[''],wake_at=4);self.assertIn(('heard','nothing in 5 seconds'),events)
    def test_made_up_phrases(self):
        def ears(text):
            m=MagicMock();m.transcribe.return_value=([types.SimpleNamespace(text=text)],None);return hearing.missed(m,None,.4)
        for s in ('Yes.','No.','Hey Maya, yes','Go ahead.','Yes, start.','Open YouTube'): self.assertTrue(ears(s),s)
        for s in ('Thank you.','Thanks for watching!','Hey Maya.','my calendar','World of Warcraft','You','','I think we should go to the shop and buy some bread'): self.assertEqual(ears(s),'',s)
    def test_engine_fails(self):
        said,at,_=self.run_mic([True]*100+[False]*300,[None],wake_at=40,whisper='Hey Maya, go back')
        self.assertEqual((said,self.whisper,at),(['go back'],1,132))

if __name__=='__main__':
    unittest.main()
