"""Offline regression tests. Execute directly with Python 3.11. No app startup."""
import ast
import asyncio
from collections import deque
from io import BytesIO
import json
from pathlib import Path
import re
import sys
import time
from types import SimpleNamespace as NS
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]/'Source'
sys.path.insert(0,str(ROOT/'python'))
import live_care as care
import maya_dialogue
import tiktok_feed as feed


def isolated(path, name, env, parent=None):
    """Run production logic without importing the Windows GUI or personal data."""
    tree = ast.parse((ROOT/path).read_text(encoding='utf-8-sig'))
    if parent:
        tree = next(x for x in tree.body if getattr(x,'name','')==parent)
    node = next(x for x in tree.body if getattr(x,'name','')==name)
    exec(compile(ast.Module(body=[node],type_ignores=[]),path,'exec'),env)
    return env[name]


def row(text, uid='tt:7'):
    return NS(kind='chat',owner=False,first=False,user='Tester',uid=uid,
              text=text,also=[],reply='',replied='',emotes=False,at=time.monotonic())


class Chat(unittest.TestCase):
    def setUp(self):
        self.env = dict(live_care=care,maya_dialogue=maya_dialogue,practice=NS(now=None),time=time,re=re,json=json,deque=deque,
            welcome=lambda e: True,brain=NS(_safe=lambda f:None),
            stage=NS(bad=lambda t:False,name=str),character=NS(hard=lambda t:False),
            events=Mock(),engine=NS(three=lambda:True),EVENTS={},LOW={'hi'},
            TOPICS=re.compile('gaming'),viewers=NS(Room=Mock,noise=lambda *a:'',same=lambda *a:False),
            conversation=NS(_is_answer=lambda *a:False,follows=lambda t:False))
        self.q=isolated('python/director.py','Lineup',self.env)()

    def test_sequence(self):
        self.assertEqual([self.q._add(row(t)) for t in
            ('hi','HI!','Går det bra?','Har du en fin dag','Maya spam')],
            [True,False,True,True,False])
        self.assertGreater(self.q.score(self.q.rows[1]),self.q.score(self.q.rows[0]))
        self.q.clear()
        self.assertTrue(self.q._add(row('hi')))

    def test_practice_followup(self):
        self.env['practice'].now=NS(viewers=True)
        first=row('ok but why though','simulated')
        correction=row('That is not what I asked','simulated')
        self.assertTrue(self.q._add(first))
        self.assertTrue(self.q._add(correction))
        self.assertFalse(self.q._add(correction))
        self.assertGreater(self.q.score(correction),self.q.score(first))
        direct=isolated('python/director.py','direct',self.env,'Host')
        self.assertTrue(direct(correction))

    def test_solo_scope(self):
        self.env['on_tiktok']=lambda:False
        show=isolated('python/director.py','audience_show',self.env)
        self.assertFalse(show())
        self.env['practice'].now=NS(viewers=True)
        self.assertTrue(show())
        self.env['practice'].now=None
        self.env['on_tiktok']=lambda:True
        self.assertTrue(show())

    def test_background_chat(self):
        self.assertTrue(self.q._add(row('ok that actually makes sense')))
        self.assertTrue(self.q._add(row('@Pixelina how did that happen')))
        self.assertFalse(self.q.rows)
        self.env['conversation']._is_answer=lambda *a:True
        self.assertTrue(self.q._add(row('got it')))
        self.assertEqual(len(self.q.rows),1)

    def test_joke_priority(self):
        joke=row('say something funny then, I will wait')
        self.assertGreater(self.q.score(joke),self.q.score(row('food is ready')))
        direct=isolated('python/director.py','direct',self.env,'Host')
        self.assertTrue(direct(joke))

    def test_same_followup_different_people(self):
        self.env['viewers'].same=lambda *a:True
        a,b=row('what happened then'),row('what happened then','tt:8')
        b.user='Second'
        self.q._add(a)
        self.q._add(b)
        self.assertEqual(self.q.rows,[a,b])

    def test_let_punchline_stand(self):
        self.env.update(audience_show=lambda:True,engine=NS(changed=0))
        began=isolated('python/director.py','began',self.env,'Host')
        host=Mock(robin=False,fresh=[],made_up=False)
        host.look.return_value=NS(waiting=0)
        host.flow.after.return_value=True
        began(host,'reply','Tester','tell me a joke')('Good. Get comfortable.')
        self.assertFalse(host.flow.more)
        host._more.assert_not_called()
        host.look.return_value=NS(waiting=1)
        event=row('what happened then')
        host.lineup.next.return_value=event
        began(host,'reply','Tester','what game should I play')('Try a farming sim.')
        self.assertIs(host.lineup.held,event)
        self.assertEqual(host.ahead[0],'reply')

    def test_twitch_limit(self):
        self.assertTrue(self.q._add(row('hi','7')))
        self.assertFalse(self.q._add(row('how are you?','7')))

    def test_direct(self):
        direct = isolated('python/director.py','direct',self.env,'Host')
        for t in ('hi','heisann','Godt nyttår!','how are you','Har du en fin dag'):
            self.assertTrue(direct(row(t)))
        self.assertFalse(direct(row('hi','7')))

    def test_guidance(self):
        told = isolated('python/director.py','told',self.env)
        self.assertIn('Return the same holiday',told(row('Godt nyttår')))
        from Brain import six
        try:
            six._force = False
            self.assertIn('first sentence',told(row('Går det bra?')))
            six._force = True                    # Maya 6 says it once, under the message
            self.assertNotIn('first sentence',told(row('Går det bra?')))
        finally:
            six._force = None
        self.assertIn('Greet this person',told(row('hello Maya')))

    def test_joins_and_end(self):
        take=isolated('plugins/maya_tiktok_host.py','take',dict(tiktok_feed=feed),'Room')
        room=NS(counts=dict(joins=0))
        for i in range(1000):
            take(room,dict(event='member',data=dict(userId=i+1)))
        self.assertEqual(room.counts['joins'],1000)
        self.assertEqual(take(room,dict(event='streamEnd')),'end')

    def test_combo(self):
        packet=dict(event='gift',data=dict(uniqueId='test',giftName='Rose',giftType=1,groupId='123',repeatCount=8))
        self.assertFalse(feed.read(packet)['final'])
        packet['data']['repeatEnd']=True
        self.assertTrue(feed.read(packet)['final'])
        self.assertEqual(feed.read(packet)['n'],8)

    def test_bridge(self):
        d=dict(username='test',uid='7',gift='Galaxy',count=3,key='A'*70,identified=True)
        def gift():
            return feed.read(dict(event='directGift',data=d))
        g=gift()
        self.assertEqual((g['gift'],g['n'],g['final'],g['uid']),('Galaxy',3,True,'7'))
        self.assertEqual(gift()['key'],g['key'])
        d['key']+='2'
        self.assertNotEqual(gift()['key'],g['key'])
        self.assertIsNone(feed.read(dict(event='directGift',data={})))


class Recovery(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        care.health.reset()
        stub=patch.dict(sys.modules,activity=Mock())
        stub.start()
        self.addCleanup(stub.stop)

    async def test_retry(self):
        calls=[]
        async def run():
            calls.append(1)
            if len(calls)==1:
                raise OSError('private string')
        reports=[]
        await care.supervise(run,lambda:len(calls)==4,lambda *r:reports.append(r),lambda _:asyncio.sleep(0))
        self.assertEqual([d for _,d in reports],[2,4,8])
        self.assertNotIn('private',str(reports))

    async def test_cancel(self):
        async def run():
            raise asyncio.CancelledError
        with self.assertRaises(asyncio.CancelledError):
            await care.supervise(run,lambda:False,self.fail)

    async def test_pause_and_timeout(self):
        with self.assertRaises(asyncio.TimeoutError):
            await care.bounded(asyncio.sleep(10),.01,'Reply timed out')
        self.assertIn('Reply timed out',care.health.describe(True,2))
        self.assertTrue(care.health.describe(True,2).startswith('Paused'))
        self.assertEqual(await care.bounded(asyncio.sleep(0,result=1),1,'late'),1)

    async def test_worker(self):
        proc=Mock(stdin=BytesIO(),stdout=BytesIO(b'{"event":"ready"}\ninvalid\n{"event":"chat","data":{"uniqueId":"test","comment":"Hi"}}\n{"event":"streamEnd"}\n'))
        got=[]
        f=feed.Feed(lambda p:got.append(feed.read(p)),ended=lambda:bool(got and got[-1]['kind']=='end'))
        with patch.object(feed.subprocess,'Popen',return_value=proc):
            self.assertTrue(await f.direct())
        self.assertEqual([r['kind'] for r in got],['chat','end'])
        self.assertIsNone(f.proc)

    async def test_inactive(self):
        import threading
        stop=threading.Event()
        proc=Mock(stdin=BytesIO())
        lines=iter([b'{"event":"ready"}\n'])
        proc.stdout.readline.side_effect=lambda:next(lines,None) or (stop.wait(2) and b'')
        proc.wait.side_effect=lambda **kw:stop.set()
        f=feed.Feed(self.fail)
        with patch.object(feed.subprocess,'Popen',return_value=proc),patch.object(feed,'DIRECT_IDLE',0):
            await f.direct()
        self.assertIn('inactive',care.health.describe(False,0))
        self.assertIsNone(f.proc)


    def test_solo_continuity(self):
        look=NS(asked=False,running=False,waiting=0,event=False,due=False,typing=False,topic=True)
        self.assertEqual(care.follow_up('change',look,1),'go_on')
        self.assertEqual(care.follow_up('change',look,2),'change')
        for key in ('asked','running','waiting','event','due','typing'):
            setattr(look,key,True)
            self.assertEqual(care.follow_up('change',look,1),'change')
            setattr(look,key,False)
        self.assertEqual(care.follow_up('reply',look,1),'reply')

    async def exercise(self, muted=False, hush=False, broken=False):
        ticks=[]
        steps=[]
        reads=[]
        async def tick(delay):
            ticks.append(delay)
            if len(ticks)>9:
                env['_TWITCH_RUNNING']=False
            await asyncio.sleep(0)
        async def reader(*args):
            reads.append(1)
            if broken and len(reads)==1:
                raise OSError('lost')
            while not args[2]():
                await asyncio.sleep(0)
        async def step(host):
            steps.append(1)
            if len(steps)==1:
                raise ValueError('one bad turn')
            return 'said','ok',None
        controller=Mock()
        controller.step=step
        controller.stream_memory.due.return_value=False
        controller.end_stream=lambda:asyncio.sleep(0)
        env=dict(asyncio=NS(sleep=tick,TimeoutError=asyncio.TimeoutError,create_task=asyncio.create_task,gather=asyncio.gather),
                 _TWITCH_RUNNING=True,_CHAT_MUTED=muted,_CHAT_BUFFER=[],_heard=Mock(),_log=Mock(),
                 _BACKGROUND=set(),chat_commands=Mock(),director=controller,practice=NS(now=False),
                 engine=NS(three=lambda:True),DATA=ROOT,time=time,live_care=care,
                 stage=NS(find=lambda _:None,hushed=lambda:hush,busy=lambda:'',showing=lambda:'tiktok'))
        loop=isolated('plugins/maya_vtuber.py','_cohost',env)
        await asyncio.wait_for(loop('tiktok',reader),2)
        await asyncio.gather(*env['_BACKGROUND'])
        self.assertFalse(env['_TWITCH_RUNNING'])
        return reads,steps

    async def test_cohost_recovers(self):
        reads,steps=await self.exercise(broken=True)
        self.assertEqual(len(reads),2)
        self.assertGreater(len(steps),1)
        self.assertTrue(any('Turn error' in h[1] for h in care.health.history))

    async def test_cohost_pause(self):
        self.assertFalse((await self.exercise(muted=True))[1])
        self.assertFalse((await self.exercise(hush=True))[1])


if __name__=='__main__':
    unittest.main()
