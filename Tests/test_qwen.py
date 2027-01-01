"""The local Qwen3-TTS voice against a small server on this PC: sound, Stop, waiting, fallback to Piper and privacy."""
import json
import queue
import socket
import sys
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from types import SimpleNamespace
from unittest.mock import MagicMock,patch
import numpy  # before sys.modules is patched
import ms_tts,qwen_tts,voice

class Fake(BaseHTTPRequestHandler):
    protocol_version='HTTP/1.1'
    def log_message(self,*a): pass
    def do_POST(self):
        s=self.server;data=json.loads(self.rfile.read(int(self.headers['Content-Length'])));s.got.append((self.path,data))
        if s.strict and 'stream' in data or s.status!=200:
            self.send_response(422 if s.status==200 else s.status);self.send_header('Content-Length','2');self.end_headers();self.wfile.write(b'no');return
        if s.silent: s.silent.wait(20)
        self.send_response(200);self.send_header('Content-Type',s.kind);self.send_header('Transfer-Encoding','chunked')
        if s.rate: self.send_header('X-Audio-Sample-Rate',str(s.rate))
        self.end_headers()
        try:
            for part in s.parts:
                self.wfile.write(b'%x\r\n%s\r\n'%(len(part),part));self.wfile.flush();time.sleep(s.wait)
            if s.breaks: self.close_connection=True;self.connection.shutdown(socket.SHUT_RDWR);return
            self.wfile.write(b'0\r\n\r\n')
        except OSError: s.gone.set()

class Base(unittest.TestCase):
    def setUp(self):
        s=self.srv=ThreadingHTTPServer(('127.0.0.1',0),Fake);s.daemon_threads=True
        s.got,s.parts,s.wait,s.status,s.kind,s.rate,s.strict,s.silent,s.breaks,s.gone=[],[b'\1\2\3',b'\4'*8001],0,200,'audio/pcm',0,False,None,False,threading.Event()
        threading.Thread(target=s.serve_forever,daemon=True).start();self.addCleanup(s.server_close);self.addCleanup(s.shutdown)
        p=patch.multiple(qwen_tts,URL=f'http://localhost:{s.server_port}/v1/audio/speech',VOICE='jarvis',_up=None,_looked=-99,_speed=None,_plain_body=False,rate=24000,first=None);p.start();self.addCleanup(p.stop)

class Client(Base):
    def say(self,text='Hello Sir',lang='en',stopped=lambda:False,write=None):
        out=[];qwen_tts.play(text,lang,write or (lambda b:out.append(b) or True),stopped);return out
    def test_request_and_sound(self):
        out=self.say('See *this* https://x.no/a');self.assertEqual(sum(map(len,out)),8004);self.assertTrue(all(len(b)%2==0 for b in out))
        path,data=self.srv.got[0];self.assertEqual(path,'/v1/audio/speech');self.assertEqual((data['voice'],data['response_format'],data['stream']),('jarvis','pcm',True));self.assertNotIn('x.no',data['input'])
        self.srv.rate=48000;self.say();self.assertEqual(qwen_tts.rate,48000)
    def test_server_that_dislikes_streaming_words(self):
        self.srv.strict=True;self.assertTrue(self.say());self.assertNotIn('stream',self.srv.got[1][1]);self.say();self.assertEqual(len(self.srv.got),3)      # remembered
    def test_stop_while_waiting_and_playing(self):
        self.srv.silent=threading.Event();self.addCleanup(self.srv.silent.set);t=time.perf_counter()
        self.say(stopped=lambda:time.perf_counter()-t>.3);self.assertLess(time.perf_counter()-t,.6)        # no first sound yet
        self.srv.silent=None;self.srv.parts,self.srv.wait=[b'\1'*9600]*200,.02;heard=[];t=time.perf_counter()
        self.say(write=lambda b:heard.append(b) or True,stopped=lambda:len(heard)>3);self.assertLess(time.perf_counter()-t,1);self.assertTrue(self.srv.gone.wait(3))     # the server is told to stop too
    def test_off_costs_nothing_the_second_time(self):
        with socket.socket() as s: s.bind(('127.0.0.1',0));port=s.getsockname()[1]
        qwen_tts.URL=f'http://localhost:{port}/x';t=time.perf_counter()
        with self.assertRaises(qwen_tts.Offline): self.say()
        self.assertLess(time.perf_counter()-t,2.5);t=time.perf_counter()
        for _ in range(20):
            with self.assertRaises(qwen_tts.Offline): self.say()
        self.assertLess(time.perf_counter()-t,.1);self.assertFalse(qwen_tts.ready())
        qwen_tts.URL=f'http://localhost:{self.srv.server_port}/v1/audio/speech';qwen_tts._looked=-99;qwen_tts.look_later()
        for _ in range(50):
            if qwen_tts._up: break
            time.sleep(.05)
        self.assertTrue(qwen_tts.ready());self.assertTrue(self.say())                                     # back without a restart
    def test_answers_that_are_no_voice(self):
        for kw,word in ((dict(status=404),'QWEN_TTS_VOICE'),(dict(status=503),'loading'),(dict(kind='application/json'),'instead of pcm'),(dict(kind='audio/mpeg'),'instead of pcm'),(dict(parts=[b'RIFF'+bytes(9000)]),'wav instead'),(dict(parts=[]),'no sound'),(dict(breaks=True),'broke')):
            qwen_tts._up=None
            with patch.multiple(self.srv,**kw),self.assertRaisesRegex(qwen_tts.QwenError,word): self.say()
        with patch.object(qwen_tts,'PATIENCE',.2):
            self.srv.silent=threading.Event();self.addCleanup(self.srv.silent.set)
            with self.assertRaisesRegex(qwen_tts.QwenError,'does not answer'): self.say()
    def test_only_this_pc(self):
        for url in ('http://192.168.1.9:8000/v1','https://localhost/v1','http://localhost.evil.com/x','http://user@localhost/x','ftp://localhost/x','nonsense',''):
            qwen_tts.URL=url;self.assertFalse(qwen_tts.ready(),url)
            with self.assertRaises(qwen_tts.QwenError): self.say()
        self.assertEqual(self.srv.got,[])
    def test_slow_server_is_buffered(self):
        self.assertEqual(qwen_tts._hold('Hello'),.12);qwen_tts._speed=2;self.assertEqual(qwen_tts._hold('x'*300),.12);qwen_tts._speed=.5
        self.assertGreater(qwen_tts._hold('x'*150),5)
        self.srv.parts,self.srv.wait=[b'\1'*4800]*20,.01;first=[]
        self.say('x'*30,write=lambda b:first.append(len(b)) or True);self.assertGreater(first[0],48000)       # more than a second first

def devices(piper=None):
    """No real voice model and no real loudspeaker."""
    box=MagicMock();box.PiperVoice.load.return_value=piper;out=MagicMock()
    return patch.dict(sys.modules,{'piper':box,'sounddevice':SimpleNamespace(RawOutputStream=out)}),out

class Speaker(Base):
    def run_voice(self,lang='en',playing_breaks=False,cloud=False,ends=1):
        events=[];done=threading.Event();ended=[]
        def post(k,v):
            events.append((k,v))
            if k=='playing' and not v:
                ended.append(1);len(ended)>=ends and done.set()
        self.piper=MagicMock();self.piper.config.sample_rate=22050;self.piper.synthesize.return_value=[SimpleNamespace(audio_int16_bytes=bytes(1024))]
        mods,self.out=devices(self.piper)
        with patch.object(voice,'read_key',return_value=''),mods:
            v=voice.Voice(post);self.addCleanup(v.close);v.output=True;v.speak_local('Private answer.',lang);self.assertTrue(done.wait(6));v.close()
        return events
    def test_local_is_qwen(self):
        self.srv.parts=[b'\0\x20'*6000];events=self.run_voice();self.piper.synthesize.assert_not_called()
        self.assertTrue([v for k,v in events if k=='spoken' and v.startswith('en / Qwen3 local / first sound')]);self.assertEqual(self.out.call_args.kwargs['samplerate'],24000)
        self.assertGreater(max(v for k,v in events if k=='level'),.5);self.assertEqual(self.srv.got[0][1]['input'],'Private answer.')
    def test_piper_when_off_and_no_repeat(self):
        self.srv.status=503;events=self.run_voice();self.piper.synthesize.assert_called_once();self.assertIn(('spoken','en / local voice'),events)
        self.srv.status=200;qwen_tts._up=None;self.srv.breaks=True;self.srv.parts=[bytes(9000)];self.run_voice();self.piper.synthesize.assert_not_called()      # half was heard already
    def test_norwegian_as_before(self):
        with patch.object(voice,'VOICE',voice.VOICE.parent/'none.onnx'): events=self.run_voice('nb')
        self.assertEqual(self.srv.got,[]);self.assertIn(('spoken','nb / no local voice for this language'),events);self.piper.synthesize.assert_called_once()
    def test_stop_at_once(self):
        self.srv.parts,self.srv.wait=[bytes(9600)]*200,.02;playing=threading.Event();quiet=threading.Event()
        def post(k,v):
            if k=='playing': (playing if v else quiet).set()
        mods,out=devices()
        with patch.object(voice,'read_key',return_value=''),mods:
            v=voice.Voice(post);v.output=True;v.speak('A long story.');self.assertTrue(playing.wait(4));t=time.perf_counter();v.stop();self.assertTrue(quiet.is_set())          # the page knows at once
            while not out.return_value.abort.called and time.perf_counter()-t<2: time.sleep(.002)
            self.assertLess(time.perf_counter()-t,.1)
            out.return_value.abort.assert_called_once();v.close()

if __name__=='__main__':
    unittest.main()
