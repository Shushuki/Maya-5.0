"""Step 2 of Maya 4.0: what goes first, and who may use the graphics card. Everything here is invented; Ollama is a small stand-in."""
import asyncio
import json
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from unittest.mock import patch
import places
import Brain
import stage
from Brain import events,resources

class Slow(BaseHTTPRequestHandler):
    """Answers after two seconds, and notices when nobody listens any more."""
    def do_GET(self):
        self._give(dict(models=[dict(name=n,size_vram=1) for n in self.server.loaded]))
    def do_POST(self):
        self.rfile.read(int(self.headers['Content-Length']))
        self.server.asked += 1
        self.connection.settimeout(.02)
        for _ in range(100):
            try:
                if self.connection.recv(1)==b'':
                    self.server.left += 1
                    return
            except TimeoutError:
                time.sleep(.0)
            except OSError:
                self.server.left += 1
                return
        self._give(dict(message=dict(content='{"seen":"a lamp"}')))
    def _give(self,data):
        body = json.dumps(data).encode()
        self.send_response(200)
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def log_message(self,*a):
        pass

class Base(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        events.clear()
        resources._felt.clear()
        self.addCleanup(events.clear)
        self.addCleanup(Brain._on.clear)
        for name in Brain.NAMES:
            Brain._on[name] = True

class List(Base):
    def test_order(self):
        with events.doing('talk') as small:
            self.assertIsNone(events.above('talk',small))
            with events.doing('question'):
                self.assertEqual(events.above('talk').kind,'question')
                self.assertIsNone(events.above('robin'))
            self.assertIsNone(events.above('talk',small))
        self.assertEqual([(e.kind,e.state) for e in events.rows],[('talk','done'),('question','done')])
    def test_no_words_are_kept(self):
        self.assertEqual(set(events.Event.__slots__),{'number','kind','at','public','seen','state','ended'})
    def test_practice_is_not_real(self):
        with patch.object(stage,'live',lambda:True),patch('practice.now',object()):
            e = events.tell('viewer')
        self.assertEqual((e.public,e.seen),(True,False))
        self.assertTrue(events.tell('viewer').seen)
    def test_a_forgotten_end_does_not_block_for_ever(self):
        e = events.begin('question')
        e.at -= events.MOST+1
        self.assertIsNone(events.above('talk'))
        self.assertEqual(e.state,'forgotten')
    def test_an_ear_that_fails_hurts_nobody(self):
        def bad(e): raise ValueError
        events.listen(bad)
        self.addCleanup(events._ears.remove,bad)
        self.assertEqual(events.tell('talk').kind,'talk')
    def test_switched_off(self):
        Brain._on['events'] = False
        self.assertIsNone(events.tell('viewer'))
        with events.doing('question') as e:
            self.assertIsNone(e)
            self.assertIsNone(events.above('talk'))
    async def test_a_stopped_task_ends_its_event(self):
        async def work():
            with events.doing('found'):
                await asyncio.sleep(9)
        t = asyncio.create_task(work())
        await asyncio.sleep(0)
        t.cancel()
        await asyncio.gather(t,return_exceptions=True)
        self.assertEqual((events.now(),events.rows[-1].state),([],'stopped'))

class OneMouth(Base):
    async def order(self,*kinds):
        mouth,said = events.Mouth(),[]
        async def line(kind):
            async with mouth.turn(kind):
                said.append(kind)
                await asyncio.sleep(.01)
        async with mouth:
            jobs = [asyncio.create_task(line(k)) for k in kinds]
            await asyncio.sleep(.01)
        await asyncio.gather(*jobs)
        self.assertFalse(mouth.locked())
        return said
    async def test_the_most_important_is_next(self):
        self.assertEqual(await self.order('talk','game','viewer','question','viewer'),['question','viewer','viewer','game','talk'])
    async def test_switched_off_the_oldest_is_next(self):
        Brain._on['events'] = False
        self.assertEqual(await self.order('talk','question','game'),['talk','question','game'])
    async def test_who_goes_away_blocks_nobody(self):
        mouth,said = events.Mouth(),[]
        async def line(kind):
            async with mouth.turn(kind):
                said.append(kind)
        async with mouth:
            a,b = asyncio.create_task(line('viewer')),asyncio.create_task(line('talk'))
            await asyncio.sleep(.01)
        a.cancel()               # it was just given to this one
        await asyncio.gather(a,b,return_exceptions=True)
        self.assertEqual((said[-1],mouth.locked()),('talk',False))
    async def test_never_two_at_once(self):
        mouth,inside,most = events.Mouth(),0,0
        async def line(n):
            nonlocal inside,most
            async with mouth.turn(('talk','viewer','plan')[n%3]):
                inside += 1; most = max(most,inside)
                await asyncio.sleep(0)
                inside -= 1
        await asyncio.gather(*(line(n) for n in range(60)))
        self.assertEqual((most,mouth.locked()),(1,False))

class Card(Base):
    def setUp(self):
        super().setUp()
        self.server = ThreadingHTTPServer(('127.0.0.1',0),Slow)
        self.server.loaded,self.server.asked,self.server.left = ['eyes:4b'],0,0
        threading.Thread(target=self.server.serve_forever,args=(.02,),daemon=True).start()
        self.addCleanup(self.server.server_close); self.addCleanup(self.server.shutdown)
        self.url = f'http://127.0.0.1:{self.server.server_port}'
        self.enterContext(patch.object(stage,'called',lambda:False))
    async def look(self,kind='talk'):
        token = resources.who.set(kind)
        try:
            return await asyncio.to_thread(resources.picture,self.url,dict(model='eyes:4b'),9)
        finally:
            resources.who.reset(token)
    async def test_an_answer(self):
        self.assertIn('lamp',(await self.look())['message']['content'])
    async def test_robin_speaks_and_the_picture_stops(self):
        job = asyncio.create_task(self.look())
        await asyncio.sleep(.4)
        self.assertEqual(self.server.asked,1)
        began = time.monotonic()
        with events.doing('robin'):
            with self.assertRaises(resources.GivesWay):
                await job
            self.assertLess(time.monotonic()-began,.3)
            with self.assertRaises(resources.GivesWay):
                await self.look()                    # and none begins while Robin speaks
        await asyncio.sleep(.2)
        self.assertEqual((self.server.asked,self.server.left,len(resources._running)),(1,1,0))
    async def test_a_picture_that_robin_asked_for_stays(self):
        with events.doing('question'):
            job = asyncio.create_task(self.look('question'))
            await asyncio.sleep(.2)
            events.tell('viewer')
            self.assertIn('message',await job)
    async def test_a_viewer_stops_no_picture(self):
        job = asyncio.create_task(self.look())
        await asyncio.sleep(.2)
        with events.doing('viewer'):
            self.assertIn('message',await job)
    async def test_no_room(self):
        self.server.loaded = []
        with patch('gpu.total',lambda:16*2**30),patch('gpu.used',lambda:13*2**30):
            with self.assertRaises(resources.GivesWay):
                await self.look()
            self.assertEqual(self.server.asked,0)
        with patch('gpu.total',lambda:16*2**30),patch('gpu.used',lambda:9*2**30):
            await self.look()
    async def test_switched_off(self):
        Brain._on['resources'] = False
        with events.doing('robin'):
            self.assertIn('message',await self.look())
    async def test_a_real_error_stays_an_error(self):
        with self.assertRaises(OSError):
            await asyncio.to_thread(resources.picture,'http://127.0.0.1:9',dict(model='eyes:4b'),1)
    def test_a_heavy_game(self):
        full,easy = dict(gpu=99,vram=9,vram_total=16),dict(gpu=60,vram=9,vram_total=16)
        for _ in range(4): resources.feel(full,('a game',))
        self.assertEqual(resources.pace(),1)
        resources.feel(full,('a game',))
        self.assertGreater(resources.pace(),1)
        resources.feel(easy,('a game',))
        self.assertEqual(resources.pace(),1)
        for _ in range(5): resources.feel(full,None)              # no game: her own work is no reason
        self.assertEqual(resources.pace(),1)

if __name__=='__main__':
    unittest.main()
