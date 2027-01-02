"""The private call with the phone. Without a network, a model, a microphone or a real phone: the hearing, the brain and the voice are pretended."""
import asyncio
import contextlib
import json
import struct
import sys
import time
import types
import unittest
from pathlib import Path
from unittest.mock import patch
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [p for p in (str(ROOT/'Source'/'python'),str(ROOT)) if p not in sys.path]
import numpy as np
import companion as c
import companion_ears as ce
import companion_setup as setup

LINE = "I am standing at the checkout and staring at this toaster, and I have decided that it is guilty."
class Net:
    """Says speech for loud steps that are marked with a small trick: the first sample."""
    def __call__(self,frame):
        return 1. if frame[0]>.5 else .1
    def reset(self): pass
def sound(ms,talk=True,loud=.1):
    n = int(ms/ce.MS+.5)
    x = np.tile(np.sin(np.arange(ce.STEP)/3)*loud,(n,1)).astype('float32')
    x[:,0] = .9 if talk else 0
    return list(x)
def feed(e,frames):
    return [row for f in frames for row in e.feed(f)]
names = lambda rows:[n for n,_ in rows]

class Words(unittest.TestCase):
    def test_stop_words(self):
        for t in ('Maya, stop','Maya stop.','stop','Wait','wait a second','Hold on','Maya, listen','Stop talking','One second','stop talking please','hey maya wait','Hang on, the pan','shut up','Mya stop it'):
            self.assertEqual(ce.verdict(t,.5,LINE,ce.PROFILES['finish']),'stop',t)
        for t in ('I put the stop watch there','the bus stop is far','waiter, a beer','listening to music','we can stop at the shop','secondly'):
            self.assertFalse(ce.stops(t),t)
    def test_her_own_voice(self):
        for t in ('staring at this toaster','standing at the checkout and staring','and I have decided that it is guilty','toaster'):
            self.assertEqual(ce.verdict(t,.9,LINE,ce.PROFILES['quiet']),'echo',t)
        self.assertEqual(ce.verdict('I think the toaster is innocent, you are wrong',.9,LINE,ce.PROFILES['kitchen']),'talk')
        self.assertEqual(ce.verdict('stop',.9,'Now stop right there and listen to me',ce.PROFILES['normal']),'echo')
        self.assertEqual(ce.verdict('Maya stop',.9,'Now stop right there and listen to me',ce.PROFILES['normal']),'stop')
    def test_stuck(self):
        self.assertTrue(ce.stuck('Wait '*20))
        self.assertFalse(ce.stuck('wait wait wait') or ce.stuck('I think that we need more garlic and more time'))
    def test_noise_and_nods(self):
        k = ce.PROFILES['kitchen']
        for t,s in (('Thank you.',.5),('you',.5),('',0),('Mm.',.9),('♪♪',.9),('The pan is',.2)):
            self.assertEqual(ce.verdict(t,s,LINE,k),'',t)
        for t in ('yeah','haha','oh okay','no way','right, sure'):
            self.assertEqual(ce.verdict(t,.9,LINE,ce.PROFILES['quiet']),'nod',t)
        self.assertFalse(ce.junk('thank you so much',.9))
    def test_profiles(self):
        t = 'the onions are done now'
        self.assertEqual([k for k,p in ce.PROFILES.items() if ce.verdict(t,.9,LINE,p)=='talk'],['quiet','normal','kitchen','noisy'])
        self.assertEqual([k for k,p in ce.PROFILES.items() if ce.verdict('onions done',.9,LINE,p)=='talk'],['quiet','normal'])
        self.assertLess(ce.tuned('kitchen',5).lead,ce.PROFILES['kitchen'].lead)
        self.assertEqual(ce.tuned('no such',0),ce.PROFILES['normal'])

class Hearing(unittest.TestCase):
    def ears(self,profile='kitchen',speaking=True):
        e = ce.Ears(Net(),profile)
        e.speaking,e.line = speaking,LINE
        feed(e,sound(1000,False,.002))
        return e
    def test_noise_changes_nothing(self):
        e = self.ears()
        self.assertEqual(feed(e,sound(5000,False,.3)),[])
    def test_short_sound_is_read_but_she_stays_loud(self):
        e = self.ears()
        got = names(feed(e,sound(220)+sound(600,False,.002)))
        self.assertEqual(got,['last'])
        self.assertEqual(e.words('',0,True),('',[]))
    def test_quieter_and_back(self):
        e = self.ears()
        got = names(feed(e,sound(700)))
        self.assertEqual(got[:2],['duck','read'])
        self.assertEqual(e.words('',0),('',[]))
        self.assertEqual(names(feed(e,sound(600,False,.002))),['last'])
        self.assertEqual(e.words('',0,True),('',[('back','noise')]))
        self.assertEqual(e.count['false'],1)
    def test_long_noise_gives_up(self):
        e = self.ears()
        got = names(feed(e,sound(9000)))
        self.assertEqual(got.count('duck'),1)
        self.assertEqual(got.count('back'),1)
    def test_real_words_stop_her_and_the_sentence_goes_on(self):
        e = self.ears()
        feed(e,sound(900))
        self.assertEqual(e.words('I think the onions',.9)[0],'talk')
        e.speaking = False
        got = feed(e,sound(800)+sound(900,False,.002))
        self.assertEqual(names(got),['heard'])
        self.assertGreater(len(got[0][1])/ce.RATE,1.6)          # also what Robin said before she stopped
    def test_finish_only_stop_words(self):
        e = self.ears('finish')
        self.assertNotIn('duck',names(feed(e,sound(1500))))
        self.assertEqual(e.words('the onions are really done now',.95)[0],'')
        self.assertEqual(e.words('Maya stop',.9)[0],'stop')
    def test_silent_maya_hears_a_sentence(self):
        e = self.ears(speaking=False)
        self.assertEqual(names(feed(e,sound(1200)+sound(900,False,.002))),['begin','heard'])
        self.assertEqual(names(feed(e,sound(64)+sound(900,False,.002))),[])
        self.assertEqual(names(feed(e,sound(100)+sound(900,False,.002))),['begin','nothing'])

class Pairing(unittest.TestCase):
    def setUp(self):
        c._store = dict(host='shadow.example.ts.net:8768',on=True,phones=[],profile='normal',sensitive=0,end=0)
        c.code = c.guest = c.call = None
        for name in ('save',):
            p = patch.object(c,name,lambda:None); p.start(); self.addCleanup(p.stop)
    def paired(self):
        ticket,_ = c.knock(c.new_code(),'iPhone')
        c.decide(True)
        return c.fetch(ticket)[1]
    def test_whole_way(self):
        k = c.new_code()
        ticket,why = c.knock(k[:3].lower()+' '+k[3:],'Robins <b>iPhone</b>')
        self.assertFalse(why)
        self.assertEqual(c.waiting()['name'],'Robins biPhoneb')
        self.assertEqual(c.fetch(ticket),('wait',''))           # nothing without the yes on the PC
        self.assertEqual(c.fetch('wrong')[0],'no')
        c.decide(True)
        state,token = c.fetch(ticket)
        self.assertEqual(state,'yes')
        self.assertTrue(c.known(token))
        self.assertNotIn(token,json.dumps(c.store()))           # only the hash is kept
        self.assertEqual(c.fetch(ticket)[0],'no')               # once
        self.assertTrue(c.knock(k,'x')[1])                      # a code is good for one phone
    def test_no_on_the_pc(self):
        ticket,_ = c.knock(c.new_code(),'x')
        c.decide(False)
        self.assertEqual(c.fetch(ticket),('no',''))
        self.assertEqual(c.store()['phones'],[])
    def test_old_and_guessed_codes(self):
        k = c.new_code()
        c.code['until'] = time.time()-1
        self.assertTrue(c.knock(k,'x')[1])
        k = c.new_code()
        for _ in range(5):
            self.assertTrue(c.knock('AAAAAA' if k!='AAAAAA' else 'BBBBBB','x')[1])
        self.assertTrue(c.knock(k,'x')[1])
    def test_removed_expired_renewed(self):
        token = self.paired()
        row = c.known(token)
        self.assertEqual(c.renew(row),'')
        row['turned'] = 0
        new = c.renew(row)
        self.assertTrue(c.known(new) and c.known(token))        # the answer with the new one may get lost
        row['old'] = ''
        self.assertFalse(c.known(token))
        self.assertIsNone(c.known(new,time.time()+181*86400))
        c.remove(row['id'])
        self.assertIsNone(c.known(new))
        self.assertIsNone(c.known(''))
    def test_address(self):
        h = 'shadow.example.ts.net:8768'
        self.assertTrue(c.right(h) and c.right(h,'https://'+h,True))
        for host,origin in (('127.0.0.1:8768','http://127.0.0.1:8768'),(h,'https://evil.example'),(h,None),('evil.example','https://'+h)):
            self.assertFalse(c.right(host,origin,True))
        c.store()['host'] = ''
        self.assertFalse(c.right('',None))

class Talking(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        c._store = dict(host='h',on=True,phones=[],profile='kitchen',sensitive=0,end=0,watch='full',chatty='normal')
        c.call = None
        self.sent,self.asked = [],[]
        self.answers = ['[smug] That is an onion. I have seen better ones, honestly.']
        async def think(rows,tokens=170):
            self.asked.append(rows)
            for w in self.answers[min(len(self.asked),len(self.answers))-1].split(' '):
                await asyncio.sleep(0)
                yield w+' '
        self.hear = ('What am I holding',.9)
        stage = types.SimpleNamespace(showing=lambda:'',live=lambda:False,session=lambda:None,find=lambda n:None)
        for p in (patch.object(c,'think',think),patch.object(c,'voice',lambda t,m,a='':(b'\1\0'*6000,24000)),patch.object(c,'listen',lambda s,q:self.hear),patch.object(c,'remembered',lambda t:''),
                patch.object(c,'who',lambda see='off':'You are Maya. '+see),patch.object(c,'for_the_log',self.log),patch.object(c,'save',lambda:None),patch.object(c,'_studio',lambda:False),patch.object(c.activity,'event',lambda *a,**k:None),patch.dict(sys.modules,dict(stage=stage))):
            p.start(); self.addCleanup(p.stop)
        self.stage = stage
    async def send(self,row):
        self.sent.append(row)
    async def log(self,text):
        if text=='broken':
            raise RuntimeError
        return text=='for the log'
    async def test_the_log_goes_its_own_way(self):
        call = self.new()
        await call.answer('for the log')
        await self.rest()
        self.assertEqual((self.asked,call.talk),([],[]))
        self.assertIn('gave that to your log',self.sent[-1]['text'])
        await call.answer('broken')
        self.assertIn('NOT',self.sent[-1]['text'])
    def kinds(self):
        return [r['t'] if isinstance(r,dict) else 'sound' for r in self.sent]
    async def rest(self,s=.05):
        await asyncio.sleep(s)
    def new(self):
        call = c.Call('p1',self.send,Net())
        return call
    async def test_a_sentence_and_its_answer(self):
        call = self.new()
        await call.heard(None,0)
        await self.rest()
        self.assertEqual([r['text'] for r in self.sent if isinstance(r,dict) and r['t']=='line'],['That is an onion.','I have seen better ones, honestly.'])
        self.assertEqual(self.asked[0][-1],dict(role='user',content='What am I holding'))
        self.assertTrue(all(struct.unpack('<I',r[:4])[0] in (1,2) for r in self.sent if isinstance(r,bytes)))
        for id in (1,2):
            await call.played(id,True)
            self.assertTrue(call.ears.speaking)
            await call.played(id,False)
        self.assertFalse(call.ears.speaking)
        self.assertEqual(call.talk[-1],('assistant','That is an onion. I have seen better ones, honestly.'))
        await call.end()
        self.assertEqual(call.talk,[])
    async def test_interrupted_she_knows_only_what_was_heard(self):
        call = self.new()
        await call.answer('hello')
        await self.rest()
        await call.played(1,True)
        self.hear = ('Maya, stop',.8)
        await call.check(np.zeros(8000,'float32'),True,call.turn,time.monotonic())
        self.assertEqual(self.kinds()[-2:],['hush','state'])
        self.assertEqual(call.talk[-1],('assistant','That is an onion.'))
        await self.rest()
        self.assertEqual(len(self.asked),1)                     # a stop is not a question
    async def test_noise_makes_her_go_on(self):
        call = self.new()
        await call.answer('hello')
        await self.rest()
        await call.played(1,True)
        call.ears.low,self.hear = True,('Thank you.',.4)
        before = call.turn
        await call.check(np.zeros(8000,'float32'),True,call.turn,time.monotonic())
        self.assertEqual(self.sent[-1],dict(t='duck',on=False))
        self.assertEqual(call.turn,before)
    async def test_robin_goes_on_before_she_answers(self):
        call = self.new()
        gate = asyncio.Event()
        async def slow(rows,tokens=170):
            self.asked.append(rows)
            await gate.wait()
            yield 'Fine. '
        with patch.object(c,'think',slow):
            await call.answer('I was thinking')
            await self.rest()
            await call.answer('that we need more garlic')
            await self.rest()
            self.assertEqual(self.asked[-1][-1]['content'],'I was thinking that we need more garlic')
            self.assertEqual(sum(r['role']=='user' for r in self.asked[-1]),1)
            gate.set()
            await self.rest()
        self.assertEqual(self.kinds().count('line'),1)
    async def test_her_echo_and_noise_are_no_question(self):
        call = self.new()
        call.ears.line = LINE
        for self.hear in ((LINE[5:50],.9),('Thank you.',.3),('',0)):
            await call.heard(None,0)
            self.assertEqual(self.sent[-1],dict(t='state',state='listening'))
        self.assertEqual(self.asked,[])
    async def test_never_with_a_stream(self):
        self.stage.showing = lambda:'twitch'
        self.assertIn('show is running',await c.pick_up('p1',self.send))
        self.stage.showing = lambda:''
        with patch.object(c,'_studio',lambda:True):
            self.assertIn('LIVE Studio',await c.pick_up('p1',self.send))
        def broken(): raise RuntimeError
        self.stage.live = broken
        self.assertIn('can not see',await c.pick_up('p1',self.send))
        self.assertIsNone(c.call)
    async def test_a_show_ends_the_call_and_a_call_stops_a_show(self):
        with patch.object(ce,'Silero',Net):
            self.assertEqual(await c.pick_up('p1',self.send),'')
            self.assertTrue(c.busy())
            self.assertEqual(await c.pick_up('p2',self.send),'Another phone is in a call.')
            self.stage.showing = lambda:'tiktok'
            await self.rest(1.2)
        self.assertIsNone(c.call)
        self.assertEqual(c.busy(),'')
        self.assertEqual(self.sent[-1]['t'],'over')
    async def test_the_line_comes_back(self):
        with patch.object(ce,'Silero',Net):
            await c.pick_up('p1',self.send)
            call = c.call
            call.talk.append(('user','the first was a potato'))
            call.lost = time.monotonic()
            again = []
            async def other(row): again.append(row)
            self.assertEqual(await c.pick_up('p1',other),'')
            self.assertIs(c.call,call)
            self.assertIsNone(call.lost)
            self.assertIn(('user','the first was a potato'),call.talk)
            call.lost = time.monotonic()-c.KEEP-1
            await self.rest(1.2)
            self.assertIsNone(c.call)
    async def test_what_the_phone_may_do(self):
        with patch.object(ce,'Silero',Net):
            await c.message('p1',self.send,dict(t='call'))
            for bad in (dict(t='open',path='C:\\'),dict(t='set',key='host',value='x'),dict(t='set',key='sensitive',value=99),dict(t='noise',step='../x'),dict(t='play',id='1'),dict()):
                await c.message('p1',self.send,bad)
            self.assertEqual(c.store()['host'],'h')
            self.assertEqual(c.store()['sensitive'],0)
            await c.message('p2',self.send,dict(t='end'))       # another phone can not end it
            self.assertTrue(c.call)
            await c.message('p1',self.send,dict(t='set',key='profile',value='noisy'))
            self.assertEqual(c.call.ears.p.name,'Noisy')
            await c.message('p1',self.send,dict(t='mic',on=False))
            with patch.object(c.call.ears,'feed',side_effect=AssertionError):
                await c.call.sound(b'\0'*4096)
            await c.message('p1',self.send,dict(t='end'))
            self.assertIsNone(c.call)
    async def test_she_sees_only_a_fresh_picture(self):
        import base64
        jpg = base64.b64encode(b'\xff\xd8'+b'x'*900).decode()
        async def yes(): return True
        with patch.object(ce,'Silero',Net),patch.object(c,'sees',yes):
            await c.message('p1',self.send,dict(t='call'))
            await self.rest()
            async def ask(text,data=None):
                self.sent.clear()
                await c.message('p1',self.send,dict(t='say',text=text))
                await self.rest(.02)
                if data is not None:
                    await c.message('p1',self.send,dict(t='pic',data=data))
                    await self.rest(.02)
                return self.asked[-1]
            got = await ask('what am I holding')
            self.assertNotIn('snap',self.kinds())                # the camera is off, so nothing is asked for
            self.assertTrue(got[0]['content'].endswith('off') and 'images' not in got[-1])
            await c.message('p1',self.send,dict(t='cam',on=True))
            got = await ask('what am I holding',jpg)
            self.assertEqual((got[-1]['images'],got[0]['content'][-3:]),([jpg],'now'))
            self.assertNotIn(jpg,str(c.call.talk))               # never kept
            got = await ask('I am a bit tired')
            self.assertNotIn('snap',self.kinds())
            self.assertTrue(got[0]['content'].endswith(' on'))
            got = await ask('look at this','bm90IGEgcGljdHVyZQ==')
            self.assertTrue(got[0]['content'].endswith('blind') and 'images' not in got[-1])
            await c.message('p1',self.send,dict(t='cam',on=False))
            await c.message('p1',self.send,dict(t='pic',data=jpg))
            self.assertTrue((await ask('look at this'))[0]['content'].endswith('off'))
            await c.hang_up()
    async def test_she_watches_by_herself(self):
        import base64
        jpg = base64.b64encode(b'\xff\xd8'+b'x'*900).decode()
        async def yes(): return True
        looked,row = [],dict(sees='Robin peels potatoes at the counter',person=True,sure=9,new=7,worth=7)
        async def ask(rows,form=None,heat=0,tokens=0,seconds=0,go_on=None):
            looked.append((rows,go_on()))
            return json.dumps(row)
        self.stage.ask = ask
        call = self.new()
        call.cam = True
        async def see(ago=99,**more):
            row.update(more)
            call.glanced -= 99
            call.own = call.spoke = time.monotonic()-ago
            await call.watched(jpg)
            await self.rest()
            for id in list(call.lines):
                await call.played(id,True); await call.played(id,False)
            await self.rest(.3)
        with patch.object(c,'sees',yes):
            await see(150)
            self.assertEqual(looked[0][0][1]['images'],[jpg])
            self.assertTrue(looked[0][1])
            self.assertEqual(len(self.asked),1)                          # one remark of her own
            self.assertIn('by yourself just now: Robin peels potatoes',self.asked[0][-1]['content'])
            self.assertNotIn(jpg,str(call.talk)+str(call.seen))
            await see(150,sees='Robin peels potatoes at the counter.')   # nothing new: no note, no word
            self.assertEqual((len(call.seen),len(self.asked)),(1,1))
            await see(30,sees='A pot of water boils on the stove, nobody is there',person=False)
            self.assertEqual((len(call.seen),len(self.asked)),(2,1))     # noted, but she spoke a moment ago
            call.gone = time.monotonic()-60
            await see(150,sees='Somebody holds a large onion',person=True,new=5,worth=5)
            self.assertIn('came back',call.seen[-1][1])
            self.assertEqual(len(self.asked),2)
            c.store()['chatty'] = 'quiet'
            await see(900,sees='A cat sits in the sink',worth=9)
            self.assertEqual(len(self.asked),2)
            await see(900,sees='Flames come out of the pan',worth=7,sure=9,new=9)
            self.assertIn('no joke',self.asked[-1][-1]['content'])
            await see(900,sees='unclear',worth=9)
            await see(900,sees='maybe a spoon',sure=2,worth=9)
            self.assertEqual(len(self.asked),3)
            await call.answer('tell me a story')
            await self.rest()
            self.assertIn('peels potatoes',self.asked[-1][0]['content']) # she remembers the first thing
            n = len(looked)
            call.state = 'speaking'
            await see()
            self.assertEqual(len(looked),n)                              # never while somebody talks
            call.state = 'listening'
            call.ears.on = True
            await see()
            call.ears.on = False
            c.store()['watch'] = 'eco'
            await see()
            c.store()['watch'] = 'full'
            call.cam = False
            await see()
            self.assertEqual(len(looked),n)
            await call.end()
            self.assertEqual(call.seen,[])
    async def test_noise_test_counts(self):
        call = self.new()
        await call.try_noise('stir')
        await self.rest()
        await call.played(1,True)
        await call.event('duck')
        self.hear = ('Maya stop',.9)
        await call.check(np.zeros(8000,'float32'),True,call.turn,time.monotonic())
        await call.noise_result()
        row = self.sent[-1]
        self.assertEqual((row['t'],row['ducks'],row['stops'],row['words']),('noise',1,1,['stop']))
        self.assertEqual(call.talk and call.talk[-1][0],'assistant' if call.talk else [])
        self.assertEqual(self.asked,[])

class Text(unittest.TestCase):
    def test_sentences(self):
        self.assertEqual(c.split('That is it. And th'),(['That is it.'],'And th') if len('That is it.')>=12 else ([],'That is it. And th'))
        self.assertEqual(c.split('No. That is an onion. Mine now.',True)[0],['No. That is an onion.','Mine now.'])
        self.assertEqual(c.clean('*Hi* 😀 <b>you</b>'),'Hi byou/b')
        self.assertEqual(c._MOOD.match('[Smug] Really?')[1],'Smug')
        self.assertIsNone(c._MOOD.match('Saddle up'))

class Setup(unittest.TestCase):
    """Tailscale is pretended. Another address in it has to stay."""
    def go(self,serve,answer='YES',undo=False,state='Running'):
        ran,host = [],{}
        def run(*a,seconds=25):
            ran.append(a)
            if a[:2]==('status','--json'):
                return True,json.dumps(dict(BackendState=state,Self=dict(DNSName='shadow.example.ts.net.')))
            if a[:3]==('serve','status','--json'):
                return True,json.dumps(serve)
            if '--bg' in a:
                serve.setdefault('TCP',{})['8768'] = dict(HTTPS=True)
                serve.setdefault('Web',{})['shadow.example.ts.net:8768'] = dict(Handlers={'/':dict(Proxy='http://127.0.0.1:8768')})
            return True,''
        c._store = dict(host='',phones=[])
        with patch.object(setup,'run',run),patch.object(setup,'tool',lambda:'x'),patch.object(c,'save',lambda:None),contextlib.redirect_stdout(None):
            return setup.main(undo,lambda q:answer),[a for a in ran if a[0]=='serve' and a[1]!='status'],c.store()['host']
    def test_new(self):
        got,did,host = self.go(dict(Web={'shadow.example.ts.net:443':dict(Handlers={'/':dict(Proxy='http://127.0.0.1:3000')})}))
        self.assertEqual((got,host),(0,'shadow.example.ts.net:8768'))
        self.assertEqual(did,[('serve','--bg','--https=8768','http://127.0.0.1:8768')])
    def test_nothing_without_yes_or_when_taken(self):
        self.assertEqual(self.go({},'no')[1],[])
        self.assertEqual(self.go(dict(TCP={'8768':{}},Web={'shadow.example.ts.net:8768':dict(Handlers={'/':dict(Proxy='http://127.0.0.1:9')})}))[:2],(1,[]))
        self.assertEqual(self.go({},state='Stopped')[:2],(1,[]))
    def test_undo_only_hers(self):
        mine = dict(Web={'shadow.example.ts.net:8768':dict(Handlers={'/':dict(Proxy='http://127.0.0.1:8768')})})
        self.assertEqual(self.go(mine,undo=True)[1],[('serve','--https=8768','off')])
        self.assertEqual(self.go({},undo=True)[1],[])

if __name__=='__main__':
    unittest.main()
