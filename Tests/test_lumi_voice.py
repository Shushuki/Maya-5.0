"""Lumi Spark, her second voice, with a pretend program instead of the real one. Makes no sound and does not touch the graphics card."""
import asyncio
import io
import json
import threading
import time
import unittest
import wave
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from types import SimpleNamespace
from unittest.mock import AsyncMock,patch
import numpy as np
import conftest
from test_stream_safety import P
import agent,armory,phone,speech_gate as gate,team
import lumi_voice as lumi
from voice import Voice

class Pretend:
    """The program: /v1/generate answers with a tone, after wait seconds. /v1/cancel ends what is being made."""
    def __init__(self):
        self.said,self.wait,self.status,self.cancels,self.data = [],0,200,0,None
        self.stopped = threading.Event()
        here = self
        class H(BaseHTTPRequestHandler):
            def log_message(self,*a): pass
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                if self.path=='/v1/cancel':
                    here.cancels += 1;here.stopped.set();return self.give(200,b'{}')
                here.stopped.clear();here.said.append(body['text'])
                if here.stopped.wait(here.wait): return self.give(409,b'{}')
                self.give(here.status,here.data or tone(.4+len(body['text'])*.01))
            def give(self,status,data):
                try:
                    self.send_response(status);self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
                except OSError: pass
        self.web = ThreadingHTTPServer(('127.0.0.1',0),H);self.web.daemon_threads = True
        threading.Thread(target=self.web.serve_forever,args=(.02,),daemon=True).start()
    def close(self): self.stopped.set();self.web.shutdown();self.web.server_close()

def tone(seconds):
    out = io.BytesIO()
    with wave.open(out,'wb') as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(24000)
        w.writeframes((np.sin(np.arange(int(24000*seconds))*.06)*9000).astype('<i2').tobytes())
    return out.getvalue()

def until(what,seconds=5):
    end = time.monotonic()+seconds
    while not what():
        if time.monotonic()>end: raise AssertionError('it did not happen')
        time.sleep(.01)

class Base(unittest.TestCase):
    def setUp(self):
        self.kv = kv = P('small_talk').her_voice()
        kv._MADE.clear();kv._LAST_LAUGH_TS,kv._STYLE = 0.,None
        self.web = Pretend();self.addCleanup(self.web.close)
        self.normal,self.heard,self.told = [],[],[]
        def make(text,sfx): self.normal.append(text);return np.zeros(2400,'float32'),24000
        def play(samples,rate,born=None,voice=None):
            if born is not None and born!=gate.epoch: return False
            self.heard.append(len(samples)/rate);return True
        def launch(engine): engine.port = self.web.web.server_port
        for p in (patch.object(kv,'_make',make),patch.object(gate,'play',play),patch.object(lumi.Engine,'launch',launch),patch.object(lumi,'free',lambda:9.),
                  patch.object(lumi,'FILES',dict(voice=Path(__file__).name)),patch.object(lumi,'HOME',Path(__file__).parent),patch.object(lumi,'tell',self.told.append),patch.object(lumi,'_tempo',lambda y,t:y)):
            p.start();self.addCleanup(p.stop)
        self.addCleanup(lumi.end)
    def load(self):
        self.assertEqual(lumi.begin(),'');until(lambda:self.told);self.assertEqual(lumi.state,'ready');self.web.said.clear();self.told.clear()

class Switching(Base):
    def test_off_by_default(self):
        self.assertEqual(lumi.state,'off');self.kv._synth_and_play('Hello there.')
        self.assertEqual((self.normal,self.web.said),(['Hello there.'],[]))
    def test_on_and_back(self):
        self.assertEqual(lumi.begin(),'');until(lambda:lumi.state=='ready')
        until(lambda:self.told);self.assertIn('Lumi Spark',self.told[0]);self.assertEqual(lumi.begin(),'on')
        self.kv._synth_and_play('Hello there.');self.assertIn('Hello there.',self.web.said);self.assertEqual(self.normal,[])
        self.assertTrue(lumi.end());self.assertFalse(lumi.end());self.assertIsNone(lumi.engine)
        self.kv._synth_and_play('Hello again.');self.assertEqual(self.normal,['Hello again.'])
    def test_while_it_loads(self):
        self.web.wait = .5;lumi.begin();self.kv._synth_and_play('Too early.');self.assertEqual(self.normal,['Too early.'])
        lumi.end();time.sleep(.7);self.assertEqual((lumi.state,lumi.engine,self.told),('off',None,[]))
    def test_little_memory(self):
        with patch.object(lumi,'free',lambda:2.1): said = lumi.begin()
        self.assertIn('2.1 GB',said);self.assertEqual(lumi.state,'off')
    def test_no_folder(self):
        with patch.object(lumi,'FILES',dict(exe='is/not/there.exe')): self.assertIn('normal voice',lumi.begin())
        self.assertEqual(lumi.state,'off')
    def test_does_not_start(self):
        with patch.object(lumi.Engine,'launch',side_effect=OSError): lumi.begin();until(lambda:self.told)
        self.assertEqual((lumi.state,len(self.told)),('off',1))
    def test_the_tool(self):
        tool = P('lumi_switch').switch_voice
        async def go():
            first = [await tool('ask'),await tool('normal'),await tool('lumi')]
            await asyncio.to_thread(until,lambda:lumi.state=='ready');return first+[await tool('ask'),await tool('lumi'),await tool('normal'),await tool('ask')]
        said = asyncio.run(go())
        self.assertEqual([('Lumi' in s) for s in said],[False,False,True,True,True,False,False],said)

class Trouble(Base):
    def test_error(self):
        self.load();self.web.status = 500
        self.assertEqual(self.kv._synth_and_play('One line.'),'Maya Anime spoke.')
        self.assertEqual((self.normal,len(self.heard)),(['One line.'],1))
    def test_three_in_a_row(self):
        self.load();self.web.status = 500
        for n in range(5): self.kv._synth_and_play(f'This is number {n}.')
        self.assertEqual((len(self.web.said),len(self.normal),len(self.heard),lumi.state,len(self.told)),(3,5,5,'off',1))
    def test_not_in_a_row(self):
        self.load()
        for n in range(6): self.web.status = 500 if n%2 else 200;self.kv._synth_and_play(f'This is number {n}.')
        self.assertEqual((lumi.state,len(self.heard),self.told),('ready',6,[]))
    def test_slow(self):
        self.load();self.web.wait = 5
        with patch.object(lumi,'patience',lambda w:.3): begun = time.monotonic();self.kv._synth_and_play('A slow line.')
        self.assertLess(time.monotonic()-begun,1.5);self.assertEqual((self.normal,len(self.heard)),(['A slow line.'],1));self.assertGreaterEqual(self.web.cancels,1)
    def test_silence_and_rambling(self):
        self.load();out = io.BytesIO()
        with wave.open(out,'wb') as w: w.setnchannels(1);w.setsampwidth(2);w.setframerate(24000);w.writeframes(bytes(48000))
        for n,data in enumerate((out.getvalue(),tone(30),b'nonsense')): self.web.data = data;self.kv._synth_and_play(f'Bad {n}.')
        self.assertEqual((len(self.normal),len(self.heard)),(3,3))
    def test_program_gone(self):
        self.load();lumi.engine.port = 9;self.kv._synth_and_play('Still here.');self.assertEqual(self.normal,['Still here.'])
    def test_a_part_that_fails(self):
        self.load();real = lumi.make
        with patch.object(lumi,'make',lambda w:real(w) if 'second' not in w else (_ for _ in ()).throw(lumi.Failed())):
            self.kv._synth_and_play('This is the first sentence of it. '+'This is the second sentence of it, and it is a good deal longer than the first one was.')
        self.assertEqual((len(self.web.said),len(self.normal),len(self.heard)),(1,1,2))

LONG = 'This is the first sentence of the story. '+' '.join(f'Then number {n} came along, and it was longer than all the others, with a hat and a very long coat that nobody had ever seen before.' for n in range(5))
class Stop(Base):
    def test_stop_drops_the_rest(self):
        self.load();self.web.wait = .4
        t = threading.Thread(target=self.kv._synth_and_play,args=(LONG,));t.start()
        until(lambda:len(self.web.said)==2);n = self.web.cancels;begun = time.monotonic();gate.stop();t.join(3)
        self.assertLess(time.monotonic()-begun,.6);until(lambda:self.web.cancels>n);time.sleep(.6)
        self.assertEqual((len(self.web.said),len(self.heard),self.normal,lumi.misses),(2,1,[],0))
    def test_the_stop_button_and_the_next_line(self):
        self.load();self.web.wait = 2;voice = Voice(lambda *a:None);self.addCleanup(voice.close)
        t = threading.Thread(target=self.kv._synth_and_play,args=('Not wanted any more.',));t.start();until(lambda:self.web.said)
        voice.interrupt_speech();t.join(1);self.assertFalse(t.is_alive());self.web.wait = 0
        self.assertEqual(self.kv._synth_and_play('The next one.'),'Maya Anime spoke.');self.assertEqual((len(self.heard),self.normal),(1,[]))
    def test_stopped_before_it_began(self):
        self.load();born = gate.epoch;gate.stop();self.kv._synth_and_play('Too late.',born=born);self.assertEqual((self.web.said,self.heard),([],[]))
    def test_sound_for_the_show(self):
        """stage.say takes the whole line. When it is stopped it gets silence, and sees at the epoch that nothing is to be said."""
        self.load();self.web.wait = 2;out = []
        t = threading.Thread(target=lambda:out.append(self.kv.sound('A line on the show.')));t.start();until(lambda:self.web.said);gate.stop();t.join(1)
        self.assertFalse(np.any(out[0][0]));self.web.wait = 0
        self.assertTrue(np.any(self.kv.sound('A line on the show.')[0]))
    def test_prepared_before_a_stop(self):
        self.load();self.web.wait = .3;self.kv.prepare('Prepared.');until(lambda:self.web.said);gate.stop();self.web.wait = 0
        self.assertTrue(np.any(self.kv.sound('Prepared.')[0]));self.assertEqual(self.normal,[])

class Words(Base):
    def made(self,text,sfx=''): self.web.said.clear();self.kv._MADE.clear();self.kv._synth_and_play(text,sfx=sfx);return ' '.join(self.web.said)
    def test_real_signs(self):
        self.load()
        for text,sfx,want in (('<sigh> Fine.','','[sigh] Fine.'),('Fine.','sigh','[sigh] Fine.'),('<gasp> No.','','[gasp] No.'),('Oh haha that is good.','','Oh [laugh] that is good.'),
                              ('<laugh> Again.','','Again.'),('<whispering> Come here.','','[whispering] Come here.'),('<dance> Hi.','','Hi.')):
            with self.subTest(text): self.assertEqual(self.made(text,sfx),want)
    def test_laugh_comes_back_when_it_failed(self):
        self.load();self.web.status = 500;self.kv._synth_and_play('<laugh> Good one.');self.assertEqual(self.kv._LAST_LAUGH_TS,0.)
    def test_brackets_of_a_viewer(self):
        self.load();self.assertEqual(self.made('He wrote [angry] hello [laugh] there.'),'He wrote hello there.')
        self.assertEqual(self.kv._no_brackets('Hi [laugh] you.').split(),['Hi','you.'])
    def test_style(self):
        self.load();styles = [];real = lumi.finish
        with patch.object(lumi,'finish',lambda x,s='':styles.append(s) or real(x,s)):
            self.made('<sigh> So tired.');self.kv.prepare('A plain line.');self.kv.deliver(dict(emotion='sad',energy=.2));self.kv.sound('A plain line.');self.kv.sound('A plain line.')
        self.assertEqual(styles,['Sigh','','Sad']);self.assertEqual(self.web.said.count('A plain line.'),1)
        for junk in (None,{},dict(emotion='unheard of'),'sad'): self.kv.deliver(junk);self.assertIsNotNone(self.kv.sound('A plain line.'))
    def test_long(self):
        self.load();self.kv._synth_and_play(LONG);self.assertGreater(len(self.web.said),2);self.assertEqual(' '.join(self.web.said),LONG)
        self.assertLess(len(self.web.said[0]),60);self.assertEqual(len(self.heard),len(self.web.said))
        n = len(self.web.said);self.kv.sound(LONG);self.assertEqual(len(self.web.said),n)          # the same recording
    def test_ends_with_silence_and_same_loudness(self):
        self.load();x,rate = self.kv.sound('Hello, this is me.');self.assertEqual(rate,24000);self.assertFalse(np.any(x[-4700:]));self.assertAlmostEqual(float(abs(x).max()),.85,2)

class Health(Base):
    def test_phone_keeps_the_normal_voice(self):
        """The health log speaks through here on the phone."""
        self.load();voice = SimpleNamespace(service='',key=None,fish=False,private=False)
        got = phone.mouth.sound(phone.mouth.epoch,voice,'The timer is running.',True,'en')
        self.assertTrue(got);self.assertEqual((self.normal,self.web.said),(['The timer is running.'],[]))
    def test_pc_does_not_come_here(self):
        """On the PC it goes straight to the voice in voice.py, also while a line is being made."""
        self.load();self.web.wait = 2;t = threading.Thread(target=self.kv._synth_and_play,args=('Something long.',));t.start();until(lambda:self.web.said)
        import queue
        voice = SimpleNamespace(quiet=False,output=True,epoch=1,audio=queue.Queue(),interrupt_speech=gate.stop)
        begun = time.monotonic();P('seizure_tracker').speak(SimpleNamespace(voice=voice,task=None),'Timer started.');self.assertLess(time.monotonic()-begun,.1)
        self.assertEqual(voice.audio.get_nowait()[1],'Timer started.');t.join(1);self.assertEqual((self.heard,self.normal),([],[]))

SAID = dict(lumi=['Switch to Lumi Spark','switch to lumi spark.','Hey Maya, switch to Lumi Spark','Maya, change to Loomy Spark please','use Lumie Spark','switch to lumi','change your voice to Lumi Spark','switch to the Lumi Spark voice','can you switch to Lumi Spark','turn on Lumi Sparks'],
    normal=['Switch to your normal voice','reset your voice','Reset your voice please','hey maya, switch back to your normal voice','go back to your old voice','use your normal voice','turn off Lumi Spark','stop using Lumi Spark','change back to your usual voice'],
    ask=['Which voice are you using?','what voice is this','which voice are you using right now','Maya, which voice are you using'])
NOT = ['reset my brain','switch brain to gemma','switch to gemma','switch to Maya 3','switch to Maya Classic','which brain are you using','which Maya are you?','switch to beast mode','tell me about Lumi Spark','I like your voice','do not switch to Lumi Spark',
    'my voice is gone','start a voice recording','she had a seizure','seizure started','seizure stopped','why did you switch to Lumi Spark','light the spark','emergency stop','stop','lower your voice']
class Commands(unittest.TestCase):
    def test_said(self):
        for want,lines in SAID.items():
            for s in lines:
                with self.subTest(s): self.assertEqual(agent.direct(s),('switch_voice',dict(which=want)))
    def test_not(self):
        for s in NOT:
            with self.subTest(s): self.assertNotEqual((agent.direct(s) or ('',))[0],'switch_voice')
        self.assertEqual(agent.direct('reset my brain')[0],'reset_default_brain');self.assertEqual(agent.direct('switch to Maya 3')[0],'switch_maya')
    def test_nobody_else_can(self):
        """No model may choose it, so nothing that a viewer writes can lead to it."""
        self.assertIn('switch_voice',team.HIDDEN);self.assertIn('switch_voice',armory.INSIDE)

if __name__=='__main__':
    unittest.main()
