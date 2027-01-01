"""DaVinci Resolve: the sentences, the pauses, the beats, the compositions, the mask, the montage list. Resolve itself is a stand-in here."""
import asyncio
import re
import struct
import sys
import tempfile
import unittest
import xml.dom.minidom
from pathlib import Path
from unittest.mock import AsyncMock,patch
import numpy as np
import agent,armory,registry,team
import resolve_side as side
registry.discover()
tools = sys.modules['jarvis_plugin_resolve_tools']

def run(name,**args):
    return asyncio.run(registry.tools[name][2](**args))

class Sentences(unittest.TestCase):
    def test_what_he_says(self):
        for text,want in {'Cut dead air':('resolve_cut_silence',{}),'Hey Maya, remove silence.':('resolve_cut_silence',{}),'clip out dead spaces':('resolve_cut_silence',{}),
                          'Make subtitles for this':('resolve_captions',dict(style='highlight')),'Mask out the car':('resolve_cut_out',dict(thing='the car')),'Cut him out':('resolve_cut_out',dict(thing='him')),
                          'Zoom when he opens his mouth':('resolve_effect_when',dict(effect='zoom',event='he opens his mouth',clips='all')),'Blinking effect':('resolve_effect',dict(effect='blink',where='clip')),
                          'shake on every beat':('resolve_effect',dict(effect='shake',where='beats')),'make a car edit with Night Drive':('resolve_montage',dict(song='Night Drive')),
                          'drop in the vine boom sound':('resolve_add_meme',dict(name='vine boom',kind='sound')),'undo the cut':('resolve_undo',{})}.items():
            self.assertEqual(tools.parse(text),want,text)
            registry.Draft202012Validator(registry.tools[want[0]][0]['function']['parameters']).validate(want[1])
        for text,want in {'zoom in on his face':dict(target='his face'),'Zoom in on the car from 0:05 to 0:09.':dict(target='the car',start=5,end=9),'zoom in at 5, 12 and 20 seconds':dict(times=[5,12,20]),
                          'zoom in here for 3 seconds':dict(length=3),'slowly zoom in on him':dict(target='him',slow=True),'zoom in on the marked part':dict(where='marked'),'zoom on the markers':dict(where='markers'),
                          'zoom in 50 percent at 1 minute and 5 seconds':dict(times=[65],percent=50),'zoom in on her eyes and stay':dict(target='her eyes',stay=True)}.items():
            self.assertEqual(tools.parse(text),('resolve_zoom',want),text)
            registry.Draft202012Validator(registry.tools['resolve_zoom'][0]['function']['parameters']).validate(want)
        self.assertEqual(tools.parse('shake at 12 seconds'),('resolve_effect',dict(effect='shake',where='times',times=[12])))
        self.assertEqual(tools.parse('zoom when he says hello')[0],'resolve_effect_when')
        for text in ('zoom out','open zoom','zoom in on the page','zoom in','cut it out','cut out the intro','make a video about cars','remove the background noise','put the lights on','what is DaVinci Resolve?'):
            self.assertIsNone(tools.parse(text),text)

    def test_only_with_resolve_open(self):
        with patch.object(tools,'running',return_value=True):
            self.assertEqual(agent.direct('cut dead air'),('resolve_cut_silence',{}))
        with patch.object(tools,'running',return_value=False),patch.object(tools,'_direct',return_value=None) as before:
            self.assertIsNone(agent.direct('cut dead air'))
            before.assert_called_once()

    def test_not_from_the_phone_and_not_in_a_game(self):
        self.assertTrue(set(tools.TOOLS)<=registry.PC_ONLY)
        with patch.object(team,'gaming',True),self.assertRaisesRegex(RuntimeError,'gaming'):
            run('resolve_undo')

    def test_card(self):
        self.assertEqual(set(armory.BY['resolve'].tools),{t for t in registry.tools if t.startswith('resolve_')})

    def test_moments(self):
        row = dict(file='x',fps=30,a=30,b=330,start=108000,end=108300)
        hits = asyncio.run(tools.moments([row],'the car leaves the picture',ask=lambda r,at:at<7.3))
        self.assertEqual(len(hits),1)
        self.assertLess(abs(hits[0]-(108000+189)),5)
        self.assertEqual(asyncio.run(tools.moments([row],'he jumps',ask=lambda r,at:False)),[])

    def test_words(self):
        rows = [(1,1.4,'That'),(1.5,2,'red,'),(2,2.5,'Car.'),(4,4.5,'red'),(5,6,'cars')]
        self.assertEqual(tools.spoken_at(rows,'red car'),[1.5,4])
        self.assertEqual(tools.spoken_at(rows,'blue'),[])
        self.assertEqual(tools.SAYS.match('he says "red car"')['words'],'red car')

    def test_a_thing_he_does_not_see_changes_nothing(self):
        found = dict(timeline='t',parts=[dict(a=100,b=160,looks=[dict(frame=100,file='x',seconds=0),dict(frame=130,file='x',seconds=1)])])
        done = dict(done=1,clips=1,skipped=[],at=['0:01.0 to 0:03.0'],still='',black=False)
        for at,calls in ((None,1),((.7,.3),2)):
            job = AsyncMock(side_effect=[found,done])
            with patch.object(tools,'running',return_value=True),patch.object(tools,'side',job),patch.object(tools,'still',AsyncMock()),patch.object(tools,'spot',AsyncMock(return_value=at)):
                if at:
                    self.assertIn('Zoom on the car from 0:01.0 to 0:03.0',run('resolve_zoom',target='the car',start=1,end=3))
                    self.assertEqual(job.await_args.kwargs['parts'],[dict(a=100,b=160,path=[[100,.7,.3],[130,.7,.3]])])
                else:
                    with self.assertRaisesRegex(tools.Trouble,'changed nothing'):
                        run('resolve_zoom',target='the car',start=1,end=3)
            self.assertEqual(job.await_count,calls)

    def test_mouth(self):
        self.assertEqual(tools.opens([(0,.01),(.1,.1),(.2,.02),(.3,.1),(1.2,.01),(1.5,None),(3,.1)]),[.1,3])
        points = [(0,0)]*478
        points[10],points[152],points[13],points[14] = (0,0),(0,100),(0,60),(0,70)
        self.assertAlmostEqual(tools.wide(points),.1)

    def test_memes(self):
        files = [Path(n) for n in ('Vine_Boom.wav','surprised cat.png','bruh 1.mp3','bruh 2.mp3')]
        self.assertEqual([f.stem for f in tools.pick('vine boom',files)],['Vine_Boom'])
        self.assertEqual(len(tools.pick('bruh',files)),2)
        self.assertEqual(tools.pick('doge',files),[])

class Answers(unittest.TestCase):
    def test_silence(self):
        out = dict(cuts=3,seconds=7.3,skipped=['b.mp4 has Fusion effects'],quiet=0,backup='Talk backup 24.12 21.40',held=['A2'],subtitles=False,still='',black=None)
        with patch.object(tools,'running',return_value=True),patch.object(tools,'side',AsyncMock(return_value=out)) as job:
            text = run('resolve_cut_silence',threshold_db=-40,padding_seconds=.1)
        self.assertEqual(job.await_args.kwargs,dict(threshold=-40,before=.1,after=.1))
        for part in ('3 pauses','7.3 seconds','Talk backup','A2','b.mp4 has Fusion effects','could not check'):
            self.assertIn(part,text)

    def test_a_crash_is_a_sentence(self):
        with tempfile.TemporaryDirectory() as temp:
            for code,want in (("import os;os._exit(3)",'broke off'),("print('{\"trouble\": \"No timeline.\"}')",'No timeline'),("print('{\"error\": \"KeyError x\"}')",'KeyError')):
                path = Path(temp)/'s.py'
                path.write_text(code)
                with patch.object(tools,'SIDE',path),patch.object(tools,'_lock',None),self.assertRaisesRegex(tools.Trouble,want):
                    asyncio.run(tools.side('undo'))

    def test_captions_fit_the_timeline(self):
        rows = [(0,.4,'Now'),(.4,.6,'we'),(.6,1,'{talk}'),(1,1.5,'cars.')]
        for size in ((1920,1080),(1080,1920),(3840,2160)):
            text = tools.style(rows,size)
            self.assertIn(f'PlayResX: {size[0]}\nPlayResY: {size[1]}',text)
            self.assertEqual(text.count('Dialogue:'),4)
            self.assertNotIn('{talk}',text.lower())
            x,y = map(int,re.search(r'pos\((\d+),(\d+)\)',text).groups())
            self.assertTrue(0<x<size[0] and 0<y<size[1])

class Sound(unittest.TestCase):
    def test_pauses(self):
        rng = np.random.default_rng(1)
        y = rng.normal(0,.001,16000*6).astype(np.float32)
        for a,b in ((1,2),(2.3,3),(4.5,5.9)):            # talking. The pause of 0.3 s is too short to go
            y[int(a*16000):int(b*16000)] += (.3*np.sin(np.arange(int(b*16000)-int(a*16000))*.08)).astype(np.float32)
        db = side.loudness(y)
        found = side.pauses(db,side.threshold(db))
        self.assertEqual(len(found),2)
        self.assertEqual(found[0][0],0)
        a,b = found[1]
        self.assertAlmostEqual(a,3.18,delta=.04)
        self.assertAlmostEqual(b,4.38,delta=.04)
        self.assertIsNone(side.threshold(side.loudness(rng.normal(0,.1,16000*3).astype(np.float32))))

    def test_frames(self):
        spans = side.whole([(0,1),(2.01,3),(9,9.95)],30,1000,1300)
        self.assertEqual(spans,[(1000,1030),(1061,1090),(1270,1300)])
        plan = side.cut_plan(spans,1000,1300)
        self.assertEqual([p[2] for p in plan],[False,True,False,True,False])
        self.assertTrue(all(a[1]==b[0] for a,b in zip(plan,plan[1:])) and plan[0][0]==1000 and plan[-1][1]==1300)

    def test_beats(self):
        rate,bpm = 22050,100
        y = np.random.default_rng(1).normal(0,.002,rate*16)
        t = np.arange(int(.12*rate))/rate
        for n in range(26):
            at = int((.25+n*60/bpm)*rate)
            y[at:at+len(t)] += (.9 if n%4==0 else .4)*np.sin(2*np.pi*(70 if n%4==0 else 900)*t)*np.exp(-t*30)
        found,times,bar = side.beats(y.astype(np.float32),rate)
        self.assertAlmostEqual(found,bpm,delta=1)
        want = .25+np.arange(26)*60/bpm
        self.assertLess(max(min(abs(want-x)) for x in times),.03)
        self.assertLess(min(abs((times[bar]-.25)%2.4),2.4-(times[bar]-.25)%2.4),.03)

class Resolve(unittest.TestCase):
    def test_timecode(self):
        self.assertEqual(side.timecode(108000,30),'01:00:00:00')
        self.assertEqual(side.timecode(107892+1800,29.97,True),'01:01:00;02')
        for fps,drop in ((23.976,False),(29.97,True),(59.94,True),(60,False)):
            for f in range(0,300000,1237):
                self.assertEqual(side.frames(side.timecode(f,fps,drop),fps,drop),f)

    def test_composition(self):
        recipe = dict(frames=90,fps=30,per=1,zoom=[side.punch(10,30),side.punch(40,30)],shake=[30],blink=[[40,70]],ramp=[45])
        text = side.composition(recipe)
        self.assertEqual(side.recipe_in(text),recipe)
        self.assertEqual(text.count('{'),text.count('}'))
        for tool in ('TimeStretcher','Transform','CameraShake','BrightnessContrast'):
            self.assertIn(tool,text)
        self.assertIn('iif(floor(time / 5) % 2 == 0, 1, 0)',side.composition(dict(frames=90,fps=30,per=1,blink=[[0,90]])))
        self.assertIsNone(side.recipe_in('Composition { Tools = { Blur1 = Blur {} } }'))

    def test_zoom_keyframes(self):
        keys = side.move(30,120,10,10,1.6,[(30,.8,.2)])
        self.assertEqual([k[:2] for k in keys],[[30,1],[40,1.6],[110,1.6],[120,1]])
        for size,x,y in ((1.6,.8,.2),(1.3,0,1),(3,.5,.5)):
            cx,cy = side.zoomed(size,x,y)
            for c in (cx,cy):                               # the picture still covers the whole screen
                self.assertTrue(c-size/2<=1e-9 and c+size/2>=1-1e-9)
        self.assertEqual(side.zoomed(3,.5,.5),(.5,.5))
        self.assertEqual([k[1] for k in side.move(0,60,10,0,1.5)],[1,1.5,1.5])
        self.assertEqual(side.move(0,6,10,10,1.5)[-1][0],6)
        rows = side.together([side.punch(0,30),side.punch(60,30)],side.punch(10,30,1.5))
        self.assertEqual([r[0][0] for r in rows],[10,60])

    def test_ramp_ends_in_step(self):
        path = side.ramp(90,[45],.35,13)
        self.assertEqual((path[0],round(path[-1],6)),(0,89))
        steps = np.diff(path)
        self.assertTrue((steps>0).all() and steps.min()<.4<1<steps.max())
        self.assertTrue(all(b>=a for a,b in zip(side.ramp(20,[10],.35,13),side.ramp(20,[10],.35,13)[1:])))

    def test_mask(self):
        text = side.click(.75,.25,40)
        body = bytes.fromhex(re.search(r'<Body>([0-9a-f]+)</Body>',text)[1])
        self.assertEqual(body[:5],b'\x81\x28\xb5\x2f\xfd')
        size = struct.unpack('<H',body[6:8])[0]+256 if body[5]==0x60 else body[6]
        raw = body[-size:]
        def walk(b,path):
            for want,nth in path:
                b = [v for f,k,v in side.fields(b) if f==want][nth]
            return b
        at = side.SPOT+[(2,0),(2,0),(23,0),(1,0),(2,0),(3,0)]
        self.assertAlmostEqual(struct.unpack('<f',walk(raw,at+[(1,0)]))[0],.25)
        self.assertAlmostEqual(struct.unpack('<f',walk(raw,at+[(2,0)]))[0],.25)
        self.assertEqual(walk(raw,side.SPOT+[(1,0)]),80)
        self.assertNotIn('@CLICK@',text)

    def test_montage_list(self):
        class Clip:
            def __init__(self,**k): self.k = k
            def GetClipProperty(self,name): return self.k[name]
            def GetName(self): return self.k['File Path'].split('\\')[-1]
            def GetUniqueId(self): return self.k['File Path']
        a = Clip(**{'FPS':59.94,'Resolution':'1920x1080','Frames':'600','File Path':'C:\\My clips\\a & b.mp4','Start TC':'00:00:00;00'})
        b = Clip(**{'FPS':30.0,'Resolution':'1080x1920','Frames':'300','File Path':'C:\\c.mov','Start TC':'10:00:00:00'})
        text = side.cutting_list([(a,100,0,28,side.rush(28)),(b,0,28,56,None),(a,300,56,60,None)],[1920,1080],30.0,60,'Jarvis montage')
        doc = xml.dom.minidom.parseString(text)
        self.assertEqual(len(doc.getElementsByTagName('asset')),2)
        clips = doc.getElementsByTagName('asset-clip')
        self.assertEqual([c.getAttribute('offset') for c in clips],['0/3000s','2800/3000s','5600/3000s'])
        self.assertEqual(clips[1].getAttribute('start'),'108000000/3000s')
        self.assertEqual(len(clips[0].getElementsByTagName('timeMap')),1)
        self.assertIn('My%20clips/a%20%26%20b.mp4',text)

if __name__=='__main__':
    unittest.main()
