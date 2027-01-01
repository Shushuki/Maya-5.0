"""Microsoft voices against a fake server on this PC: requests, sound, privacy, fallback and Norwegian."""
import asyncio
import http.client
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock,MagicMock,Mock,patch
import qwen_tts;qwen_tts.URL=''       # these tests are about the other voices
import numpy  # before sys.modules is patched
import activity,agent,journal,language,main,ms_tts,registry,voice
import test_team

registry.discover()
KEY=dict(key='a'*32,region='norwayeast')

class Fake(BaseHTTPRequestHandler):
    protocol_version='HTTP/1.1'
    def log_message(self,*a): pass
    def do_POST(self):
        s=self.server
        body=self.rfile.read(int(self.headers['Content-Length'])).decode()
        s.got.append((self.path,dict(self.headers),body));s.lines.add(self.client_address)
        if s.status!=200:
            self.send_response(s.status);self.send_header('Content-Length','6');self.end_headers();self.wfile.write(b'secret');return
        self.send_response(200);self.send_header('Transfer-Encoding','chunked');self.end_headers()
        for part in s.parts:
            self.wfile.write(b'%x\r\n%s\r\n'%(len(part),part));self.wfile.flush()
            time.sleep(s.wait)
        self.wfile.write(b'0\r\n\r\n')
        if s.hangup:
            self.close_connection=True

class Base:
    def server(self):
        s=self.srv=ThreadingHTTPServer(('127.0.0.1',0),Fake);s.daemon_threads=True
        s.got,s.lines,s.status,s.parts,s.wait,s.hangup=[],set(),200,[b'\1\2\3',b'\4'*4097],0,False
        threading.Thread(target=s.serve_forever,daemon=True).start()
        self.addCleanup(s.server_close);self.addCleanup(s.shutdown)
        ms_tts.drop();ms_tts._sent.clear();self.addCleanup(ms_tts.drop)
        p=patch.object(ms_tts,'connect',lambda region:http.client.HTTPConnection('127.0.0.1',s.server_port,timeout=3));p.start();self.addCleanup(p.stop)

class Speech(Base,unittest.TestCase):
    def setUp(self): self.server()
    def say(self,text='Hello',lang='en',stopped=lambda:False,write=None):
        out=[]
        ms_tts.play(KEY,text,lang,write or (lambda b:out.append(b) or True),stopped)
        return out
    def test_request(self):
        out=self.say('Tom & Jerry <break/> 5*3 https://x.no/a?b')
        self.assertEqual(sum(map(len,out)),4100);self.assertTrue(all(len(b)%2==0 for b in out))
        path,head,body=self.srv.got[0]
        self.assertEqual((path,head['X-Microsoft-OutputFormat'],head['Ocp-Apim-Subscription-Key']),('/cognitiveservices/v1','raw-24khz-16bit-mono-pcm','a'*32))
        self.assertIn('en-GB-RyanNeural',body);self.assertIn('Tom &amp; Jerry &lt;break/&gt; 5 3',body);self.assertNotIn('x.no',body)
        self.say('Hei på deg','nb')
        self.assertIn('nb-NO-FinnNeural',self.srv.got[1][2]);self.assertIn('Hei på deg',self.srv.got[1][2])
        self.assertEqual(len(self.srv.lines),1)      # one open connection
        import xml.dom.minidom as x;x.parseString(body)
    def test_closed_connection_is_opened_again(self):
        self.srv.hangup=True;self.say();time.sleep(.1);self.say()
        self.assertEqual(len(self.srv.got),2)
    def test_problems(self):
        for status,word in {401:'key and region',429:'free amount',500:'unavailable'}.items():
            self.srv.status=status
            with self.assertRaisesRegex(ms_tts.FishError,word) as e: self.say()
            self.assertNotIn('secret',str(e.exception))
        self.srv.status=200;self.srv.parts=[]
        with self.assertRaisesRegex(ms_tts.FishError,'no sound'): self.say()
        ms_tts._sent.clear();self.srv.parts=[b'12']
        for _ in range(ms_tts.PER_MINUTE): self.say()
        with self.assertRaises(ms_tts.Busy): self.say()
    def test_stop(self):
        self.srv.parts=[b'12']*50;self.srv.wait=.05
        n=[];begin=time.time()
        self.say(stopped=lambda:len(n)>2,write=lambda b:n.append(b) or True)
        self.assertLess(time.time()-begin,1)
        self.srv.wait=0;self.srv.parts=[b'34'];self.assertEqual(self.say(),[b'34'])     # nothing of the old answer is left
    def test_key(self):
        with tempfile.TemporaryDirectory() as d,patch.object(ms_tts,'KEY',Path(d)/'k'):
            self.assertEqual(ms_tts.official(),{});ms_tts.save(**KEY);self.assertEqual(ms_tts.load(),KEY)
        for k,r in ((KEY['key'],'evil.example/x'),('short','norwayeast'),('a'*32+'\r\nX: y','norwayeast')):
            self.assertFalse(ms_tts.check(k,r))

class Speaker(Base,unittest.TestCase):
    def setUp(self):
        self.server();self.events=[]
        self.model=MagicMock();self.model.config.sample_rate=22050;self.model.synthesize.return_value=[SimpleNamespace(audio_int16_bytes=bytes(1024))]
        self.loaded=[]
        for p in (patch.object(ms_tts,'load',return_value=KEY),patch.dict(sys.modules,{'piper':SimpleNamespace(PiperVoice=SimpleNamespace(load=lambda path:self.loaded.append(path) or self.model)),'sounddevice':MagicMock()})):
            p.start();self.addCleanup(p.stop)
        self.v=voice.Voice(lambda k,d:self.events.append((k,d)));self.addCleanup(self.v.close)
        self.v.fish=self.v.output=True
    def wait(self,f):
        end=time.time()+4
        while time.time()<end and not f(): time.sleep(.02)
        self.assertTrue(f(),self.events)
    def test_joined_and_measured(self):
        self.assertEqual(self.v.service,'microsoft')
        self.srv.wait=.15
        for s in ('One.','Two.','Three.'): self.v.speak(s)
        self.wait(lambda:len(self.srv.got)==2 or len([1 for k,_ in self.events if k=='spoken'])==1 and len(self.srv.got)==1)
        time.sleep(.6)
        self.assertLessEqual(len(self.srv.got),2)
        self.assertEqual(''.join(b[2] for b in self.srv.got).count('One.')+''.join(b[2] for b in self.srv.got).count('Three.'),2)
        self.assertTrue([d for k,d in self.events if k=='spoken' and d.startswith('en / first sound after')])
    def test_private_stays_here(self):
        self.v.speak_local('Mail from the clinic')
        self.wait(lambda:self.model.synthesize.called);self.assertEqual(self.srv.got,[]);self.wait(lambda:('spoken','en / local voice') in self.events)
        self.v.private=True;self.v.speak_local('Mail from the clinic')
        self.wait(lambda:self.srv.got);self.assertIn('clinic',self.srv.got[0][2])
        self.srv.got.clear();self.v.fish=False;self.v.speak_local('x');self.v.speak('y');time.sleep(.7);self.assertEqual(self.srv.got,[])
    def test_public_and_private_are_not_joined(self):
        self.srv.wait=.1
        self.v.speak('Public one.');self.v.speak_local('Private one.');self.v.speak('Public two.')
        self.wait(lambda:len(self.srv.got)==2 and self.model.synthesize.called)
        self.assertNotIn('Private',str(self.srv.got))
    def test_fallback(self):
        self.srv.status=401;self.v.speak('Hello')
        self.wait(lambda:self.model.synthesize.called)
        self.assertFalse(self.v.fish);self.assertTrue([d for k,d in self.events if k=='fishFallback'])
    def test_norwegian_without_local_voice(self):
        self.v.speak_local('Hemmelig','nb');self.wait(lambda:self.model.synthesize.called)
        self.assertIn('on the page',self.model.synthesize.call_args.args[0]);self.assertIn(('spoken','nb / no local voice for this language'),self.events);self.assertEqual(self.srv.got,[])

class Edge(unittest.TestCase):
    """edge-tts and the MP3 decoder are stand-ins here: a piece b'mp3:x' becomes the sound b'xx'."""
    def setUp(self):
        t=self;self.asked=[];self.pieces=[b'mp3:a',b'mp3:b'];self.errors=[];self.wait=0;self.closed=0
        class Communicate:
            def __init__(self,text,voice,**kw): t.asked.append((text,voice,kw))
            async def stream(self):
                try:
                    if t.errors: raise t.errors.pop(0)
                    for x in t.pieces:
                        await asyncio.sleep(t.wait);yield dict(type='audio',data=x)
                        yield dict(type='SentenceBoundary',text='')
                finally: t.closed+=1
        frame=lambda b:SimpleNamespace(to_ndarray=lambda:SimpleNamespace(tobytes=lambda:b))
        codec=SimpleNamespace(parse=lambda d:[d[4:]] if d else [],decode=lambda p:[frame(p*2)] if p else [frame(b'zz')])
        av=SimpleNamespace(CodecContext=SimpleNamespace(create=lambda *a:codec),AudioResampler=lambda **k:SimpleNamespace(resample=lambda f:[f]),
            open=lambda f,format:__import__('contextlib').nullcontext(SimpleNamespace(decode=lambda audio:[frame(b'whole:'+f.read())])))
        p=patch.dict(sys.modules,{'edge_tts':SimpleNamespace(Communicate=Communicate),'av':av});p.start();self.addCleanup(p.stop)
        ms_tts._failed=0
    def say(self,text='Hello',lang='en',stopped=lambda:False,write=None):
        out=[];ms_tts.play(dict(edge=True),text,lang,write or (lambda b:out.append(b) or True),stopped);return b''.join(out)
    def test_voices(self):
        self.assertEqual(self.say('Hello *there* https://x.no/a'),b'aabbzz')
        text,name,kw=self.asked[0]
        self.assertEqual((name,kw['rate']),('en-GB-RyanNeural','+4%'));self.assertNotIn('x.no',text);self.assertNotIn('*',text)
        self.say('Hei','nb');self.assertEqual(self.asked[1][1],'nb-NO-FinnNeural')
        self.assertEqual(self.closed,2);self.say('**');self.assertEqual(len(self.asked),2)
    def test_tries_again_then_gives_up(self):
        self.errors=[OSError()];self.assertEqual(self.say(),b'whole:mp3:amp3:b')
        for n in range(3):
            self.errors=[OSError(),OSError()]
            with self.assertRaises(ms_tts.FishError) as e: self.say()
            self.assertEqual(isinstance(e.exception,ms_tts.Busy),n<2)
    def test_stop_while_waiting(self):
        self.wait=5;n=[];begin=time.time()
        self.say(stopped=lambda:n.append(1) or len(n)>3);self.assertLess(time.time()-begin,1);self.assertEqual((ms_tts._failed,self.closed),(0,1))
    def test_never_fish(self):
        with patch.object(ms_tts,'official',return_value={}),patch('importlib.util.find_spec',return_value=object()),patch.object(voice,'read_key',return_value='fishkey') as fish:
            v=voice.Voice(lambda *a:None);v.close()
            self.assertEqual((v.service,v.key),('microsoft',dict(edge=True)));fish.assert_not_called()

class Norwegian(unittest.IsolatedAsyncioTestCase):
    run_team=test_team.Team.run_team
    def setUp(self):
        d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup)
        p=patch.object(activity,'DB',Path(d.name)/'log.db');p.start();self.addCleanup(p.stop)
    async def ask(self,text,memory,*answers):
        self.payloads=[];steps=iter(answers)
        async def model(payload):
            self.payloads.append(payload);yield {'content':next(steps)}
        self.emit=AsyncMock();self.cloud=Mock();self.local=Mock()
        with patch('agent.chat',model):
            await agent.answer(text,[],self.emit,self.cloud,AsyncMock(),self.local,memory)
        return ''.join(c.args[1] for c in self.emit.await_args_list if c.args[0]=='token')
    async def test_phrase(self):
        self.assertEqual(await self.ask('Hey Maya, say good morning in Norwegian',{},'God morgen'),'God morgen')
        self.cloud.assert_called_once_with('God morgen',lang='nb');self.local.assert_not_called()
        self.assertNotIn('tools',self.payloads[0])
    async def test_quick_answer(self):
        import quick
        async def model(payload):
            self.payloads.append(payload)
            for part in self.reply: yield {'content':part}
        async def ask(q,reply,memory,history):
            self.payloads=[];self.reply=reply;self.emit=AsyncMock();self.cloud=Mock();self.local=Mock()
            with patch('agent.chat',model): await agent.answer(q,history,self.emit,self.cloud,AsyncMock(),self.local,memory)
            return ''.join(c.args[1] for c in self.emit.await_args_list if c.args[0]=='token')
        memory,history={},[]
        self.assertEqual(await ask('Tell me something about Norway',['Norway',' has fjords, Sir.',' It is',' long.'],memory,history),'Norway has fjords, Sir. It is long.')
        self.assertEqual([c.args[0].strip() for c in self.cloud.call_args_list if c.args[0].strip()],['Norway has fjords, Sir.','It is long.'])
        self.assertEqual((len(self.payloads),self.payloads[0]['tools'],len(history)),(1,[],2))
        # Unsure: nothing of it is shown, and the normal way takes over
        said=await ask('Who is Ola Testmann',['LOOK','UP'],{},[])
        self.assertNotIn('LOOK',said.split('LOOKUP')[0]);self.assertEqual(len(self.payloads)>1,True)
        self.assertIn('quick answer / looking it up instead',str(activity.recent()))
    async def test_thank_you_is_not_a_task(self):
        import quick
        history,memory=[],{}
        self.assertIn('It is ',await self.ask('What time is it?',memory));last=memory['#last']
        for x in ('Thank you.','Thanks, Maya!','Okay, thank you so much','Hey Maya, thank you','Good job.','Hello','Good night, Maya','Never mind.','How are you?'):
            said=await self.ask(x,memory)                       # no answers are scripted, so any model call would fail
            self.assertTrue(said.endswith(('.','?')) and 'It is ' not in said,x);self.assertEqual(self.payloads,[],x)
            self.cloud.assert_called_once()
        self.assertEqual(memory['#last'],last)                  # "say that in Norwegian" still means the real answer
        self.assertRegex(await self.ask('good night',memory),'(?i)night|sleep|dream');self.assertRegex(await self.ask('bye',memory),'Bye|Until|Okay|See you')
        for x in ('thank you letter ideas','what is good','hello world in python','nice restaurants nearby','is it okay','write a thank you note'):
            self.assertIsNone(quick.polite(x),x)
    async def test_clock_only_when_asked(self):
        names=lambda q,bot='jarvis':{t['function']['name'] for t in agent.Turn(q,None,None,{}).specs(__import__('team').BOTS[bot],(bot,))}
        self.assertNotIn('local_time',names('That was a lovely answer'));self.assertNotIn('home_weather',names('That was a lovely answer'))
        self.assertIn('local_time',names('How long until noon, by the clock'));self.assertIn('home_weather',names('Do I need a coat, is it cold'))
    async def test_are_you_sure(self):
        async def found(query): return 'Vinnufossen 845 m'
        o=registry.tools['web_search'];memory={'#last':('Vettisfossen is the tallest.',False,False),'#asked':'tallest waterfall'}
        with patch.dict(registry.tools,web_search=(o[0],o[1],found)):
            said=await self.run_team('Are you sure?',[('research',test_team.use('web_search',query='tallest waterfall Norway')),('research','No, it is Vinnufossen, 845 m.')],memory=memory)
        self.assertIn('Vinnufossen',said);self.assertIn('Vettisfossen',str(self.payloads[0]))
        said=await self.ask('are you sure?',{'#last':('Mail from the clinic',True,True),'#asked':'x'})
        self.assertIn('nothing to look up',said);self.assertEqual(self.payloads,[])
    def test_what_is_quick(self):
        import quick
        for x in ('Tell me something about Norway','why is the sky blue?','tell me a joke','What is a black hole?','who was Edvard Grieg','explain how a diesel engine works','how do vaccines work'):
            self.assertTrue(quick.fits(x),x)
        for x in ('What is the tallest waterfall in Norway','how tall is Galdhøpiggen','what is the latest news','who is the prime minister of Norway','what is the price of ETS 2','what is on my screen','why is my pc slow','what is the best build for a mage in wow',
                  'tell me about new trucks in Euro Truck Simulator','what is the weather in Oslo','what are the opening hours of Kiwi','look up black holes','what time does it close today','open wikipedia','how much is a tesla','what are you doing'):
            self.assertFalse(quick.fits(x),x)
        self.assertFalse(quick.fits('What does this error mean?'));self.assertFalse(quick.fits('How do I park?',playing=True));self.assertTrue(quick.fits('tell me a joke',playing=True))
        self.assertTrue(quick.doubts('Are you sure about that?') and quick.doubts('look it up') and not quick.doubts('look up black holes') and not quick.doubts('is that true for cats'))
    def test_time_wording(self):
        import routing
        for x in ('what time is it?','whats the time','What is the clock?','what time it is','tell me the time','What time is it now?',"what's time is it"):
            self.assertEqual((routing.direct(x) or ('',))[0],'local_time',x)
        for x in ('time','what is time travel','what is the clock speed of my cpu'):
            self.assertNotEqual((routing.direct(x) or ('',))[0],'local_time',x)
    async def test_question(self):
        said=await self.ask('What time is it in Norwegian?',{},'Klokken er noe.')
        self.assertEqual(said,'Klokken er noe.');self.cloud.assert_called_once_with('Klokken er noe.',lang='nb')
        self.assertRegex(self.payloads[0]['messages'][1]['content'],r'It is \d\d:\d\d')
    async def test_again_keeps_private_things_private(self):
        memory={}
        self.assertIn('nothing to repeat',await self.ask('say that in Norwegian',memory))
        memory['#last']=('Mail from the clinic at 14:00.',True,True)
        row=journal.Record('x','typed');token=journal.current.set(row)
        try: said=await self.ask('Say it again in Norwegian',memory,'E-post fra klinikken klokken 14:00.')
        finally: journal.current.reset(token)
        self.assertIn('klinikken',said);self.cloud.assert_not_called();self.local.assert_called_once()
        self.assertTrue(row.calendar)
        self.assertIn('could not translate',await self.ask('in Norwegian please',memory,'Klokken 17:30.'))
    def test_wording(self):
        for s,want in {'say that in Norwegian':('again',''),'In Norwegian, please':None,'in norwegian':('again',''),'repeat it in norsk':('again',''),'translate that to Norwegian':('again',''),
            'translate I am late to Norwegian':('text','I am late'),'how do you say thank you in Norwegian':('text','thank you'),"what's the Norwegian word for squirrel":('text','squirrel'),
            'read the first mail in Norwegian':('run','read the first mail'),'what is on my calendar tomorrow in Norwegian':('run','what is on my calendar tomorrow')}.items():
            if want: self.assertEqual(language.parse(s),want,s)
        for s in ('open wikipedia in Norwegian','search for news in Norwegian','put lesson in Norwegian on my calendar friday','what is the tallest mountain in Norway','type hello in Norwegian'):
            self.assertIsNone(language.parse(s),s)

if __name__=='__main__':
    unittest.main()
