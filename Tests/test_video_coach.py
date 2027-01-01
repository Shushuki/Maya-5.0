"""Recordings: times, writing down, chapters, questions afterwards, dropped files and the cloud. The speech model, the language model and the websites are stand-ins."""
import asyncio
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest.mock import AsyncMock,Mock,patch
import numpy as np
import eyes,gcal,hearing,memory,recorder,registry,routing,tasks,team
import test_visual
visual = test_visual.visual
coach = sys.modules['jarvis_plugin_video_coach']
ROWS = [(0,6,'Welcome, this is about the new camera for trucks.'),(65,72,'It sees the blind spot, um, on both sides.'),(130,138,'The cost is ninety dollars a month, you know, with support.'),
        (200,206,'Can Bob send the contract on Friday?'),(260,266,'Yes, um, I will send it on Friday.')]
seg = lambda a,b,text,silent=.1,sure=-.3:types.SimpleNamespace(start=a,end=b,text=' '+text,no_speech_prob=silent,avg_logprob=sure)

def recording(**kw):
    return dict(dict(name='sales call.mp4',path=Path('/nowhere/recording.mp4'),film=True,length=270,rows=list(ROWS),seen=[],summary='They discuss a truck camera and its price.',chapters=[dict(at=0,title='The camera',text='Welcome'),dict(at=130,title='Pricing',text='The cost')],
        actions=['Send the contract on Friday'],pace=coach.pace(ROWS),coach='',note='',words=40,when=time.time()),**kw)

class Base(test_visual.Base):
    def setUp(self):
        super().setUp()
        self.told = []
        async def tell(text): self.told.append(text)
        for p in (patch.object(memory,'media',None),patch.multiple(coach,job=None,served=None,host=None,GEMINI_API_KEY='',OPENAI_API_KEY='',_folders=[]),patch.object(coach.activity,'event'),patch.object(eyes,'pending',None),
                  patch.object(gcal,'tell',tell),patch.object(team,'game',None),patch.object(team,'gaming',False)):
            p.start();self.addCleanup(p.stop)
        self.addCleanup(coach.sweep)
    def model(self,*answers):
        """The language model fills in these forms, one after another."""
        ask = patch.object(tasks,'ask_json',AsyncMock(side_effect=list(answers)))
        self.ask = ask.start();self.addCleanup(ask.stop)
    async def done(self):
        await coach.job['task']
    def cards(self):
        return [d for k,d in self.sent if k=='visualizer']

class Times(unittest.TestCase):
    def test_stamps(self):
        self.assertEqual([hearing.mmss(x) for x in (0,5.9,65,600,3599.9,3600,3725,-2)],['00:00','00:05','01:05','10:00','59:59','1:00:00','1:02:05','00:00'])
        self.assertEqual([coach.seconds(x) for x in ('01:05','[12:30]','1:02:05','75:10','5','1:75','abc',None)],[65,750,3725,4510,None,None,None,None])

    def test_only_real_moments(self):
        """A small model invents times. Only what is near a real line counts, and then the time of that line."""
        self.assertEqual([coach.real(x,ROWS) for x in ('02:10','02:12','02:20','01:40','09:00','x')],[130,130,130,None,None,None])
        found = coach.chapters([dict(at='02:11',title='Pricing.'),dict(at='00:00',title='The camera'),dict(at='02:10',title='Again'),dict(at='44:00',title='Invented'),dict(at='01:05',title=''),'x'],ROWS)
        self.assertEqual([(c['at'],c['title']) for c in found],[(0,'The camera'),(130,'Pricing')])
        self.assertTrue(found[1]['text'].startswith('The cost is'))

    def test_pace(self):
        got = dict(coach.pace(ROWS))
        self.assertIn('words a minute',got['Pace'])
        self.assertTrue(got['Filler words'].startswith('3,') and '"um"' in got['Filler words'],got)
        self.assertEqual((got['Longest pause'],got['Questions asked']),('62 seconds, at 02:18','1'))
        self.assertEqual(coach.pace(ROWS[:1]),[])

class Listening(unittest.TestCase):
    def test_written_down(self):
        """A long recording goes in pieces, and the times go on over the pieces."""
        sound = np.full(1500*16000,3000,np.int16)
        sound[590*16000:591*16000] = 0                                           # a quiet moment, where it may be cut
        sizes,where = [],[]
        def transcribe(part,**kw):
            sizes.append((len(part)/16000,part.dtype,kw['language']))
            return iter([seg(1,4,'Hello there.'),seg(5,6,'Noise',silent=.9),seg(7,9,'made up',sure=-2),seg(10,12,'And  more.')]),types.SimpleNamespace(language='no')
        rows,many = hearing.timed(sound,where.append,model=(types.SimpleNamespace(transcribe=transcribe),True))
        self.assertTrue(many)
        self.assertEqual([x[2] for x in sizes],[None,'no','no'])                 # the language of the start is kept
        self.assertTrue(590<=sizes[0][0]<=591)
        self.assertAlmostEqual(sum(x[0] for x in sizes),1500)
        self.assertEqual(sizes[0][1],np.float32)
        self.assertEqual([t for _,_,t in rows[:2]],['Hello there.','And more.'])
        self.assertAlmostEqual(rows[2][0],sizes[0][0]+1)
        self.assertEqual(where,sorted(where))
        with self.assertRaises(hearing.Stop):
            hearing.timed(sound,None,lambda:True,(types.SimpleNamespace(transcribe=transcribe),False))

    def test_which_model(self):
        made = []
        def whisper(name,**kw):
            made.append(name)
            if name=='small': raise OSError('not here')
            return name
        with patch.dict(sys.modules,faster_whisper=types.SimpleNamespace(WhisperModel=whisper)),patch.object(hearing,'chosen',lambda:'small.en'),patch.dict(os.environ,MEDIA_WHISPER=''):
            self.assertEqual(hearing.long_model(),('small.en',False))
            os.environ['MEDIA_WHISPER'] = 'medium'
            self.assertEqual(hearing.long_model(),('medium',True))

    @unittest.skipUnless(shutil.which('ffmpeg'),'needs ffmpeg')
    def test_real_files(self):
        with tempfile.TemporaryDirectory() as d:
            for name,extra in (('a.mp4',['-f','lavfi','-i','testsrc=s=160x90:r=10:d=4','-c:a','aac']),('b.mkv',['-f','lavfi','-i','testsrc=s=160x90:r=10:d=4']),('c.mp3',[]),('d.wav',[])):
                path = Path(d)/name
                subprocess.run(['ffmpeg','-loglevel','error','-f','lavfi','-i','sine=f=440:d=4',*extra,str(path)],check=True)
                samples = coach.sound(path,d)
                self.assertAlmostEqual(len(samples)/16000,4,delta=.2)
                self.assertGreater(int(abs(samples[8000:16000].astype(int)).max()),1000)
                if name[0] in 'ab':
                    self.assertEqual([round(t,1) for t,_ in coach.stills(path,4,2)],[1.0,3.0])
                del samples
            silent = Path(d)/'e.mp4'
            subprocess.run(['ffmpeg','-loglevel','error','-f','lavfi','-i','testsrc=s=160x90:r=10:d=1',str(silent)],check=True)
            with patch.dict(sys.modules,{'faster_whisper':types.ModuleType('x'),'faster_whisper.audio':types.SimpleNamespace(decode_audio=Mock(side_effect=IndexError))}),self.assertRaisesRegex(RuntimeError,'sound'):
                coach.sound(silent,d)
            out,kind = coach.small(Path(d)/'a.mp4',d,2)
            self.assertEqual((kind,out.suffix),('mp3','.mp3'))

DIGEST = dict(summary='They discuss a camera for trucks. It costs 90 dollars. It weighs 77 kilos.',chapters=[dict(at='00:00',title='The camera'),dict(at='02:10',title='Pricing')],actions=['Send the contract on Friday'])
class Work(Base):
    async def drop(self,name='sales call.mp4',data=b'film',size=None):
        async def pieces():
            yield data[:2]
            yield data[2:]
        return await coach.receive(name,len(data) if size is None else size,pieces())

    async def test_whole_way(self):
        with patch.object(coach,'sound',lambda p,f:np.zeros(270*16000,np.int16)),patch.object(hearing,'timed',lambda s,heard,stop:(heard(100),time.sleep(.1),(ROWS,True))[2]),patch.object(coach,'watch',AsyncMock(return_value=[(135,'A slide with prices')])):
            self.model(DIGEST,dict(summary='They discuss a camera for trucks.'))
            self.assertEqual(await self.drop('C:\\Users\\robin\\sales call.mp4'),(200,dict(ok=True)))
            path = coach.served['path']
            self.assertEqual(path.read_bytes(),b'film')
            self.assertEqual((await self.drop())[0],409)                         # one at a time
            self.assertIn('still busy',await coach.ask_about_last_video('what is it about'))
            await self.done()
        m = memory.media
        self.assertEqual((m['name'],m['rows'],[c['title'] for c in m['chapters']]),('sales call.mp4',ROWS,['The camera','Pricing']))
        self.assertIn('[02:10] The cost is ninety',self.ask.await_args_list[0].args[1])
        self.assertIn('A slide with prices',self.ask.await_args_list[1].args[1])
        cards = self.cards()
        self.assertTrue(cards[0]['loading'] and any('01:40 of 04:30' in c['text'] for c in cards),[c['text'] for c in cards])
        self.assertEqual(len({c['id'] for c in cards}),1)
        self.assertEqual((cards[-1]['loading'],cards[-1]['chapters'][1]['stamp'],cards[-1]['key']),(False,'02:10',coach.served['key']))
        self.assertNotIn('nowhere',json.dumps(cards[-1]))
        self.assertIn('02:10 The cost is ninety',visual.kept[-1]['text'])         # "save that" keeps all of it
        self.assertEqual(len(self.told),1)
        self.assertIn('I went through sales call',self.told[0])
        self.assertIsNone(coach.job)
        with patch.object(coach,'work',AsyncMock()):
            await self.drop('b.wav')                                             # the copy of the last one is thrown away
        self.assertFalse(path.exists())
        self.assertIsNone(memory.media)

    async def test_what_is_refused(self):
        self.assertEqual((await self.drop('virus.exe'))[0],415)
        self.assertEqual((await self.drop('a.mp4',size=coach.LARGEST+1))[0],413)
        self.assertEqual((await self.drop('a.mp4',size=9))[0],400)               # it broke off half way
        with patch.object(registry,'disabled',{'analyze_media_file'}):
            self.assertEqual((await self.drop())[0],403)
        self.assertFalse(coach._folders or coach.job)

    async def test_stop_and_trouble(self):
        started = asyncio.Event();loop = asyncio.get_running_loop()
        def endless(samples,heard,stopped):
            loop.call_soon_threadsafe(started.set)
            while not stopped(): time.sleep(.01)
            raise hearing.Stop
        with patch.object(coach,'sound',lambda p,f:np.zeros(16000,np.int16)),patch.object(hearing,'timed',endless):
            await self.drop()
            await asyncio.wait_for(started.wait(),3)
            self.assertEqual(routing.direct('stop analyzing the video'),('stop_media_analysis',{}))
            self.assertEqual(await coach.stop_media_analysis(),'Stopped.')
        self.assertEqual((self.cards()[-1:],self.told,coach.job),([],[],None) if not self.cards() else (self.cards()[-1:],[],None))
        self.assertIsNone(visual.current)
        with patch.object(coach,'sound',lambda p,f:np.zeros(16000,np.int16)),patch.object(hearing,'timed',lambda *a:([(0,1,'Hm.')],False)):
            await self.drop('a.mp3')
            await self.done()
            self.assertIn('hardly any speech',self.told[-1])
            self.assertIn('Video-Coach-Setup.cmd',self.told[-1])
            # Robin's log of 22:24: two short videos without talking were only refused. Now he looks at them.
            self.model(dict(summary='A cat jumps on a table. It weighs 9 kilos.'))
            with patch.object(coach,'watch',AsyncMock(return_value=[(1,'A cat on the floor'),(3,'A cat on a table')])):
                await self.drop()
                await self.done()
            m = memory.media
            self.assertEqual((m['summary'],[c['at'] for c in m['chapters']]),('A cat jumps on a table.',[1,3]))
            self.assertIn('comes from its pictures',m['note'])
            self.assertIn('A cat jumps',self.told[-1])
            with patch.object(coach,'watch',AsyncMock(return_value=[])):
                await self.drop()
                await self.done()
            self.assertIn('could not look at its pictures',self.told[-1])

    async def test_long_ones_in_parts(self):
        rows = [(n*10,n*10+9,f'Sentence number {n} about the plan and the budget of the whole project.') for n in range(700)]
        self.model(*[dict(summary=f'Part {n}.' if n<1 else 'More about the plan.',chapters=[dict(at=hearing.mmss(n*2500),title=f'Topic {n}')],actions=[]) for n in range(3)],dict(summary='A long plan.'))
        text,found,_,share = await coach.digest('x',rows,[])
        self.assertEqual((text,[c['at'] for c in found],share),('A long plan.',[0,2500,5000],1))
        self.assertTrue(all(len(c.args[1])<coach.PART+300 for c in self.ask.await_args_list))

class Questions(Base):
    async def test_when(self):
        memory.keep_media(recording())
        self.model(dict(found=True,answer='They discuss the price, which is ninety dollars a month.',times=['02:10','44:44']))
        self.assertEqual(await coach.ask_about_last_video('At what timestamp did we discuss pricing?'),'At 02:10. They discuss the price, which is ninety dollars a month.')
        self.assertIn('[02:10] The cost',self.ask.await_args.args[1])
        self.model(dict(found=True,answer='Somewhere.',times=['59:00']))
        self.assertIn('cannot say at what time',await coach.ask_about_last_video('when did we discuss pricing'))
        self.model(dict(found=False,answer='At 03:00 maybe',times=['02:10']))
        self.assertEqual(await coach.ask_about_last_video('what did they say about whales'),'I did not find that in sales call.')
        self.model(dict(found=True,answer='It costs 90 dollars. It weighs 77 kilos. It has support.',times=[]))
        memory.media['rows'].append((268,269,'So 90 dollars.'))
        self.assertEqual(await coach.ask_about_last_video('what does it cost'),'It costs 90 dollars. It has support.')

    async def test_long_recordings(self):
        """Not everything fits. "Pricing" is found where somebody says "cost"."""
        rows = [(n*10,n*10+9,f'We talk about the weather and the garden, part {n}, and nothing else happens here at all today.') for n in range(600)]
        rows[400] = (4000,4009,'The cost is ninety dollars.')
        memory.keep_media(recording(rows=rows))
        self.model(dict(words=['cost','fee']),dict(found=True,answer='The price.',times=['1:06:40']))
        self.assertEqual(await coach.ask_about_last_video('at what time did we discuss pricing'),'At 1:06:40. The price.')
        self.assertLess(len(self.ask.await_args.args[1]),coach.PART)
        self.assertEqual([r[0]<=4000<=r[1] for r in memory.media_passages('What did it cost?',1)],[True])
        self.assertEqual(memory.media_passages('xylophone'),[])

    async def test_pitch(self):
        memory.keep_media(recording())
        long = 'This camera sees the blind spot of your truck on both sides. '*8
        self.model(dict(text=long),dict(text=long))
        said = await coach.ask_about_last_video('Turn this into a 15-second pitch')
        self.assertIn('at most 36 words',self.ask.await_args_list[0].args[0])
        self.assertLessEqual(len(said.split()),44)
        self.assertTrue(said.endswith('.'))
        self.model(dict(text='Hi Bob, thank you for the talk.'))
        self.assertIn('Hi Bob',await coach.ask_about_last_video('turn it into a short email'))

    async def test_how_did_i_sound(self):
        memory.keep_media(recording())
        said = await coach.ask_about_last_video('How did I sound?')
        self.assertIn('words a minute',said)
        self.assertIn('not judge the tone',said)
        self.assertIsNone(eyes.pending)                                          # without a key nothing is offered
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'r.mp4';path.write_bytes(b'film')
            m = recording(path=path);memory.keep_media(m)
            with patch.object(coach,'GEMINI_API_KEY','secret'),patch.object(coach,'gemini',AsyncMock(return_value='**Good** energy. At 01:05 you say um.')) as sent:
                said = await coach.ask_about_last_video('How did I sound?')
                self.assertTrue(said.endswith('Shall I?') and 'Google Gemini' in said)
                await asyncio.sleep(0);sent.assert_not_awaited()                 # nothing leaves the PC before the yes
                self.assertIn('sending',await eyes.pending['run'](None))
                await asyncio.gather(*coach._running)
                sent.assert_awaited_once()
            self.assertEqual((m['coach'],self.told),('Good energy. At 01:05 you say um.',['Good energy. At 01:05 you say um.']))
            self.assertEqual(self.cards()[-1]['coach'],m['coach'])
            self.assertEqual(await coach.ask_about_last_video('how did I come across'),m['coach'])

    async def test_nothing_yet(self):
        self.assertIn('Drop a video',await coach.ask_about_last_video('what is it about'))

class Cloud(Base):
    def web(self,*answers):
        """aiohttp: the answers in this order, and what was sent."""
        self.calls,rows = [],list(answers)
        class Answer:
            def __init__(self,status,data,headers=None): self.status,self.data,self.headers = status,data,headers or {}
            async def __aenter__(self): return self
            async def __aexit__(self,*a): pass
            async def json(self): return self.data
        def call(verb):
            def go(url,**kw):
                if hasattr(kw.get('data'),'read'): kw['data'] = kw['data'].read()
                self.calls.append((verb,url,kw))
                return Answer(*rows.pop(0))
            return go
        session = types.SimpleNamespace(post=call('POST'),get=call('GET'),delete=call('DELETE'))
        class Session:
            def __init__(self,**k): pass
            async def __aenter__(self): return session
            async def __aexit__(self,*a): pass
        return patch.multiple(coach.aiohttp,ClientSession=Session,ClientTimeout=lambda **k:None,create=True)

    async def test_gemini(self):
        with tempfile.TemporaryDirectory() as d,patch.object(coach,'GEMINI_API_KEY','secret'):
            path = Path(d)/'r.mp4';path.write_bytes(b'film')
            file = dict(name='files/abc',uri='https://x/abc',state='ACTIVE')
            place = {'x-goog-upload-url':coach.GOOGLE+'/upload/1'}
            with self.web((200,{},place),(200,dict(file=file)),(200,dict(candidates=[dict(content=dict(parts=[dict(text='Thinking',thought=True),dict(text='Good energy.')]))])),(200,{})):
                self.assertEqual(await coach.gemini(recording(path=path),d),'Good energy.')
            self.assertEqual([c[0] for c in self.calls],['POST','POST','POST','DELETE'])      # and the copy there is deleted
            self.assertEqual((self.calls[1][2]['data'],self.calls[3][1]),(b'film',coach.GOOGLE+'/v1beta/files/abc'))
            self.assertTrue(all('secret' not in c[1] for c in self.calls))
            self.assertIn('https://x/abc',self.calls[2][2]['data'])
            with self.web((200,{},place),(200,dict(file=file)),(429,{}),(200,{})),self.assertRaisesRegex(RuntimeError,'limit'):
                await coach.gemini(recording(path=path),d)
            self.assertEqual(self.calls[-1][0],'DELETE')
            with self.web((200,{},{'x-goog-upload-url':'https://evil.example/'})),self.assertRaises(RuntimeError):
                await coach.gemini(recording(path=path),d)
            self.assertEqual(len(self.calls),1)

    async def test_openai(self):
        with tempfile.TemporaryDirectory() as d,patch.object(coach,'OPENAI_API_KEY','secret'):
            mp3 = Path(d)/'s.mp3';mp3.write_bytes(b'mp3')
            with patch.object(coach,'small',lambda *a:(mp3,'mp3')),self.web((200,dict(choices=[dict(message=dict(content='Clear voice.'))]))):
                self.assertEqual(await coach.openai(recording(),d),'Clear voice.')
            self.assertEqual(json.loads(self.calls[0][2]['data'])['messages'][0]['content'][1]['input_audio'],dict(data='bXAz',format='mp3'))

class Sentences(Base):
    def test_words(self):
        for s,want in (('watch my latest recording',{}),('analyze this video',{}),('Maya, review the sales call',{}),('analyze the file meeting 12.mp4',dict(file='meeting 12.mp4')),('watch the video called truck camera',dict(file='truck camera'))):
            self.assertEqual(routing.direct(s),('analyze_media_file',want),s)
        with patch.object(sys.modules['jarvis_plugin_video_summary'],'clipboard',lambda:None):
            self.assertEqual(routing.direct('summarize this video')[0],'video_summary')              # a link, when nothing was dropped
        for s in ('when did we discuss the price','how did I sound','turn this into a 15-second pitch'):
            self.assertNotEqual((routing.direct(s) or ('',))[0],'ask_about_last_video',s)
        memory.keep_media(recording())
        for s in ('At what timestamp did we discuss pricing?','how did I sound?','turn this into a 15-second pitch','what did they say about the contract','what is the video about','who mentioned the contract','give me the chapters','summarize this video','how many people talk in the call'):
            self.assertEqual(routing.direct(s),('ask_about_last_video',dict(question=s.strip(' .?!'))),s)
        for s in ('what time is it','what is on my calendar today','when is my next meeting','what did I ask you yesterday','play music','remind me to call Bob at 5','open the webcam','what is on my screen','summarize my mail','stop','call it a day'):
            self.assertNotIn((routing.direct(s) or ('',))[0],('ask_about_last_video','analyze_media_file'),s)
        memory.media['when'] -= 7200
        self.assertNotEqual((routing.direct('how did I sound') or ('',))[0],'ask_about_last_video')
        self.assertEqual(routing.direct('what was said about Bob in the call')[0],'ask_about_last_video')

    async def test_finding(self):
        with tempfile.TemporaryDirectory() as d,patch.object(coach,'places',lambda:[Path(d)]):
            self.assertIn('no recording',await coach.analyze_media_file())
            for n,name in enumerate(('old call.mp3','new talk.mp4','notes.txt')):
                (Path(d)/name).write_bytes(b'x');os.utime(Path(d)/name,(time.time()-100+n,)*2)
            self.assertIn('new talk, from ',await coach.analyze_media_file())
            self.assertIn('old call',await coach.analyze_media_file('call'))
            with patch.object(coach,'work',AsyncMock()) as work:
                self.assertIn('going through it',await eyes.pending['run'](None))
                self.assertEqual(work.await_args.args[0]['path'].name if work.await_args else coach.job['path'].name,'old call.mp3')
                await asyncio.sleep(0)
            self.assertTrue((Path(d)/'old call.mp3').exists())
            coach.sweep()
            self.assertTrue((Path(d)/'old call.mp3').exists())                   # his own file is never thrown away
        self.assertIn('analyze_media_file',registry.PC_ONLY)
        self.assertIn('ask_about_last_video',team.PRIVATE)

if __name__=='__main__':
    unittest.main()
