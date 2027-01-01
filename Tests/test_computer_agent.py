"""Clicking by name and guiding: the sentences, what asks first, what stays with the user, stopping, and Windows' text recognition. The mouse is never really used."""
import asyncio
import sys
import threading
import time
import types
import unittest
from unittest.mock import AsyncMock,patch
from PIL import Image,ImageDraw,ImageFont
import conftest
import activity,agent,brains,eyes,registry,tasks,team,visual
registry.discover()
me = sys.modules['jarvis_plugin_computer_agent']
W = eyes.Window(77,'Fjord Home - Mozilla Firefox','firefox.exe',(0,0,1200,800))

def item(name,kind='Button',rect=(100,100,80,30),password=False):
    return eyes.Item(name,kind,rect,password,True,'1')
def shot(image=None):
    return eyes.Shot(image or Image.new('RGB',(1200,800),'#345'),(0,0),W)

class Case(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        me.guide,eyes.pending = None,None
        me.stopped.clear()
        self.sent,self.clicked = [],[]
        async def emit(kind,data):
            self.sent.append((kind,data))
        self.emit = emit
        token = visual.out.set(emit)
        self.addCleanup(visual.out.reset,token)
        async def click(spot):
            self.clicked.append(spot.label)
        self.found = [item('Downloads','Hyperlink'),item('Send message',rect=(300,100,90,30)),item('Settings',rect=(500,100,80,30))]
        for p in (patch.object(activity,'event',lambda *a:None),patch.object(eyes,'windows',lambda:[W]),patch.object(eyes,'photograph',lambda *a:shot()),
                  patch.object(eyes,'items',AsyncMock(side_effect=lambda *a:self.found)),patch.object(eyes,'mark',lambda *a:None),patch.object(me,'click',click),
                  patch.object(me,'read',AsyncMock(return_value=[])),patch.object(me,'states',AsyncMock(return_value={})),patch.object(eyes,'locate',AsyncMock(return_value=None)),patch.object(me,'escape',lambda:__import__('contextlib').nullcontext())):
            p.start()
            self.addCleanup(p.stop)

class Sentences(unittest.TestCase):
    def setUp(self):
        me.guide = None
    def test_guide(self):
        for s,goal in (('Guide me through turning on dark mode','turning on dark mode'),('can you walk me through how to install OBS','install OBS'),('help me export a video step by step','export a video')):
            self.assertEqual(me.parse(s),('guide_me',dict(goal=goal)),s)
        for s in ('help me export a video','guide me through it','next','show me how to cook rice'):
            self.assertIsNone(me.parse(s),s)
    def test_during_a_guide(self):
        me.guide = me.Guide('x',77)
        self.addCleanup(setattr,me,'guide',None)
        for s in ('next','Okay, next','done','what now'):
            self.assertEqual(me.parse(s),('guide_next',{}),s)
        self.assertEqual(me.parse('I cannot find it'),('guide_next',dict(look=True)))
        self.assertEqual(me.parse('stop the guide'),('stop_guide',{}))
        me.guide.when -= me.QUIET+1
        self.assertIsNone(me.parse('next'))
    def test_answers_in_his_own_words(self):
        me.guide = me.Guide('x',77)
        me.guide.given = [(('Dark mode','CheckBox'),{})]
        self.addCleanup(setattr,me,'guide',None)
        for s in ('I clicked it, now what','I clicked it now what','I opened it','What do I do now','What is the next step','Okay, I did it. What\'s next','I pressed Settings and then what','I am in settings, now what',
                  'I turned on Dark mode','clicked it','It\'s open','tell me what to do next','where do I go now','I hit the button, next'):
            self.assertEqual(me.parse(s),('guide_next',{}),s)
        for s in ('where is the dark mode switch','I don\'t see that button','where do I click','there is no settings button','I cannot see Dark mode'):
            self.assertEqual(me.parse(s),('guide_next',dict(look=True)),s)
        for s in ('it didn\'t work','I clicked it but nothing happened'):
            self.assertEqual(me.parse(s),('guide_next',dict(failed=True)),s)
        for s in ('draw a wolf in the snow','animate the last image','I clicked it and play some music','what is next on my calendar','where is my phone','I opened Settings and draw a wolf','okay','next song','Hit the road',
                  'go ahead','Where is the save button','what do I have to do today','what is the weather'):
            self.assertIsNone(me.parse(s),s)
        me.guide = None
        self.assertIsNone(me.parse('I clicked it, now what'))
    def test_the_seizure_log_keeps_its_sentences(self):
        tracker = sys.modules['jarvis_plugin_seizure_tracker']
        me.guide = me.Guide('x',77)
        self.addCleanup(setattr,me,'guide',None)
        for s in ('she is having a seizure','start the seizure timer','stop the seizure timer'):
            self.assertTrue(tracker.parse(s),s)
            self.assertIsNone(me.parse(s),s)
    def test_no_model_can_start_it(self):
        for name in me.TOOLS:
            self.assertIn(name,team.HIDDEN)
            self.assertIn(name,registry.PC_ONLY)

class Rules(unittest.TestCase):
    def rule(self,label,asked='',**more):
        i = item(label,**more)
        return me.rule(eyes.Spot(label,i.rect,W,shot(),i),[i],asked or label)
    def test_yours(self):
        for s in ('Buy now','Pay with Klarna','Checkout','Log in','Sign up','Password','Card number','Betal','Logg inn'):
            self.assertEqual(self.rule(s),'user',s)
        self.assertEqual(self.rule('Field',kind='Edit',password=True),'user')
        self.assertEqual(self.rule('Continue','buy it'),'user')
    def test_asks(self):
        for s in ('Send message','Submit','Download','Download for Windows','setup-1.2.exe','OBS-Installer.msi','Install','Delete','Accept all','Post','Last ned','archive.zip','Run'):
            self.assertEqual(self.rule(s),'ask',s)
    def test_goes_on(self):
        for s in ('Downloads','Settings','Appearance','Home','Products','Next page'):
            self.assertEqual(self.rule(s),'',s)

class Clicking(Case):
    async def test_plain(self):
        self.assertEqual(await me.press('Settings',eyes.target()),'Clicked Settings.')
        self.assertEqual(self.clicked,['Settings'])
        self.assertEqual([d['state'] if d else '' for k,d in self.sent if k=='computer'],['looking','clicking',''])
    async def test_asks_first(self):
        said = await me.press('Send message',eyes.target())
        self.assertIn('Shall I click it?',said)
        self.assertEqual(self.clicked,[])
        self.assertEqual(await eyes.pending['run'](self.emit),'Clicked Send message.')
        self.assertEqual(self.clicked,['Send message'])
    async def test_no(self):
        await me.press('Send message',eyes.target())
        eyes.pending['no']()
        await asyncio.sleep(0)
        self.assertEqual(self.clicked,[])
        self.assertIsNone(self.sent[-1][1])
    async def test_yours(self):
        self.found = [item('Buy now')]
        self.assertIn('press it yourself',await me.press('Buy now',eyes.target()))
        self.assertEqual((self.clicked,eyes.pending),([],None))
    async def test_closed_window(self):
        bank = eyes.Window(5,'Nettbank - Mozilla Firefox','firefox.exe',(0,0,900,700))
        with patch.object(eyes,'windows',lambda:[bank]):
            await me.press('Settings',eyes.target())
        self.assertEqual(self.clicked,[])
    async def test_not_there(self):
        self.assertIn('cannot find',await me.press('Banana',eyes.target()))
    async def test_by_its_text(self):
        me.read.return_value = [[('View',(10,10,30,12)),('Basket',(45,10,40,12))]]
        spot,_ = await me.find('View Basket',W)
        self.assertEqual((spot.label,spot.rect),('View Basket',(10,10,75,12)))
        eyes.locate.assert_not_called()
    async def test_two_places(self):
        me.read.return_value = [[('Open',(10,10,30,12))],[('Open',(10,90,30,12))]]
        with self.assertRaises(eyes.Problem):
            await me.find('Open',W)
    async def test_running_text_is_no_button(self):
        me.read.return_value = [[(w,(n*40,10,30,12)) for n,w in enumerate('please never press Basket when you are away'.split())]]
        self.assertIsNone((await me.find('Basket',W))[0])

    async def test_the_way_from_a_sentence(self):
        with patch.object(eyes,'act',me.act):
            self.assertEqual(await eyes.act('click',dict(what='settings',window=''),self.emit,{}),'Clicked Settings.')
            self.assertEqual(await eyes.act('click',dict(what='banana',hwnd=77,otherwise='Not on this page.'),self.emit,{}),'Not on this page.')
            self.assertEqual(await eyes.act('click',dict(what='settings',hwnd=5),self.emit,{}),'That window is gone.')
            with patch.object(registry,'disabled',{'find_and_click'}):
                self.assertIn('Shall I press it?',await eyes.act('click',dict(what='settings',window=''),self.emit,{}))
        self.assertEqual(self.clicked,['Settings'])

    async def test_a_website_without_the_helper(self):
        page = sys.modules['jarvis_plugin_firefox_page']
        self.assertFalse(hasattr(registry.tools['firefox_page'][2],'_eyes'))          # only in the running Maya
        with patch.object(eyes,'act',me.act),patch.dict(registry.tools):
            me.settle()
            me.settle()
            fn = registry.tools['firefox_page'][2]
            with self.assertRaisesRegex(RuntimeError,'could not find that on the page'):
                await fn(action='click',text='Settings')
            with self.assertRaises(Exception) as other:
                await fn(action='menu')
            self.assertNotIn('could not find',str(other.exception))
            __import__('inspect').signature(fn).bind(action='click',text='x')
        self.assertIn(page.ERRORS['helper'],page.ERRORS.values())

class Guiding(Case):
    async def test_steps(self):
        answers = [dict(finished=False,n=3,name='Settings',say='Click Settings.'),dict(finished=False,n=9,name='Moon',say='Look for Appearance on the left.'),dict(finished=True,n=0,name='',say='')]
        with patch.object(me,'think',AsyncMock(side_effect=answers)) as ask:
            first = await me.guide_me('turn on dark mode')
            self.assertIn('Click Settings. It is',first)
            self.assertIn('Say next',first)
            self.assertEqual(await me.guide_next(),'Look for Appearance on the left.')
            self.assertIn('1. Click Settings.',ask.call_args[0][0])
            self.assertIn('looks done',await me.guide_next())
        self.assertIsNone(me.guide)
        self.assertEqual(self.clicked,[])
    async def test_stopped_while_he_thinks(self):
        async def slow(*a):
            await me.stop_guide()
            return dict(finished=False,n=1,name='Downloads',say='Click Downloads.')
        with patch.object(me,'think',slow):
            with self.assertRaises(asyncio.CancelledError):
                await me.guide_me('get the file')
        self.assertIsNone(me.guide)

    async def test_he_hears_what_changed(self):
        self.found = [item('Dark mode','CheckBox'),item('Back','Hyperlink')]
        state = {'1':'off'}
        with patch.object(me,'states',AsyncMock(side_effect=lambda w:dict(state))),patch.object(me,'think',AsyncMock(return_value=dict(finished=False,n=1,name='Dark mode',say='Click Dark mode.'))) as ask:
            await me.guide_me('turn on dark mode')
            self.assertIn('1. Dark mode (CheckBox, off)',ask.call_args[0][0])
            self.assertNotIn('What changed',ask.call_args[0][0])
            self.assertIn('Click Dark mode',await me.guide_next(look=True))          # he only could not find it
            self.assertEqual(ask.await_count,2)
            self.assertIn('could not find what you meant',ask.call_args[0][0])
            self.assertIn('What changed since then: nothing',ask.call_args[0][0])
            self.assertIn('cannot see whether that worked',await me.guide_next())    # never blindly the same click twice
            self.assertIn('says that he did',ask.call_args[0][0])
            state['1'] = 'on'
            said = await me.guide_next()                                             # it worked. The same step again would switch it off
            self.assertIn('Dark mode is now on',ask.call_args[0][0])
            self.assertIn('did that already',ask.call_args[0][0])
            self.assertEqual(ask.await_count,5)
            self.assertIn('no new step',said)
            self.assertIsNotNone(me.guide)
            ask.return_value = dict(finished=True,n=0,name='',say='')
            self.assertIn('looks done',await me.guide_next())
    async def test_other_words_for_the_same_step(self):
        self.found = [item('Lamp','Hyperlink'),item('Chair','Hyperlink'),item('Sort')]
        with patch.object(me,'think',AsyncMock(side_effect=[dict(finished=False,n=3,name='Sort',say='Click Sort.'),dict(finished=False,n=3,name='Sort',say='Press Sort to sort them.'),dict(finished=True,n=0,name='',say='')])) as ask:
            await me.guide_me('sort them')
            self.found = [self.found[1],self.found[0],self.found[2]]
            self.assertIn('looks done',await me.guide_next())
            self.assertIn('in another order',ask.call_args[0][0])
    async def test_no_circles(self):
        """On a page that does not tell its switches: away and back again is no reason to click the switch once more."""
        text,tab = dict(finished=False,n=1,name='Large text',say='Click Large text.'),dict(finished=False,n=2,name='General',say='Click General.')
        self.found = [item('Large text'),item('General')]
        with patch.object(me,'think',AsyncMock(side_effect=[text,tab,text])):
            await me.guide_me('make the text bigger')
            await me.guide_next()
            self.assertIn('cannot see whether that worked',await me.guide_next())
    async def test_thinking_has_an_end(self):
        async def long(payload):
            await asyncio.sleep(5)
            yield {}
        with patch.object(agent,'native',long),patch.object(me,'PONDER',.05),patch.object(brains,'active',('','qwen3:8b')),patch.object(team,'gaming',False),patch.object(tasks,'ask_json',AsyncMock(return_value=dict(say='quick'))):
            self.assertEqual(await me.think('x'),dict(say='quick'))
    async def test_done_before_it_began(self):
        with patch.object(me,'states',AsyncMock(return_value={})),patch.object(me,'think',AsyncMock(return_value=dict(finished=True,n=0,name='',say=''))):
            self.assertIn('done already',await me.guide_me('turn on dark mode'))
        self.assertIsNone(me.guide)
    async def test_he_really_thinks_first(self):
        """brains.think switches thinking off for the usual brain. The guide must not go that way."""
        sent = []
        async def native(payload):
            sent.append(payload)
            yield dict(content='',thinking='private')
            yield dict(content='{"finished":false,"n":1,"name":"Downloads","say":"Click Downloads."}')
        with patch.object(agent,'native',native),patch.object(brains,'active',('','qwen3:8b')),patch.object(team,'gaming',False):
            self.assertEqual((await me.think('x'))['say'],'Click Downloads.')
        self.assertIs(sent[0]['think'],True)
        async def broken(payload):
            raise RuntimeError('no')
            yield
        with patch.object(agent,'native',broken),patch.object(brains,'active',('','qwen3:8b')),patch.object(team,'gaming',False),patch.object(tasks,'ask_json',AsyncMock(return_value=dict(say='quick'))):
            self.assertEqual(await me.think('x'),dict(say='quick'))

    async def test_no_video_that_nobody_asked_for(self):
        """25 December: an answer that the guide did not know went to the model, and that made a video of the last picture."""
        self.assertIn('generate_video',team.tools_for(team.BOTS['jarvis']))
        seen = []
        async def old(question,*a):
            seen.append(team.tools_for(team.BOTS['jarvis']))
            return 'talk'
        async def say(text):
            await me.before(text,text,[],self.emit,None,None,None,{},None)
            return seen.pop()
        with patch.object(me,'_hear',old):
            self.assertIn('generate_video',await say('hmm, the thing with the moon'))      # no guide, nothing changes
            me.guide = me.Guide('x',77)
            less = await say('hmm, the thing with the moon')
            self.assertEqual({'generate_video','generate_image','build_in_blender'}&less,set())
            self.assertTrue(less)
            self.assertNotIn('generate_image',await say('what is that picture for'))
            for s in ('draw me a wolf','animate the last image','I want another picture of it'):
                self.assertIn('generate_video',await say(s),s)
        self.assertIn('generate_video',team.tools_for(team.BOTS['jarvis']))
    async def test_it_did_not_work(self):
        with patch.object(me,'think',AsyncMock(return_value=dict(finished=False,n=3,name='Settings',say='Click Settings.'))) as ask:
            await me.guide_me('turn on dark mode')
            await me.guide_next(failed=True)
            self.assertIn('says that it did not work',ask.call_args[0][0])

class Stopping(unittest.IsolatedAsyncioTestCase):
    """The real way to the button, with a mouse that only pretends."""
    def setUp(self):
        import pyautogui
        self.at,self.hits = [10,10],[]
        def move(x,y,**k):
            self.at = [x,y]
        me.stopped.clear()
        for p in (patch.object(activity,'event',lambda *a:None),patch.object(eyes,'still',AsyncMock()),patch.object(eyes,'forward',lambda w:None),patch.object(eyes,'root_at',lambda x,y:77),
                  patch.object(pyautogui,'position',lambda:tuple(self.at)),patch.object(pyautogui,'moveTo',move),patch.object(pyautogui,'click',lambda x,y,**k:self.hits.append((x,y)))):
            p.start()
            self.addCleanup(p.stop)
        self.spot = eyes.Spot('Settings',(500,300,80,40),W,shot())
    async def test_clicks_in_the_middle(self):
        await me.click(self.spot)
        self.assertEqual(self.hits,[(540,320)])
    async def test_windows_presses_what_it_knows(self):
        self.spot.item = item('Settings')
        with patch.object(eyes,'press',AsyncMock()) as press:
            await me.click(self.spot)
        press.assert_awaited_once()
        self.assertEqual((self.hits,self.at),([],[540,320]))
    async def test_stop_on_the_way(self):
        work = asyncio.create_task(me.click(self.spot))
        await asyncio.sleep(.1)
        work.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await work
        self.assertEqual(self.hits,[])
        self.assertNotEqual(self.at,[540,320])
    async def test_esc_on_the_way(self):
        threading.Timer(.1,me.stopped.set).start()
        with self.assertRaises(eyes.Problem):
            await me.click(self.spot)
        self.assertEqual(self.hits,[])
    async def test_corner(self):
        import pyautogui
        with patch.object(pyautogui,'moveTo',side_effect=pyautogui.FailSafeException()):
            with self.assertRaisesRegex(eyes.Problem,'corner'):
                await me.click(self.spot)
        self.assertEqual(self.hits,[])
    async def test_something_in_front(self):
        with patch.object(eyes,'root_at',lambda x,y:5):
            with self.assertRaises(eyes.Problem):
                await me.click(self.spot)
        self.assertEqual(self.hits,[])
    async def test_a_hand_on_the_mouse(self):
        import pyautogui
        with patch.object(pyautogui,'moveTo',lambda *a,**k:None):
            with self.assertRaisesRegex(eyes.Problem,'moved the mouse'):
                await me.click(self.spot)
        self.assertEqual(self.hits,[])

class Joining(unittest.IsolatedAsyncioTestCase):
    async def test_stop_ends_the_guide_and_a_new_sentence_does_not(self):
        class Session:
            def __init__(self):
                self.seen = []
            async def interrupt(self,reason='Stop'):
                self.seen.append(reason)
            async def emit(self,kind,data):
                self.seen.append(kind)
        me.join(types.SimpleNamespace(Session=Session))
        s,me.guide = Session(),me.Guide('x',77)
        await s.interrupt('new command')
        self.assertTrue(me.guide)
        await s.interrupt()
        self.assertIsNone(me.guide)
        self.assertEqual(s.seen,['new command','Stop','computer'])

@unittest.skipUnless(sys.platform=='win32','Windows only')
class Reading(unittest.IsolatedAsyncioTestCase):
    async def test_words_and_places(self):
        image = Image.new('RGB',(900,300),'white')
        ImageDraw.Draw(image).text((600,200),'View basket',fill='black',font=ImageFont.truetype('segoeui.ttf',20))
        start = time.monotonic()
        lines = await me.read(eyes.Shot(image,(1920,40),W))
        rect = me.written('view basket',lines)
        self.assertLess(time.monotonic()-start,8)
        self.assertTrue(2515<=rect[0]<=2530 and 235<=rect[1]<=255 and 80<=rect[2]<=125,rect)

if __name__=='__main__':
    unittest.main()
