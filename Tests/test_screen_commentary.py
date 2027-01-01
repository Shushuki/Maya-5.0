"""Commentary on the screen never stops the program, and nothing types or clears by itself. No screen, model, sound, mouse or keyboard is used."""
import asyncio
import sys
import time
import types
import unittest
from unittest.mock import patch
import conftest
import agent,hands,journal,presence,registry,routing,tasks,teach_mode,webcam_vision
registry.discover()
c = sys.modules['jarvis_plugin_live_screen_cohost']
typer = sys.modules['jarvis_plugin_voice_typer']

class Page:
    def __init__(self,free=True):
        self.said,self.sent,self.is_free = [],[],free
    def free(self):
        return self.is_free
    async def emit(self,kind,data):
        self.sent.append((kind,data))
    def speak(self,text):
        self.said.append(text)

class Commentary(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.looks = 0
        c._LAST_COMMENT,c._TOLD,c._CHECKED,c._LOOKED = '',None,None,-1e9
        c._RECENT.clear();c._BEFORE.clear()
        self.asked,self.new,self.front,self.quiet = 0,True,'Game',0
        for name,value in (('game',None),('gaming',False)):
            p = patch.object(c.team,name,value)
            p.start()
            self.addCleanup(p.stop)
        self.frame = lambda:bytes([self.looks*40%256])*100
        def look():
            self.looks += 1
            return 'x',self.frame()
        self.real = asyncio.sleep
        self.notes = []
        c._WINDOW = ('',0.,True)
        async def quick(s):                      # 45 seconds become 45 ms, and no wait at all stays no wait at all
            await self.real(s/1000)
        for p in (patch.object(c,'_capture_screen',look),patch.object(c,'_vision_react',lambda *a:f'alpha{self.looks} beta{self.looks} gamma{self.looks}'),patch.object(c,'_something_new',self.compare),patch.object(c,'_front',lambda:self.front),patch.object(c,'_idle',lambda:self.quiet),patch.object(c,'_flash_obs_subtitle',lambda *a:None),patch.object(c,'SETTLED',0),patch.object(c,'TICK',999),patch.object(c.activity,'event',lambda *a:self.notes.append(a)),
                  patch.object(c.asyncio,'sleep',quick),patch.object(presence,'timing',lambda:False)):
            p.start()
            self.addCleanup(p.stop)
    def compare(self,before,now):
        self.asked += 1
        return self.new
    async def run_with(self,page,seconds=.5):
        with patch.object(sys.modules['__main__'],'present',page,create=True):
            await c.live_screen_commentary('start')
            worst,last,end = 0,time.monotonic(),time.monotonic()+seconds
            while time.monotonic()<end:
                await self.real(.01)
                worst,last = max(worst,time.monotonic()-last),time.monotonic()
            self.assertTrue(c.watching())
            await c.live_screen_commentary('stop')
            await self.real(.02)
            self.assertFalse(c.watching())
        self.assertLess(worst,.3)
    async def test_no_page_busy_page_and_still_screen(self):
        await self.run_with(None)
        self.assertEqual(self.looks,0)
        page = Page(free=False)
        await self.run_with(page)
        self.assertEqual((self.looks,page.said),(0,[]))
        self.frame = lambda:b'same'*25
        page = Page()
        await self.run_with(page)
        self.assertEqual(len(page.said),1)
        self.assertLess(self.looks,20)
    async def test_it_speaks(self):
        page = Page()
        with patch.object(c,'GAP',0):
            await self.run_with(page)
        self.assertGreater(len(page.said),1)
        self.assertEqual(page.sent[:2],[('start',''),('token',page.said[0])])
    async def test_same_thing_is_said_once(self):
        self.new = False                               # the screen moves, but the model sees the same video
        page = Page()
        with patch.object(c,'GAP',0):
            await self.run_with(page)
        self.assertEqual(len(page.said),1)
        self.assertGreater(self.asked,1)
    async def test_a_dropped_remark_is_not_tried_again(self):
        titles = ['Maya','Video']                      # 28 December: the second window was tried until the words differed
        asked = []
        def remark(*a):
            asked.append(1)
            return ('same old words here','same old words here','quite another sentence now')[min(len(asked),3)-1]
        page = Page()
        with patch.object(c,'_front',lambda:titles[self.looks>1]),patch.object(c,'_vision_react',remark):
            await self.run_with(page)
        self.assertEqual((len(page.said),len(asked)),(1,2))
    async def test_same_words_are_not_said_twice(self):
        page = Page()
        with patch.object(c,'_vision_react',lambda *a:'Robin is watching a cooking video again'):
            await self.run_with(page)
        self.assertEqual(len(page.said),1)
    async def test_back_and_forth_between_two_windows(self):
        self.new = False                               # each window looks the same as when she spoke about it
        titles = ['Pasta','Mars']
        self.frame = lambda:bytes([(self.looks%2)*200])*100
        page = Page()
        with patch.object(c,'_front',lambda:titles[self.looks%2]):
            await self.run_with(page)
        self.assertEqual((len(page.said),self.asked),(2,0))
    async def test_resting_user(self):
        self.quiet = 9999                              # no key and no mouse, the same window, a video that moves
        page = Page()
        with patch.object(c.team,'game',None),patch.object(c.team,'gaming',False):
            await self.run_with(page)
        self.assertEqual((len(page.said),self.asked),(1,0))
        page = Page()
        with patch.object(c,'GAP',0):                  # once the time is up, a video gets another remark without a comparison
            await self.run_with(page)
        self.assertGreater(len(page.said),1)
        self.assertEqual(self.asked,0)
        self.frame = lambda:b'same'*25                 # a page that does not move stays quiet, however long it takes
        page = Page()
        with patch.object(c,'GAP',0):
            await self.run_with(page)
        self.assertEqual(len(page.said),1)
        self.frame = lambda:bytes([self.looks*40%256])*100
        with patch.object(c.team,'game',('Truck',1)),patch.dict(c.MODES,game=(1,0,0)):  # a wheel is no key, so a game goes on
            c._RECENT.clear()
            page = Page()
            await self.run_with(page)
        self.assertGreater(len(page.said),1)
    def test_when_it_is_worth_a_look(self):
        c._told(c.Look(bytes(1000),'a','',0),'hello there')
        def at(title,when,opened=True,part=300):
            return c._worth_a_look(c.Look(bytes([200])*part+bytes(1000-part),title,'',when),opened)
        self.assertFalse(at('b',50,part=60))           # hardly anything moved
        self.assertFalse(at('a',9000,part=60))         # and that stays so, however long it takes
        self.assertFalse(at('a',150))
        self.assertTrue(at('a',200))                   # about every three minutes in the same window
        self.assertTrue(at('b',50))                    # he opened something else
        self.assertFalse(at('b',150,False))            # it changed by itself, such as the next video
        self.assertTrue(at('b',200,False))
        with patch.object(c.team,'gaming',True):
            self.assertTrue(at('a',50)); self.assertFalse(at('a',20))
            with patch.object(c,'_LOOKED',40.): self.assertFalse(at('a',50))      # the picture model was asked a moment ago
    def test_when_the_pictures_are_compared(self):
        self.assertTrue(c._compare_first(5))
        self.assertFalse(c._compare_first(60))
        with patch.object(c.team,'game',('Truck',1)):  # a wheel is no key
            self.assertTrue(c._compare_first(60))
    def test_who_changed_the_window(self):
        c._notice('Video',2,100)
        self.assertEqual(c._WINDOW,('Video',100,True))
        c._notice('Next video',60,200)
        self.assertEqual(c._WINDOW,('Next video',200,False))
        c._notice('Next video',1,230)                  # a bump against the mouse is not opening something
        c._notice('',1,231)
        self.assertEqual(c._WINDOW,('Next video',200,False))
    async def test_one_video_with_changing_titles_and_a_bump(self):
        # 28 December 11:03: a third remark on one video. The title changes by itself, and the mouse moves later.
        titles = ['Maya','Video','Video part two','Video part three']
        page = Page()
        def front():
            return titles[max(0,min(self.looks-1,3))]
        def idle():
            return 1 if self.looks<3 or self.looks%3==0 else 60
        with patch.object(c,'_front',front),patch.object(c,'_idle',idle),patch.object(c,'_notice',lambda title,_,at:setattr(c,'_WINDOW',(title,0.,title in titles[:2]))):
            await self.run_with(page)
        self.assertGreater(self.looks,4)
        self.assertEqual(len(page.said),2)
    async def test_a_page_that_loads_is_left_alone(self):
        page = Page()
        with patch.object(c,'SETTLED',9999),patch.object(c,'_front',lambda:'Page' if self.looks else 'Maya'):
            await self.run_with(page)
        self.assertEqual((self.looks,len(page.said)),(1,1))
    async def test_the_log_says_why_and_not_what(self):
        page = Page()
        with patch.object(c,'_front',lambda:'Secret title'),patch.object(c,'_vision_react',lambda *a:'secret words here'):
            await self.run_with(page)
        self.assertTrue(self.notes[0][1].startswith('spoke / first look'))
        self.assertNotIn('ecret',str(self.notes))
    async def test_silent_while_the_health_timer_runs(self):
        page = Page()
        with patch.object(presence,'timing',lambda:True):
            await self.run_with(page)
        self.assertEqual((self.looks,page.said),(0,[]))

class Modes(unittest.TestCase):
    def setUp(self):
        self.addCleanup(setattr,c,'_FORCED',''); self.addCleanup(setattr,c,'_WHERE',None)
    def test_which_one(self):
        with patch.object(c.team,'game',None),patch.object(c.team,'gaming',False):
            for title,want in (('Some film YouTube Mozilla Firefox','video'),('Somebody plays Twitch Mozilla Firefox','spectator'),('Notes Notepad','desktop')): self.assertEqual(c.doing(title),want)
        with patch.object(c.team,'game',('Truck',1)):
            self.assertEqual(c.doing('Truck'),'game'); self.assertEqual(c.doing('Somebody plays Twitch Mozilla Firefox'),'spectator')
        c._FORCED = 'quiet'; self.assertEqual(c.doing('Truck'),'quiet')
    def test_only_what_a_picture_can_show(self):
        for s in ('I hear a lot of screaming there.','You just died again.','That music is terrible.','Somebody just yelled at the boss.'): self.assertTrue(c.NOT_SEEN.search(s),s)
        for s in ('That is a lot of mushrooms for one forest.','Nine tabs. You are building a museum.','That boss has more hats than you.'): self.assertFalse(c.NOT_SEEN.search(s),s)
    def test_private_windows(self):
        import eyes
        win = lambda title,x=0:types.SimpleNamespace(hwnd=1,title=title,own=False,rect=(x,0,1900,1000))
        with patch.object(c,'_screens',lambda:[(0,0,1920,1080),(1920,0,1920,1080)]):
            for title,x,want in (('Inbox - Mail',0,True),('Nettbank',0,True),('Inbox - Mail',1920,False),('Notes',0,False)):
                with patch.object(eyes,'windows',lambda:[win(title,x)]): self.assertEqual(c._private_in_view(),want,title)
            with patch.object(eyes,'windows',side_effect=OSError): self.assertTrue(c._private_in_view())
    def test_choose(self):
        with patch.object(c,'_screens',lambda:[(-1920,0,1920,1080),(0,0,1920,1080),(1920,0,1920,1080)]):
            for word,n in (('left',1),('right',3),('main',2),('2',2),('third',3)): c._choose(word); self.assertEqual(c._WHERE[:2],('screen',n),word)
            self.assertTrue(c._choose('4').startswith('!'))
    def test_words(self):
        for s,want in {'watch my left screen':dict(mode='start',where='left'),'maya, watch monitor 2':dict(mode='start',where='2'),'only watch the game':None,'watch only the game':dict(mode='start',where='window game'),'watch this window':dict(mode='start',where='window window'),
                'screen commentary mode quiet':dict(mode='quiet'),'set the screen commentary to automatic':dict(mode='automatic')}.items():
            got = c.parse(s); self.assertEqual(got and got[1],want,s)
        for s in ('watch my screen','watch me','watch the first episode of dark','what is on my left screen'): self.assertIsNone(c.parse(s),s)
class Sentences(unittest.TestCase):
    def test_start_and_stop(self):
        for s,mode in (('watch my screen','start'),('Maya, watch my screen','start'),('start screen commentary','start'),('stop watching my screen','stop'),("don't watch my screen",'stop'),('stop screen commentary','stop'),('stop watching screen','stop'),('stop watching the screen','stop')):
            self.assertEqual(routing.direct(s),('live_screen_commentary',dict(mode=mode)),s)
    def test_stop_watching_alone(self):
        self.assertNotEqual((routing.direct('stop watching') or ('',))[0],'live_screen_commentary')
        with patch.object(c,'watching',lambda:True):
            self.assertEqual(routing.direct('stop watching'),('live_screen_commentary',dict(mode='stop')))
            with patch.object(teach_mode,'recorder',object()):
                self.assertEqual(routing.direct('stop watching')[0],'stop_watching_demo')

class Hands(unittest.IsolatedAsyncioTestCase):
    def say(self,text):
        token = journal.current.set(journal.Record(text,'typed') if text else None)
        self.addCleanup(journal.current.reset,token)
    async def test_only_when_asked(self):
        done = []
        with patch.object(typer,'_type_into_cursor',lambda *a:done.append(a) or 'Typed'),patch.object(typer,'_edit_cursor_text',lambda *a:done.append(a) or 'Cleared'):
            for text in ('','watch my screen','what do you think of this game'):
                self.say(text)
                self.assertIn('pressed nothing',await typer.type_text_at_cursor('hi'))
                self.assertIn('pressed nothing',await typer.clear_or_undo_text())
            self.assertEqual(done,[])
            self.say('type hello in Discord and send it')
            self.assertEqual(await typer.type_text_at_cursor('hello','discord','yes'),'Typed')
            self.say('undo that')
            self.assertEqual(await typer.clear_or_undo_text('undo'),'Cleared')
            self.assertEqual(done,[('hello','discord',True),('undo','')])
    def test_moving_hands_stay_out_of_reach_of_the_model(self):
        import team
        offered = team.tools_for(team.BOTS['jarvis'])
        for n in ('gesture_mouse','replay_learned_task','start_watching_demo'):
            self.assertNotIn(n,offered)

if __name__=='__main__':
    unittest.main()
