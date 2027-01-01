"""The open webcam with a pretend camera and pretend hands: signs, waiting, frames in memory, the gesture mouse and "what am I holding"."""
import asyncio
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest.mock import AsyncMock,Mock,patch
import numpy as np
import activity,agent,eyes,main,registry,routing,team,teach_mode
import webcam_vision as webcam
import test_eyes

registry.discover()

def hand(up=(),thumb='in',spread=.09,at=(.5,.8),size=.2):
    """21 points of an upright hand. up: the straight fingers, 0 for index to 3 for little finger. thumb: in, side or up."""
    x,y = at
    p = [(x,y)]+[None]*20
    p[1],p[2] = (x-.25*size,y-.2*size),(x-.45*size,y-.5*size)
    p[3],p[4] = dict(side=((x-.8*size,y-.75*size),(x-1.15*size,y-.95*size)),up=((x-.45*size,y-1.1*size),(x-.43*size,y-1.65*size)))\
        .get(thumb,((x-.3*size,y-.75*size),(x-.1*size,y-.8*size)))
    p[3],p[4] = p[3],p[4]
    for f in range(4):
        base = x+(f-1)*.25*size
        lean = (f-1.5)*spread*(1 if f in up else 0)
        p[5+4*f] = base,y-size
        if f in up:
            for n,far in enumerate((1.5,1.8,2.1)):
                p[6+4*f+n] = base+lean*(n+1)/3,y-far*size
        else:
            for n,far in enumerate((1.3,1.05,.75)):
                p[6+4*f+n] = base,y-far*size
    return p
PALM,PEACE,FIST,THUMB = hand((0,1,2,3),'side'),hand((0,1)),hand(),hand(thumb='up')

def pinch(x=.5,y=.5,closed=True):
    p = hand((1,2,3),at=(x,y+.3))
    p[8],p[4] = (x,y),(x+(.01 if closed else .15),y+.005)
    p[6] = (x,y+.1)
    return p

class Signs(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory();self.addCleanup(d.cleanup)
        p = patch.object(webcam,'CHOSEN',Path(d.name)/'g.json');p.start();self.addCleanup(p.stop)
    def test_shapes(self):
        for want,p in (('palm',PALM),('peace',PEACE),('fist',FIST),('thumb',THUMB),('point',hand((0,))),('three',hand((0,1,2),spread=.3)),('',hand((0,1,2,3),'in')),('',hand((0,1),spread=0))):
            self.assertEqual(webcam.sign_of(p),want)
            self.assertEqual(webcam.sign_of([(1.7-x,y) for x,y in p]),want)      # the other hand
            self.assertEqual(webcam.sign_of([(x*2,y*2) for x,y in p]),want)      # closer to the camera
        down = [(x,1.6-y) for x,y in THUMB]
        self.assertNotIn(webcam.sign_of(down),('thumb','palm','peace'))          # thumbs down is no yes
        self.assertEqual(webcam.sign_of([(0,0)]*21),'')
        self.assertTrue(webcam.pinched(pinch()))
        for p in (PALM,FIST,PEACE,THUMB,pinch(closed=False)):
            self.assertFalse(webcam.pinched(p))

    def play(self,h,*parts):
        """parts: (sign, seconds). 20 times a second. Returns the actions and when they came."""
        now,out = 100,[]
        for sign,seconds in parts:
            for _ in range(round(seconds*20)):
                hit = h.feed(sign,now)
                if hit:
                    out.append((hit[0],round(now-100,2)))
                now += .05
        return out

    def test_held_long_enough(self):
        new = lambda:webcam.Holding(webcam.DEFAULT)
        self.assertEqual(self.play(new(),('palm',.9),('',2)),[])
        self.assertEqual(self.play(new(),('palm',5)),[('interrupt',1.0)])                             # once, however long it stays up
        self.assertEqual(self.play(new(),('palm',.6),('',.2),('palm',.6)),[('interrupt',1.0)])        # the tracker lost it for a moment
        self.assertEqual(self.play(new(),('palm',.6),('',.6),('palm',.6)),[])
        self.assertEqual(self.play(new(),('fist',1.2),('palm',.5),('fist',1.2)),[])                   # another sign starts again
        self.assertEqual([a for a,_ in self.play(new(),('fist',2),('',1),('fist',2))],['mic','mic'])
        self.assertEqual(self.play(new(),('peace',.8),('',.4),('peace',.8)),[('describe',.6)])        # too soon after the first
        self.assertEqual(self.play(webcam.Holding(dict(webcam.DEFAULT,palm=('off',1))),('palm',3)),[])

    def test_your_own_settings(self):
        with patch.object(webcam,'env',lambda k,d='':{'GESTURE_PALM':'mic,2','GESTURE_FIST':'off','GESTURE_PEACE':'format disk,x','GESTURE_THUMB':',99'}.get(k,d)):
            self.assertEqual(webcam.settings(),dict(palm=('mic',2),thumb=('approve',5),peace=('describe',.6),fist=('off',1.5),point=('off',1),three=('off',1)))

    def test_changed_by_the_user(self):
        with patch.object(webcam,'camera',types.SimpleNamespace(holding=webcam.Holding(webcam.DEFAULT))):
            self.assertEqual(webcam.change('fist','say:pause the music',.5),('say:pause the music',.5))
            webcam.change('three','clip')
            webcam.change('palm',hold=99)
            now = webcam.settings()
            self.assertEqual((now['fist'],now['three'],now['palm'],now['thumb']),(('say:pause the music',.5),('clip',1),('interrupt',5),('approve',.8)))
            self.assertEqual(webcam.camera.holding.rules,now)                    # at once, also with the camera open
            self.assertEqual([a for a,_ in self.play(webcam.camera.holding,('fist',1))],['say:pause the music'])
            for bad in ('say:delete all my files','say:buy it','say:go live','say:send an email to Bob','say:yes','say:','format','say:start the stream'):
                with self.assertRaises(webcam.Problem,msg=bad):
                    webcam.change('fist',bad)
            for sign,hold in (('elbow',1),('fist','fast'),('fist',float('nan'))):
                with self.assertRaises(webcam.Problem):
                    webcam.change(sign,'mic',hold)
            self.assertEqual(webcam.settings()['fist'],('say:pause the music',.5))
            self.assertEqual({r['sign']:(r['action'],r['text']) for r in webcam.signs()['rows']}['fist'],('say','pause the music'))
            webcam.CHOSEN.write_text('{broken')
            self.assertEqual(webcam.settings(),webcam.DEFAULT)
            webcam.reset()
            self.assertFalse(webcam.CHOSEN.exists())

    async def spoken(self,*sentences):
        return [await registry.tools[n][2](**a) for n,a in map(routing.direct,sentences)]
    def test_changed_by_voice(self):
        got = asyncio.run(self.spoken('make the fist pause the music','when I make a peace sign, mute my microphone','hold the palm for 2 seconds','turn off the thumbs up','set thumbs up to delete all my files','what do my hand signs do'))
        self.assertEqual(got[:4],['Fist, held for 1.5 seconds, now means: "pause the music".','Peace sign, held for 0.6 seconds, now means: microphone on or off.','Open palm, held for 2 seconds, now means: stop talking and listen.','Thumbs up does nothing now.'])
        self.assertIn('Not with a hand sign',got[4])
        self.assertIn('Fist: "pause the music"',got[5])
        self.assertIn('at first',asyncio.run(self.spoken('reset my hand signs'))[0])
        self.assertEqual(webcam.settings(),webcam.DEFAULT)
        for s in ('make a fist','change the volume','turn off the sound','make me a sandwich','hold on for 5 seconds','when I say stop you stop','set a timer for 5 minutes'):
            self.assertNotIn((routing.direct(s) or ('',))[0],('set_hand_sign','hand_signs'),s)
        self.assertIn('set_hand_sign',team.HIDDEN)

    def test_air_mouse(self):
        moves,clicks = [],[]
        m = webcam.AirMouse(lambda x,y:moves.append((x,y)),lambda:clicks.append(1))
        def go(*rows,t=[0]):
            for p in rows:
                t[0] += .04
                m.feed(p,t[0])
        go(*[pinch(.5+i*.02,.5,False) for i in range(8)])
        self.assertEqual((moves,clicks),([],[]))                                 # an open hand moves nothing
        go(*[pinch(.5+i*.02,.5) for i in range(15)],pinch(.8,.5,False))
        self.assertGreater(sum(x for x,_ in moves),400)
        self.assertLess(abs(sum(y for _,y in moves)),5)
        self.assertEqual(clicks,[])
        moves.clear()
        go(*[pinch(.5,.5)]*4,pinch(.5,.5,False))
        self.assertEqual((moves,clicks),([],[1]))                                # a short pinch
        go(*[pinch(.5,.5)]*30,pinch(.5,.5,False))
        go(*[pinch(.5,.5)]*4,None)
        self.assertEqual(clicks,[1])                                             # a long one, or a hand that is gone, is no click

class Cam:
    """cv2.VideoCapture."""
    made,works = [],True
    picture = np.full((720,1280,3),90,np.uint8)
    def __init__(self,*a):
        self.released = False
        Cam.made.append(self)
    def set(self,*a): pass
    def read(self):
        time.sleep(.01)
        return Cam.works,Cam.picture.copy() if Cam.works else None
    def release(self): self.released = True

class Open(test_eyes.Base):
    def setUp(self):
        super().setUp()
        Cam.made,Cam.works,Cam.picture = [],True,np.full((720,1280,3),90,np.uint8)
        self.points = None
        find = lambda frame,stamp:self.points
        self.heard,self.signs = [],[]
        async def emit(kind,data): self.heard.append((kind,data))
        async def sign(action,held): self.signs.append(action)
        self.host = types.SimpleNamespace(emit=emit,sign=sign,say=AsyncMock(),free=lambda:True)
        for p in (patch('cv2.VideoCapture',Cam),patch.object(webcam,'tracker',lambda:find),patch.multiple(webcam,camera=None,host=self.host,_watch=None,CHOSEN=Path('/nowhere/g.json')),patch.object(webcam,'MODEL',Path(__file__))):
            p.start();self.addCleanup(p.stop)
    async def asyncTearDown(self):
        await webcam.close_camera()
    async def until(self,check,seconds=4):
        for _ in range(int(seconds*50)):
            if check():
                return
            await asyncio.sleep(.02)
        self.fail('did not happen')

    async def test_open_and_close(self):
        self.assertIn('I can see you',await self.say('Maya, open webcam'))
        self.assertTrue(webcam.on())
        self.assertEqual(self.heard[0][1]['on'],True)
        self.assertIn('already',await self.say('watch me'))
        self.assertEqual(len(Cam.made),1)
        began = time.monotonic()
        await asyncio.sleep(.2)
        self.assertLess(time.monotonic()-began,.4)                               # the loop of Maya is not held up
        self.assertLessEqual(len(webcam.camera.frames),12)
        self.assertGreater(webcam.camera.count,8)
        cam = webcam.camera
        self.assertIn('off',await self.say('Maya, stop watching'))
        await self.until(lambda:Cam.made[0].released)
        self.assertEqual((webcam.on(),len(cam.frames),self.heard[-1]),(False,0,('webcam',dict(on=False))))

    async def test_no_camera(self):
        Cam.works = False
        with patch.object(webcam.time,'sleep',lambda s:None):
            self.assertIn('not available',await self.say('open the webcam'))
        self.assertIsNone(webcam.camera)

    async def test_camera_pulled_out(self):
        await self.say('open the webcam')
        Cam.works = False
        await self.until(lambda:self.host.say.await_count,6)
        self.assertFalse(webcam.on())

    async def test_without_the_hand_tracker(self):
        def none(): raise webcam.Problem(webcam.SETUP)
        with patch.object(webcam,'tracker',none):
            await self.say('open the webcam')
            await self.until(lambda:webcam.camera.hands_note)
        self.assertTrue(webcam.on())
        self.assertEqual((webcam.state()['hands'],webcam.state()['note']),(False,webcam.SETUP))

    async def test_what_am_i_holding(self):
        """No question first, the newest picture, and the camera is not opened a second time."""
        await self.say('open the webcam')
        Cam.picture = np.full((720,1280,3),200,np.uint8)
        await asyncio.sleep(1)
        for s in ('What am I holding?','Look at this',"Read what's on this label",'what is this','look at this, please','what brand is this'):
            self.assertEqual(await self.say(s,'A red mug.'),'A red mug.',s)
            import base64,io
            from PIL import Image
            seen = Image.open(io.BytesIO(base64.b64decode(self.sent[0]['messages'][0]['images'][0])))
            self.assertGreater(seen.getpixel((50,50))[0],180)
            self.cloud.assert_not_called()                                       # what the camera sees is private
        self.assertEqual((len(Cam.made),self.sent[0]['model']),(1,'qwen3-vl:4b-instruct'))
        with patch.object(webcam,'env',lambda k,d='':'qwen2.5vl:7b' if k=='WEBCAM_VISION_MODEL' else d):
            await self.say('what am I holding','A mug.')
        self.assertEqual(self.sent[0]['model'],'qwen2.5vl:7b')

    async def test_closed_camera_still_asks(self):
        self.assertIn('Shall I look through the camera',await self.say('What am I holding?'))
        self.assertEqual(Cam.made,[])
        self.assertIn('Shall I look through the camera',await self.say('what am I doing on the camera'))
        self.assertEqual(webcam.about('what is this window'),'')
        self.assertEqual(webcam.about('what am I doing now'),'')                 # closed: that is the calendar

    async def test_what_am_i_doing(self):
        """Robin's log of 21:07: this went to the calendar three times, with the camera open."""
        await self.say('open the webcam')
        for s in ('what am I doing','What am I doing now?','what am I doing right now','what am I doing on the camera','Maya, what am I doing in front of the camera?','tell me what I am doing','can you see what I am doing','describe what I am doing right now','how do I look',
                  'what do I look like','what am I wearing today','who is in the room','is anyone behind me','how many people do you see','what is on my head','do you see me','can you see me now','what do you see on my webcam','what color is my shirt'):
            self.assertEqual(await self.say(s,'You are waving.'),'You are waving.',s)
        self.assertIn('what color is my shirt',self.sent[0]['messages'][0]['content'])
        await self.say('and now?','You sit still.')
        self.assertIn('what color is my shirt',self.sent[0]['messages'][0]['content'])
        for s in ('what am I doing today','what am I doing tomorrow','what am I doing on Friday','what am I doing at 5','what is on my calendar','what time is it','what is on my screen','look at my calendar','describe my calendar','what do I have to do now','what is a webcam','how much does a webcam cost'):
            self.assertEqual(webcam.about(s),'',s)

    async def test_other_ways_to_ask(self):
        """Robin's log of 21:40: with the camera open, he looked at the screen instead."""
        vision = sys.modules['jarvis_plugin_vision']
        await self.say('open the webcam')
        for s in ('tell me what I have in my hand','can you tell me what I am holding right now','what do you see in my hands','is this thing in front of me a phone','can you see my new hat','what object am I holding up to you','which hand am I holding it in'):
            self.assertEqual(webcam.about(s),s)
        for s in ('do you see the weather in Oslo','can you look up my face cream','what am I doing tomorrow','see you later','can you see if the shop is open','is there a meeting in front of me','what is the price of this thing','who is live','play music','what time is it','what is in my mail','thank you'):
            self.assertEqual(webcam.about(s),'',s)
        look,screen = AsyncMock(return_value='A mug.'),AsyncMock(return_value='A window.')
        with patch.object(webcam,'look',look),patch.object(eyes,'look',screen):
            for text,want in (('and what about that one','A mug.'),('what does the error on my screen say','A window.')):
                token = vision.journal.current.set(types.SimpleNamespace(text=text))
                self.assertEqual(await vision.inspect_view('screen','What is it?'),want)
                vision.journal.current.reset(token)
            await webcam.close_camera()
            token = vision.journal.current.set(types.SimpleNamespace(text='and what about that one'))
            self.assertEqual(await vision.inspect_view('screen','What is it?'),'A window.')
            vision.journal.current.reset(token)

    async def test_toggle(self):
        toggle = registry.tools['toggle_continuous_watch'][2]
        self.assertEqual(routing.direct('toggle continuous watch'),('toggle_continuous_watch',{}))
        self.assertIn('keep watching',await toggle())
        self.assertTrue(webcam.watching())
        self.assertIn('stopped',await toggle())
        self.assertFalse(webcam.watching())
        self.assertIn('toggle_continuous_watch',team.HIDDEN)
        self.assertIn('toggle_continuous_watch',registry.PC_ONLY)

    async def test_sign_reaches_jarvis(self):
        await self.say('open the webcam')
        wide = 1280/720
        self.points = [(1-x/wide,y) for x,y in PALM]
        await self.until(lambda:self.signs)
        await asyncio.sleep(.6)
        self.assertEqual(self.signs,['interrupt'])
        jpg = webcam.camera.small(Cam.picture)
        self.assertEqual(jpg[:2],b'\xff\xd8')
        numbers = [(await webcam.camera.picture(0))[0]]
        for _ in range(3):
            n,data = await webcam.camera.picture(numbers[-1])
            self.assertEqual(data[:2],b'\xff\xd8')
            numbers.append(n)
        self.assertEqual(sorted(set(numbers)),numbers)                           # always a newer one
        await asyncio.sleep(.3)
        self.assertLessEqual(webcam.camera.count-(await webcam.camera.picture(numbers[-1]))[0],4)      # nothing piled up meanwhile
        self.assertRegex(webcam.camera.report(),r'^1280x720 / camera \d+ a second / page \d+ a second')
        with patch.object(team,'game',('Game',1)):                               # no hands in a game
            self.points = [(1-x/wide,y) for x,y in FIST]
            await asyncio.sleep(2)
        self.assertEqual(self.signs,['interrupt'])

    async def test_gesture_mouse(self):
        self.assertIn('is on',await self.say('enable gesture mouse'))
        self.assertTrue(webcam.camera.mouse.on)
        self.assertIn('is off',await self.say('turn off the gesture mouse'))
        self.assertFalse(webcam.camera.mouse.on)

    async def test_keep_watching(self):
        asked = []
        async def ask(prompt,images,*a,**kw):
            asked.append(len(images))
            return dict(new=True,say='You hold up a blue book.')
        clock = [1000]
        with patch.object(webcam,'number',lambda n,d,a,b:.05 if n=='WATCH_SECONDS' else d),patch.object(eyes,'ask',ask):
            self.assertIn('keep watching',await self.say('Maya, keep watching and tell me if anything changes'))
            await asyncio.sleep(.6)
            self.assertEqual(asked,[])                                           # nothing changed, so the model rests
            Cam.picture = Cam.picture.copy();Cam.picture[200:600,400:900] = 230
            await self.until(lambda:self.host.say.await_count)
            await asyncio.sleep(.5)
            self.assertEqual((asked,self.host.say.await_args.args),([2],('You hold up a blue book.',)))
            self.assertIn('stopped commenting',await self.say('stop the commentary'))
            self.assertTrue(webcam.on() and not webcam.watching())

    def test_slow_camera(self):
        def run(hd,small):
            sizes = []
            p,now,fps = webcam.Pace(lambda w,h:sizes.append(w)),0,hd
            for _ in range(400):
                now += 1/(small if sizes[-1:]==[640] else hd)
                p.frame(now)
            return sizes,round(p.speed)
        self.assertEqual(run(30,30),([],30))
        self.assertEqual(run(8,30),([640],30))                                   # HD is too much for this camera
        self.assertEqual(run(12,12),([640,1280],12))                             # a dark room: keep HD, so text stays readable

    async def test_stuck_camera_is_opened_again(self):
        """Robin's log of 21:09: 2 pictures a second, and 21 after closing and opening."""
        class Slow(Cam):
            def read(self):
                time.sleep(.2 if len(Cam.made)==1 else .01)
                return True,Cam.picture.copy()
        with patch('cv2.VideoCapture',Slow),patch.object(webcam.Pace,'STUCK',8):
            await self.say('open webcam')
            await self.until(lambda:len(Cam.made)==2,15)
            self.assertTrue(Cam.made[0].released)
            count = webcam.camera.count
            await asyncio.sleep(.4)
            self.assertGreater(webcam.camera.count-count,10)
            self.assertFalse(webcam.camera.trouble)
        await webcam.close_camera()
        await self.until(lambda:Cam.made[1].released)

    def test_moving_is_not_new(self):
        a = np.zeros((36,64),np.float32);b = a.copy();b[5:25,10:40] = 90;c = a.copy();c[5:25,30:60] = 90
        w = webcam.Changes(a)
        self.assertEqual([w.check(x) for x in (a,b,c,b,b)],[False,False,False,False,True])
        w.learned(b)
        self.assertFalse(w.check(b))

    async def test_only_the_user_opens_it(self):
        for n in ('open_webcam','close_webcam','what_am_i_holding','keep_watching','gesture_mouse'):
            self.assertIn(n,team.HIDDEN)
        for n in ('open_webcam','what_am_i_holding','keep_watching','gesture_mouse'):
            self.assertIn(n,registry.PC_ONLY)

    def test_sentences(self):
        for s,want in (('open webcam','open_webcam'),('Maya, turn on the camera','open_webcam'),('watch me','open_webcam'),('close the webcam','close_webcam'),('turn the camera off','close_webcam'),
                       ('watch me do this','start_watching_demo'),('watch me once','start_watching_demo'),('air mouse off','gesture_mouse'),('Keep watching me and tell me when something changes','keep_watching'),('start watch mode','keep_watching'),('stop watch mode','keep_watching')):
            self.assertEqual((routing.direct(s) or ('',))[0],want,s)
        for s in ('stop watching','open the window','what is a webcam','buy a webcam','close the window','look up the weather'):
            self.assertNotIn((routing.direct(s) or ('',))[0],('open_webcam','close_webcam','keep_watching','gesture_mouse'),s)
        with patch.object(teach_mode,'recorder',object()):
            self.assertEqual(routing.direct('stop watching')[0],'stop_watching_demo')

class Answers(unittest.IsolatedAsyncioTestCase):
    """What a sign does in a session. Only a hand that went up after the question answers it."""
    def setUp(self):
        self.s = main.Session.__new__(main.Session)
        self.s.emit,self.s.receive,self.s.interrupt,self.s.say = AsyncMock(),AsyncMock(),AsyncMock(),AsyncMock()
        self.s.gate = main.Gate(AsyncMock())
        self.s.busy,self.s.asked,self.s.task = False,(0,''),None
        self.s.voice = Mock(enabled=True)
        for p in (patch.multiple(eyes,pending=None),patch.multiple(main.gcal,pending=None),patch.multiple(main.tasks,current=None),patch.object(activity,'event')):
            p.start();self.addCleanup(p.stop)

    async def test_simple_ones(self):
        await self.s.sign('interrupt',1)
        self.s.interrupt.assert_awaited_once()
        await self.s.sign('mic',1.5)
        self.assertEqual(self.s.receive.await_args.args,('micSet',False))
        await self.s.sign('describe',1)
        self.assertEqual(self.s.receive.await_args.args,('question','What am I holding?'))
        self.s.receive.reset_mock()
        await self.s.sign('approve',.8)
        self.s.receive.assert_not_awaited()                                      # nothing was asked

    async def test_own_sentence(self):
        await self.s.sign('say:pause the music',.5)
        self.assertEqual(self.s.receive.await_args.args,('question','pause the music'))
        self.s.receive.reset_mock()
        await self.s.sign('say:delete it',.5)                                    # also not when somebody writes it into the file
        eyes.propose('Shall I press it?',None)
        await self.s.sign('say:pause the music',.5)                              # a question waits: this is no answer
        self.s.receive.assert_not_awaited()

    async def test_yes_to_a_question(self):
        eyes.propose('The next step is Submit. Shall I press it?',None)
        self.s.asked = time.monotonic()-2,'The next step is Submit. Shall I press it?'
        await self.s.sign('approve',3)
        self.s.receive.assert_not_awaited()                                      # the thumb was up before the question
        await self.s.sign('approve',.8)
        self.assertEqual(self.s.receive.await_args.args,('question','Yes'))
        self.s.receive.reset_mock()
        for q in ('Shall I press Pay now?','Shall I press Place order?','Shall I delete the file?'):
            self.s.asked = time.monotonic()-2,q
            await self.s.sign('approve',.8)
        self.s.receive.assert_not_awaited()
        self.assertEqual(self.s.say.await_count,3)

    async def test_yes_to_a_window(self):
        for name,args,want in (('macro',dict(action='shortcut',keys='ctrl+s'),True),('change_file',dict(operation='delete',path='a'),None),('forget_everything',{},None)):
            job = asyncio.create_task(self.s.gate.ask(name,args))
            await asyncio.sleep(.02)
            await self.s.sign('approve',5)
            self.assertFalse(self.s.gate.pending[1].done())
            await self.s.sign('approve',.001)
            await asyncio.sleep(.02)
            self.assertEqual(job.done(),bool(want),name)
            if want:
                self.assertTrue(job.result())
            else:
                self.s.gate.resolve(self.s.gate.pending[0],False)
                self.assertFalse(await job)

if __name__=='__main__':
    unittest.main()
