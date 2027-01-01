"""The screen watcher, with made-up pictures. The real screen is never looked at, and nothing beeps or speaks."""
import asyncio
import sys
import time
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock,patch
import numpy as np
import activity,agent,presence,registry,sfx
registry.discover()
if 'jarvis_plugin_screen_watcher' not in sys.modules:
    raise unittest.SkipTest('this plugin is switched off (screen_watcher.py.disabled)')
w = sys.modules['jarvis_plugin_screen_watcher']
SHAPE = 90,160

def look(changes=(),own=None,front=1,used=None):
    dots = np.full(SHAPE,60,np.int16)
    for rows,cols,value in changes:
        dots[rows,cols] = value
    hide = np.zeros(SHAPE,bool)
    if own:
        hide[own] = True
    at = None
    if used:
        at = np.zeros(SHAPE,bool)
        at[used] = True
    return w.Look(dots,hide,front,at)
POPUP = slice(30,45),slice(60,90),200

class EyeTest(unittest.TestCase):
    def seen(self,*looks):
        eye = w.Eye()
        return [None if f is None else int(f.sum()) for f in map(eye.see,looks)]
    def test_popup_and_nothing(self):
        self.assertEqual(self.seen(look(),look(),look([POPUP])),[None,0,450])
    def test_a_clock_is_small(self):
        self.assertLess(self.seen(look(),look([(slice(88,90),slice(150,156),200)]))[1],w.AREA)
    def test_a_video_is_learned(self):
        video = [look([(slice(0,40),slice(0,60),60+100*(n%2))]) for n in range(8)]
        self.assertEqual(self.seen(*video)[-1],0)
        self.assertEqual(self.seen(*video,look([(slice(0,40),slice(0,60),60),(slice(60,80),slice(100,130),200)]))[-1],600)
    def test_her_own_page_does_not_count(self):
        own = slice(0,90),slice(0,160)
        self.assertEqual(self.seen(look(own=own),look([POPUP],own=own))[1],0)
        over = look([POPUP],own=own)
        over.own[POPUP[:2]] = False
        self.assertEqual(self.seen(look(own=own),over)[1],450)
    def test_what_the_user_does_himself(self):
        half = slice(0,90),slice(0,95)
        self.assertEqual(self.seen(look(used=half),look([POPUP],used=half))[1],0)
        self.assertEqual(self.seen(look(used=half),look([(slice(70,85),slice(120,150),200)],used=half))[1],450)
        self.assertEqual(self.seen(look(front=1,used=half),look([POPUP],front=2,used=half))[1],0)
        self.assertEqual(self.seen(look(front=1),look([POPUP],front=2))[1],450)           # nobody touched anything: the game came forward
    def test_another_resolution(self):
        eye = w.Eye()
        eye.see(look())
        self.assertIsNone(eye.see(w.Look(np.zeros((10,10),np.int16),np.zeros((10,10),bool))))
    def test_area(self):
        spot = np.zeros(SHAPE,bool)
        spot[w.area(SHAPE,(-100,-50,420,210),0,0)] = True
        self.assertEqual(int(spot.sum()),10*20)
        self.assertFalse(np.zeros(SHAPE,bool)[w.area(SHAPE,(-900,0,300,300),0,0)].size)

class WatchTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.said,self.timer = [],False
        async def emit(kind,data): self.said.append((kind,data))
        async def announce(text,private=True): self.said.append(('spoken',text))
        self.here = SimpleNamespace(recording=False,free=lambda:True,emit=emit,announce=announce)
        for p in (patch.object(w,'EVERY',.01),patch.object(w,'AGAIN',.01),patch.object(w,'WARM',2),patch.object(w,'session',lambda:self.here),patch.object(presence,'timing',lambda:self.timer),
                  patch.object(sfx,'play',lambda name:self.said.append(('sound',name))),patch.object(activity,'event',lambda *a:None)):
            p.start()
            self.addCleanup(p.stop)
        self.sleep = asyncio.sleep
        p = patch.object(w,'asyncio',SimpleNamespace(**{k:getattr(asyncio,k) for k in ('to_thread','create_task','current_task','CancelledError','wait')},sleep=lambda s:self.sleep(min(s,.01))))
        p.start()
        self.addCleanup(p.stop)
    async def asyncTearDown(self):
        await w.stop()
    def screen(self,*looks):
        rows = list(looks)
        def take():
            r = rows.pop(0) if len(rows)>1 else rows[0]
            if isinstance(r,Exception):
                raise r
            return r
        p = patch.object(w,'take',take)
        p.start()
        self.addCleanup(p.stop)
    async def use(self,said):
        async def ask(*a): self.fail('asked')
        async def log(text): pass
        name,args = agent.direct(said)
        return await registry.execute(dict(name=name,arguments=args),ask,log)
    async def over(self,seconds=5):
        end = time.monotonic()+seconds
        while w.on() and time.monotonic()<end:
            await self.sleep(.01)
    async def test_tells_it_once(self):
        self.screen(*[look()]*6,look([POPUP]))
        start = time.monotonic()
        self.assertIn('up to 30 minutes',await self.use('Maya, watch my screen'))
        self.assertLess(time.monotonic()-start,1)
        await self.over()
        self.assertFalse(w.on())
        self.assertEqual(self.said,[('sound','done'),('spoken','Something changed on your screen.')])
    async def test_a_flash_is_nothing(self):
        self.screen(*[look()]*6,look([POPUP]),look())
        await self.use('watch my screen')
        await self.sleep(.4)
        self.assertTrue(w.on())
        self.assertEqual(self.said,[])
    async def test_stop(self):
        self.screen(look())
        await self.use('watch my screen for 10 minutes')
        self.assertTrue(w.on())
        self.assertEqual(await self.use('stop watching my screen'),'I stopped watching your screen.')
        self.assertFalse(w.on())
        self.assertEqual(await self.use('stop watching my screen'),'I was not watching your screen.')
    async def test_a_second_one_takes_over(self):
        self.screen(look())
        await self.use('watch my screen')
        first = w._task
        self.assertIn('start again',await self.use('watch my screen for 10 minutes'))
        self.assertTrue(first.done() and w.on())
    async def test_time_is_up(self):
        self.screen(look())
        with patch.object(w.time,'monotonic',side_effect=lambda t=time.monotonic:t()):
            await w.watch_screen_for_change(10)
            w._task.cancel()
        self.assertIn('Nothing changed',await w.watch(time.monotonic()-1))
    async def test_the_seizure_timer_goes_first(self):
        self.screen(*[look()]*6,look([POPUP]))
        await self.use('watch my screen')
        self.timer = True
        await self.sleep(.3)
        self.assertEqual(self.said,[])
        await w.alert('Something changed on your screen.','done')
        self.assertEqual(self.said,[('log','Screen watcher · Something changed on your screen.')])
        self.assertIn('Not now',await self.use('watch my screen'))
    async def test_never_over_the_words_of_the_user(self):
        self.here.recording = True
        job = asyncio.create_task(w.alert('x','done'))
        await self.sleep(.1)
        self.assertEqual(self.said,[])
        self.here.recording = False
        await job
        self.assertEqual(self.said,[('sound','done'),('spoken','x')])
    async def test_no_picture(self):
        self.screen(look(),OSError('screen grab failed'))
        await self.use('watch my screen')
        await self.over()
        self.assertIn('cannot see',self.said[-1][1])
        with patch.object(w,'take',side_effect=OSError):
            self.assertIn('does not let me see',await self.use('watch my screen'))
        with patch.object(w,'take',lambda:w.Look(np.zeros(SHAPE,np.int16),np.zeros(SHAPE,bool))):
            self.assertIn('black',await self.use('watch my screen'))

class Sentences(unittest.TestCase):
    def test_mine(self):
        for said in ('Watch my screen for changes','Tell me when something changes on my screen','Let me know when the screen changes','Start the screen watcher'):
            self.assertEqual(agent.direct(said),('watch_screen_for_change',{}),said)
        self.assertEqual(agent.direct('Watch my screen until something changes for half an hour'),('watch_screen_for_change',dict(timeout_seconds=1800)))
    def test_not_mine(self):
        for said in ('Watch my desk','Stop watching my desk','Watch me do this','Stop watching','Keep watching',"What's on my screen",'She is having a seizure','Stop the timer'):
            self.assertIsNone(w.parse(said),said)

if __name__=='__main__':
    unittest.main()
