"""The desk check and the themes. No camera, no ComfyUI, no sound: all of those are stand-ins, and the health log is empty."""
import asyncio
import sys
import tempfile
import time
import unittest
from collections import deque
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np
import main
import activity
import agent
import hud_theme
import music
import phone
import presence
import registry
import sfx
import team
import webcam_vision
main.discover()
suite = sys.modules['jarvis_plugin_comfy_automations']
log = sys.modules.get('jarvis_plugin_seizure_tracker')

class DeskTest(unittest.TestCase):
    def test_leaves_and_comes_back(self):
        d = presence.Desk(0,20)
        self.assertEqual([d.look(True,False,t) for t in (3,6)],['',''])
        self.assertEqual([d.look(False,False,t) for t in (9,15,24)],['']*3)
        self.assertEqual(d.look(False,False,27),'left')
        self.assertEqual(d.look(False,False,30),'')
        self.assertEqual(d.look(False,True,33),'')              # a curtain or a video on the screen is nobody
        self.assertEqual(d.look(True,False,36),'back')
    def test_looking_down_is_not_leaving(self):
        d = presence.Desk(0,20)
        self.assertEqual({d.look(False,True,t) for t in range(3,60,3)},{''})
    def test_movement_alone_ends(self):
        d = presence.Desk(0,20)
        said = [d.look(False,True,t) for t in range(3,120,3)]
        self.assertEqual(said.count('left'),1)

class Player:
    def __init__(self,playing=True):
        self.now,self.did = dict(session=True,playing=playing,title='Song',app='Spotify'),[]
    async def session(self,action='now'):
        if action!='now':
            self.did.append(action)
            self.now['playing'] = action=='play'
        return dict(self.now,done=True)

class WatchTest(unittest.IsolatedAsyncioTestCase):
    async def run_it(self,seen,player,timer=False,game=None,between=None):
        """seen: what each look finds. Returns what was said and logged."""
        said,looks = [],iter(seen)
        cam = SimpleNamespace(frames=deque([(0,np.zeros((72,128,3),np.uint8))]),points=None,points_at=0)
        async def emit(kind,data):
            said.append((kind,data))
        voice = SimpleNamespace(quiet=False,enabled=False,expect=lambda:said.append(('expect',1)),speak_local=lambda t:said.append(('spoken',t)))
        host = SimpleNamespace(emit=emit,free=lambda:True,voice=voice)
        done,loop = asyncio.Event(),asyncio.get_running_loop()
        def find(frame):
            try:
                return next(looks)
            except StopIteration:
                loop.call_soon_threadsafe(done.set)
                return True
        find.close = lambda:None
        async def show():
            pass
        volume = []
        async def touched(*a,**k):
            volume.append(a)
        with patch.object(webcam_vision,'camera',cam),patch.object(webcam_vision,'on',lambda:True),patch.object(webcam_vision,'host',host),patch.object(webcam_vision,'show',show), \
             patch.object(music,'session',player.session),patch.object(music,'volume',touched),patch.object(presence,'EVERY',.02),patch.object(presence,'patience',lambda:.1), \
             patch.object(presence,'LONG',0),patch.object(presence,'timing',lambda:timer),patch.object(team,'game',game):
            presence.desk = presence.Desk(time.monotonic(),.1)
            job = asyncio.create_task(presence.watch(cam,find))
            if between:
                await between(player)
            with __import__('contextlib').suppress(asyncio.TimeoutError):
                await asyncio.wait_for(done.wait(),.6 if timer or game else 6)
            await asyncio.sleep(.1)
            job.cancel()
            with __import__('contextlib').suppress(asyncio.CancelledError):
                await job
        if job.done() and not job.cancelled() and job.exception():
            raise job.exception()
        self.assertEqual(volume,[])                    # the sound of the PC is never touched
        return said
    GONE = [True]*3+[False]*14+[True]*2
    async def test_music(self):
        p = Player()
        said = await self.run_it(self.GONE,p)
        self.assertEqual(p.did,['pause','play'])
        self.assertIn(('spoken','Welcome back.'),said)
        self.assertNotIn(('expect',1),said)            # the microphone is off, so he does not listen
    async def test_paused_by_the_user(self):
        p = Player(playing=False)
        await self.run_it(self.GONE,p)
        self.assertEqual(p.did,[])
    async def test_timer_of_the_health_log(self):
        p = Player()
        said = await self.run_it(self.GONE,p,timer=True)
        self.assertEqual((p.did,said),([],[]))
    async def test_game(self):
        p = Player()
        await self.run_it(self.GONE,p,game=('ETS2',0))
        self.assertEqual(p.did,[])
    async def test_another_song(self):
        p = Player()
        async def change(p):
            until = time.monotonic()+4
            while not p.did and time.monotonic()<until:
                await asyncio.sleep(.01)
            p.now['title'] = 'Other'
        await self.run_it(self.GONE,p,between=change)
        self.assertEqual(p.did,['pause'])
    async def test_no_camera(self):
        async def no():
            raise webcam_vision.Problem('The camera is not available.')
        def find():
            f = lambda x:True
            f.close = lambda:None
            return f
        with patch.object(webcam_vision,'open_camera',no),patch.object(presence,'finder',find):
            self.assertEqual(await suite.webcam_watch(True),'The camera is not available.')
        self.assertFalse(presence.on())
        self.assertEqual(await suite.webcam_watch(False),'I was not watching your desk.')
    def test_real_model(self):
        if not presence.MODEL.is_file():
            self.skipTest('no face model')
        find = presence.finder()
        self.assertFalse(find(np.zeros((720,1280,3),np.uint8)))
        find.close()

class Words(unittest.TestCase):
    def test_sentences(self):
        for text,tool,args in (('Hey Maya, watch my desk','webcam_watch',dict(on=True)),('Turn on the desk check','webcam_watch',dict(on=True)),('Start webcam watch','webcam_watch',dict(on=True)),
                ('Pause my music when I leave','webcam_watch',dict(on=True)),('Stop watching my desk.','webcam_watch',dict(on=False)),('Turn off presence detection','webcam_watch',dict(on=False)),
                ('Are you watching my desk?','webcam_watch_state',{}),
                ('Set the theme to cyberpunk rain','set_hud_theme',dict(theme='cyberpunk rain')),('Change your theme to a deep ocean theme','set_hud_theme',dict(theme='deep ocean')),
                ('Use the northern lights theme please','set_hud_theme',dict(theme='northern lights')),('Make the HUD look like a volcano','set_hud_theme',dict(theme='volcano')),
                ('Stealth mode','set_hud_theme',dict(theme='stealth mode')),('Maya, activate stealth mode','set_hud_theme',dict(theme='stealth mode')),
                ('Exit stealth mode','set_hud_theme',dict(theme='standard')),('Standard theme','set_hud_theme',dict(theme='standard')),('Go back to the normal theme','set_hud_theme',dict(theme='standard')),
                ('Remove the theme','set_hud_theme',dict(theme='standard')),('Set the theme to Noctilux','set_hud_theme',dict(theme='standard')),('Go back to the previous theme','set_hud_theme',dict(theme='previous')),
                ('Paint a new background','set_hud_theme',dict(theme='this',new_picture=True)),('Which theme is this?','which_theme',{})):
            self.assertEqual(agent.direct(text),(tool,args),text)
    def test_half_a_sentence(self):
        for text in ('Set the theme','Set the theme to','Set the theme to the','Set theme','Set a theme','Set the theme to a','Change the theme','Set the theme to the theme','Use the theme','Use a new theme','Make a theme',
                'Make the page look like','Make the page look like a','Theme to','Set the theme to my','Switch to the theme','Set the theme to be','Set the theme please','Set your theme to like','Set the theme to something',
                'Set the theme to uh','Change the theme to another one','Set the theme to the one','Set the theme to it','Set the theme to and','Set the HUD theme','Set the HUD theme to','Change the look','I want a new theme'):
            self.assertEqual(suite.parse(text),('set_hud_theme',dict(theme='')),text)
        for name in ('cyberpunk rain','the matrix','a new hope','Tromsø','80s','ice','dark mode','better days'):
            self.assertTrue(hud_theme.real(name),name)
    def test_left_alone(self):
        for text in ('Activate Beast Mode','Activate Ghost Mode','Return to Local Mode','Open the webcam','Close the webcam','Stop the music','Pause the music','Set a timer for 10 minutes','Keep watching',
                'Stop watching','Play the theme of Interstellar','What is the theme of this book','Set the volume to 30','What is the weather','Gaming mode','Watch this video','Stop','Take a look at my screen'):
            self.assertIsNone(suite.parse(text),text)
    def test_health_log_first(self):
        if not log:
            self.skipTest('no health log')
        for text in ('She has a seizure','She is having a seizure','The seizure is over','Attack still ongoing'):
            self.assertIsNone(suite.parse(text),text)
        for text in ('Watch my desk','Stealth mode','Set the theme to cyberpunk rain'):
            self.assertIsNone(log.parse(text),text)
    def test_phone_and_chatbots(self):
        token = registry.device.set('phone')
        try:
            self.assertTrue(registry.away('webcam_watch'))
        finally:
            registry.device.reset(token)
        self.assertNotIn('webcam_watch',team.tools_for(team.BOTS['jarvis']))

class Themes(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.sent = []
        async def send_json(d):
            self.sent.append(d)
        async def emit(kind,data):
            self.sent.append(dict(kind=kind,data=data))
        async def announce(text,private=True):
            self.sent.append(dict(kind='said',data=text))
        self.here = SimpleNamespace(ws=SimpleNamespace(closed=False,send_json=send_json),task=None,emit=emit,announce=announce)
        for p in (patch.object(hud_theme,'FOLDER',self.folder),patch.object(hud_theme,'CURRENT',self.folder/'current.json'),patch.object(suite,'session',lambda:self.here),patch.object(sfx,'play',lambda n:self.sent.append(dict(kind='sound',data=n)))):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(hud_theme.dress_sounds,'')
    NAMES = ('cyberpunk rain','stealth mode','ocean','fire','gold','forest','zzz','warm library','space station','pink','matrix','ice','Tromsø om natten','a'*60)
    def test_colours_can_be_read(self):
        for name in self.NAMES:
            t = hud_theme.make(name)['tone']
            self.assertGreaterEqual(hud_theme.contrast(t[0],hud_theme.VOID),5.5,name)
            self.assertGreaterEqual(hud_theme.contrast(t[3],hud_theme.VOID),5.5,name)
            self.assertGreaterEqual(hud_theme.contrast(t[2],hud_theme.VOID),10,name)
    def test_a_white_picture_becomes_dark(self):
        from PIL import Image
        for colour in ((255,255,255),(250,240,20),(40,40,60)):
            Image.new('RGB',(1000,1000),colour).save(self.folder/'x.png')
            row = hud_theme.make('zzz')
            hud_theme.wallpaper(self.folder/'x.png',row)
            with Image.open(hud_theme.picture(row)) as im:
                self.assertEqual(im.size,hud_theme.SIZE)
                worst = tuple(v/255 for v in im.getpixel((900,500)))
            self.assertGreaterEqual((hud_theme.light(hud_theme.INK)+.05)/(hud_theme.light(worst)+.05),5)
    def test_sounds(self):
        loudness = lambda n:float(np.sqrt((sfx.make(n)**2).mean()))
        length = lambda n:len(sfx.make(n))/sfx.RATE
        plain,error = loudness('done'),sfx.CUES['error']
        for name in self.NAMES:
            hud_theme.dress_sounds(name)
            self.assertGreaterEqual(loudness('done'),plain*.95,name)
            self.assertGreaterEqual(length('done'),.24,name)
            self.assertLess(length('done'),1,name)
            self.assertEqual(sfx.CUES['error'],error)
            self.assertGreater(max(p[0] for p in sfx.CUES['done']),450)
            with patch.object(presence,'timing',lambda:True):            # the sound that the user knows
                self.assertTrue(np.array_equal(sfx.samples('done')[0],sfx.make('alarm')))
        hud_theme.dress_sounds('')
        self.assertEqual({k:v for k,v in sfx.CUES.items() if k!='alarm'},hud_theme.STANDARD)
    async def test_on_and_back(self):
        with patch.object(suite,'busy',lambda:'because of a test'):
            said = await suite.set_hud_theme('ocean')
            self.assertIn('because of a test',said)
            await suite.set_hud_theme('forest')
            self.assertEqual(hud_theme.chosen(),dict(now='forest',before='ocean'))
            await suite.set_hud_theme('previous')
            self.assertEqual(hud_theme.chosen()['now'],'ocean')
            self.assertEqual(await suite.set_hud_theme('standard'),'Back to Noctilux.')
            self.assertEqual(self.sent[-2],dict(kind='theme',data=dict(name='')))
            self.assertIn('standard look',await suite.set_hud_theme('this',True))
    async def test_no_name_changes_nothing(self):
        with patch.object(suite,'busy',lambda:'because of a test'):
            await suite.set_hud_theme('ocean')
            sent = len(self.sent)
            for theme in ('','  ','the','to','Theme','the new one'):
                self.assertIn('which theme',await suite.set_hud_theme(theme))
            self.assertEqual((len(self.sent),hud_theme.chosen()['now'],suite.painting),(sent,'ocean',None))
            self.assertEqual([p.name for p in self.folder.glob('*.json') if p.name!='current.json'],[hud_theme.slug('ocean')+'.json'])
    def test_an_old_empty_name_is_the_standard(self):
        hud_theme.CURRENT.write_text('{"now": "the", "before": "ocean"}',encoding='utf-8')
        self.assertEqual(hud_theme.chosen(),dict(now='',before='ocean'))
    def test_a_black_painting_becomes_visible(self):
        from PIL import Image,ImageDraw
        image = Image.new('RGB',(1920,1080),(9,11,13))
        d = ImageDraw.Draw(image)
        d.rectangle((0,600,1920,1080),fill=(3,4,4))
        d.rectangle((900,300,904,304),fill=(255,230,150))                        # a lamp
        image.save(self.folder/'x.png')
        row = hud_theme.make('zzz')
        hud_theme.wallpaper(self.folder/'x.png',row)
        with Image.open(hud_theme.picture(row)) as im:
            light = lambda x,y:hud_theme.light(tuple(v/255 for v in im.convert('RGB').getpixel((x,y))))
            sky,land = light(500,200),light(500,900)
            patch_light = max(light(x,y) for x in range(5,1920,60) for y in range(5,1080,60))
        self.assertGreater(sky,.02)
        self.assertGreater(sky,land*2)
        self.assertLessEqual(patch_light,hud_theme.DARK*1.1)
    async def paint(self,render):
        async def nothing():
            pass
        with patch.object(suite,'busy',lambda:''),patch.object(suite,'hub',lambda:None),patch.object(suite.comfy(),'render',render),patch.object(suite.comfy(),'give_back',nothing):
            said = await suite.set_hud_theme('zzz')
            await suite.painting['task']
        return said
    async def test_picture(self):
        from PIL import Image
        async def render(prompt,workflow,out):
            self.assertIn('zzz',prompt)
            self.assertEqual(workflow,'hud_theme_api.json')
            Image.new('RGB',(1920,1088),(200,30,30)).save(out/'a.png')
            return [out/'a.png']
        said = await self.paint(render)
        self.assertIn('painting',said)
        last = [d['data'] for d in self.sent if d['kind']=='theme'][-1]
        self.assertTrue(last['wall'].startswith('data:image/jpeg;base64,'))
        self.assertGreater(hud_theme.rgb(last['tone'][0])[0],hud_theme.rgb(last['tone'][0])[2])       # a red picture gives a red theme
        self.assertIsNone(suite.painting)
        with patch.object(suite,'busy',lambda:'no'):
            self.assertIn('still had',await suite.set_hud_theme('zzz'))
    async def test_no_picture(self):
        async def render(prompt,workflow,out):
            raise suite.comfy().Trouble('ComfyUI does not answer.')
        await self.paint(render)
        self.assertIn('The colours and sounds of the theme stay.',self.sent[-1]['data'])
        self.assertEqual(hud_theme.chosen()['now'],'zzz')
    def test_workflow(self):
        flow = suite.comfy().fill(suite.comfy().load('hud_theme_api.json'),'a test')
        self.assertIn('a test',str(flow))

if __name__=='__main__':
    unittest.main()
