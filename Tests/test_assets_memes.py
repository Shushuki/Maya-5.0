"""Downloads with stand-ins for Freesound, Pexels and Pixabay, and small real videos through ffmpeg. Nothing leaves the PC."""
import asyncio
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from fractions import Fraction
from pathlib import Path
from unittest.mock import AsyncMock,patch
import requests
import activity,agent,armory,registry
registry.discover()
assets = sys.modules['jarvis_plugin_asset_downloader']
memes = sys.modules['jarvis_plugin_meme_editor']
factory = sys.modules['jarvis_plugin_video_factory']
comfy = sys.modules['jarvis_plugin_comfy_tools']
resolve = sys.modules['jarvis_plugin_resolve_tools']
BY,ZERO,NC = ('http://creativecommons.org/licenses/by/4.0/','http://creativecommons.org/publicdomain/zero/1.0/','http://creativecommons.org/licenses/by-nc/4.0/')

def sound(n,licence=ZERO,length=3.,name='Boom! Deep.wav'):
    return dict(id=n,name=name,username='ann',license=licence,duration=length,previews={'preview-hq-mp3':f'https://cdn.freesound.org/previews/{n}.mp3'})

class Reply:
    def __init__(self,data=None,status=200,body=b'ID3sound',kind='audio/mpeg'):
        self.data,self.status_code,self.body,self.headers = data,status,body,{'Content-Type':kind,'Content-Length':str(len(body))}
    def json(self): return self.data
    def raise_for_status(self):
        if self.status_code>=400: raise requests.HTTPError(str(self.status_code))
    def iter_content(self,size): yield self.body
    def __enter__(self): return self
    def __exit__(self,*a): pass

class Case(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree,self.temp,True)
        self.bodies = {}
        self.asked,self.search,self.broken = [],lambda params:Reply(dict(results=[])),()
        def get(url,**more):
            self.asked.append((url,more))
            if 'params' in more:
                return self.search(more['params'])
            return Reply(status=500) if any(b in url for b in self.broken) else Reply(body=self.bodies.get(url.rsplit('/',1)[-1],b'ID3'+url.encode()))
        for p in (patch.object(assets,'KEY','key'),patch.multiple(factory,KEY='',PIXABAY_KEY=''),patch.object(comfy,'HOME',self.temp),patch.object(assets.requests,'get',get),
                  patch.object(activity,'event',lambda *a:None),patch.object(resolve,'memes',lambda:self.temp/'memes'),patch.object(resolve,'HOME',self.temp)):
            p.start()
            self.addCleanup(p.stop)

    async def run_tool(self,tool,**args):
        async def ask(name,args): self.fail('asked')
        async def log(text): pass
        return await registry.execute(dict(name=tool,arguments=args),ask,log)

class Downloads(Case):
    async def test_sounds(self):
        self.search = lambda p:Reply(dict(results=[sound(1),sound(2,BY),sound(3,NC),sound(4,length=99),sound(5)]))
        self.broken = ('/5.mp3',)
        said = await self.run_tool('download_sound_effects',query='Deep Boom',output_dir=str(self.temp/'sfx'))
        folder = self.temp/'sfx'/'deep_boom'
        self.assertEqual(sorted(p.name for p in folder.iterdir()),['01_boom_deep.mp3','02_boom_deep.mp3','credits.txt'])
        self.assertIn('Saved 2 sound effects',said)
        self.assertIn('1 could not be downloaded',said)
        self.assertIn('credits.txt',said)
        credits = (folder/'credits.txt').read_text(encoding='utf-8').splitlines()
        self.assertIn('CC0',credits[0])
        self.assertIn('CREDIT NEEDED',credits[1])
        url,more = self.asked[0]
        self.assertEqual(more['headers'],{'Authorization':'Token key'})
        self.assertTrue(more['params']['filter'].startswith('duration:[0.1 TO 15] license:'))
        self.assertFalse(any('headers' in m for u,m in self.asked if u.endswith('.mp3')))          # the key stays with Freesound itself
        # Again: only what is new, with numbers that go on
        self.search = lambda p:Reply(dict(results=[sound(1),sound(2,BY),sound(9,name='Other')]))
        await self.run_tool('download_sound_effects',query='deep boom',output_dir=str(self.temp/'sfx'))
        self.assertTrue((folder/'03_other.mp3').is_file())
        self.assertIn('already',await self.run_tool('download_sound_effects',query='deep boom',output_dir=str(self.temp/'sfx')))

    async def test_no_copies(self):
        fetched = lambda:[u for u,m in self.asked if u.endswith('.mp3')]
        sfx = str(self.temp/'Assets'/'SFX')
        self.search = lambda p:Reply(dict(results=[sound(1),sound(2)]))
        await self.run_tool('download_sound_effects',query='boom',output_dir=sfx)
        # Other words, and as music: what he has is not fetched again, and the next one takes its place
        self.asked.clear()
        self.search = lambda p:Reply(dict(results=[sound(1),sound(2),sound(3),sound(4),sound(5)]))
        said = await self.run_tool('download_sound_effects',query='explosion',count=2,output_dir=sfx)
        self.assertEqual(sorted(u[-5:] for u in fetched()),['3.mp3','4.mp3'])
        self.assertIn('skipped 2 that you already have',said)
        self.asked.clear()
        self.search = lambda p:Reply(dict(results=[sound(1,length=60)]))
        said = await self.run_tool('download_music',genre_or_mood='epic',output_dir=str(self.temp/'Music'))
        self.assertIn('already have all 1 music tracks',said)
        self.assertIn('boom',said)
        self.assertEqual(fetched(),[])
        self.assertFalse((self.temp/'Music'/'epic').exists())
        # The same sound under another number on Freesound
        self.asked.clear()
        self.bodies = {'8.mp3':(self.temp/'Assets'/'SFX'/'boom'/'01_boom_deep.mp3').read_bytes()}
        self.search = lambda p:Reply(dict(results=[sound(8),sound(9)]))
        said = await self.run_tool('download_sound_effects',query='blast',count=1,output_dir=sfx)
        self.assertEqual([p.read_bytes()[-5:] for p in (self.temp/'Assets'/'SFX'/'blast').glob('*.mp3')],[b'9.mp3'])
        self.assertIn('Saved 1 sound effects',said)
        self.asked.clear()
        self.assertIn('already',await self.run_tool('download_sound_effects',query='blast',count=1,output_dir=sfx))
        self.assertEqual(fetched(),[])

    async def test_a_deleted_one_stays_away(self):
        self.search = lambda p:Reply(dict(results=[sound(1),sound(2)]))
        await self.run_tool('download_sound_effects',query='boom',count=1,output_dir=str(self.temp/'sfx'))
        (self.temp/'sfx'/'boom'/'01_boom_deep.mp3').unlink()
        await self.run_tool('download_sound_effects',query='boom',output_dir=str(self.temp/'sfx'))
        self.assertEqual([p.name for p in (self.temp/'sfx'/'boom').glob('*.mp3')],['02_boom_deep.mp3'])

    async def test_a_filter_that_is_not_known(self):
        self.search = lambda p:Reply(status=400) if 'license' in p['filter'] or 'category' in p['filter'] else Reply(dict(results=[sound(1,length=60),sound(2,NC,60)]))
        self.assertIn('Saved 1 music tracks',await self.run_tool('download_music',genre_or_mood='lofi',output_dir=str(self.temp/'Music')))
        self.assertIn('duration:[30 TO 300]',self.asked[0][1]['params']['filter'])
        self.assertIn('category:Music',self.asked[0][1]['params']['filter'])
        with patch.object(factory,'MUSIC',self.temp/'Music'):
            self.assertEqual(factory.song().name,'01_boom_deep.mp3')
            self.assertEqual(factory.maker(factory.song()),[])

    async def test_music_that_needs_credit(self):
        self.search = lambda p:Reply(dict(results=[sound(7,BY,60)]))
        await self.run_tool('download_music',genre_or_mood='epic',output_dir=str(self.temp/'Music'))
        self.assertIn('by ann on Freesound',factory.maker(self.temp/'Music'/'epic'/'01_boom_deep.mp3')[0])

    async def test_what_goes_wrong(self):
        for reply,text in ((Reply(status=401),'refused the key'),(Reply(status=429),'too many'),(Reply(dict(results=[])),'has no')):
            self.search = lambda p:reply
            with self.assertRaisesRegex(RuntimeError,text):
                await self.run_tool('download_sound_effects',query='boom',output_dir=str(self.temp/'sfx'))
        with self.assertRaises(ValueError):
            await self.run_tool('download_sound_effects',query='boom',output_dir='C:\\Windows')
        with patch.object(assets,'KEY',''),self.assertRaisesRegex(RuntimeError,'FREESOUND_API_KEY'):
            await self.run_tool('download_sound_effects',query='boom')
        with self.assertRaisesRegex(RuntimeError,'PIXABAY_API_KEY'):
            await self.run_tool('download_stock_videos',query='boom')

    def test_only_from_the_site_itself(self):
        import threading
        for bad in ('http://cdn.freesound.org/a.mp3','https://freesound.org.evil.com/a.mp3','https://evil.com/a.mp3'):
            self.assertFalse(assets.one(threading.Event(),bad,self.temp/'a.mp3',r'freesound\.org'))
        self.assertEqual(self.asked,[])

    async def test_pexels(self):
        files = [dict(file_type='video/mp4',width=w,height=h,link=f'https://player.vimeo.com/{h}.mp4') for w,h in ((2160,3840),(1080,1920),(540,960))]+[dict(file_type='video/mp4',width=None,height=None,link='x')]
        self.search = lambda p:Reply(dict(videos=[dict(id=1,url='https://www.pexels.com/video/city-lights-1/',user=dict(name='Bo'),video_files=files)]))
        with patch.object(factory,'KEY','pex'):
            said = await self.run_tool('download_stock_videos',query='city',output_dir=str(self.temp/'v'))
        self.assertIn('Saved 1 stock videos from Pexels',said)
        self.assertEqual(self.asked[-1][0],'https://player.vimeo.com/1920.mp4')
        self.assertTrue((self.temp/'v'/'city'/'01_city_lights_1.mp4').is_file())
        self.assertEqual(self.asked[0][1]['params']['orientation'],'portrait')

    async def test_pixabay_without_pexels(self):
        video = lambda n,w,h:dict(id=n,user='Cy',pageURL=f'https://pixabay.com/videos/sea-{n}/',videos=dict(large=dict(width=w,height=h,url=f'https://cdn.pixabay.com/{n}.mp4')))
        with patch.object(factory,'PIXABAY_KEY','pix'),patch.object(factory,'ask_pixabay',AsyncMock(return_value=[video(1,1920,1080),video(2,1080,1920)])):
            said = await self.run_tool('download_stock_videos',query='sea',count=2,output_dir=str(self.temp/'v'))
        self.assertIn('1 of them is not portrait',said)
        self.assertEqual(self.asked[0][0][-5:],'2.mp4')

    def test_sentences(self):
        for text,want in (('Maya, download 20 explosion sound effects',('download_sound_effects',dict(query='explosion',count=20))),
                          ('Download some lofi music',('download_music',dict(genre_or_mood='lofi'))),
                          ('Get me 10 stock videos of a city at night',('download_stock_videos',dict(query='city at night',count=10))),
                          ('Download landscape stock footage of cars',('download_stock_videos',dict(query='cars',orientation='landscape')))):
            self.assertEqual(agent.direct(text),want)
        for text in ('Play some lofi music','Add the vine boom sound','Find music on spotify','Download music from youtube','Open my downloads'):
            self.assertIsNone(assets.parse(text))

    def test_cards(self):
        for tool in ('download_sound_effects','download_music','download_stock_videos','create_davinci_meme_timeline','quick_meme_render'):
            self.assertEqual(sum(tool in c.tools for c in armory.CARDS),1)
            self.assertEqual(registry.tools[tool][1],'low')

@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'ffmpeg is not here')
class Memes(Case):
    def make(self,name,*args):
        path = self.temp/name
        subprocess.run(['ffmpeg','-v','error','-y',*args,str(path)],check=True)
        return str(path)

    def setUp(self):
        super().setUp()
        self.base = self.make('base & å.mp4','-f','lavfi','-i','color=blue:s=360x640:r=30000/1001:d=5','-f','lavfi','-i','sine=300:d=5','-pix_fmt','yuv420p')
        self.meme = self.make('meme.mp4','-f','lavfi','-i','color=0x00FF00:s=320x180:r=25:d=1,drawbox=x=110:y=40:w=100:h=100:color=red:t=fill','-pix_fmt','yuv420p')
        (self.temp/'memes').mkdir()
        self.boom = self.make('memes/vine boom.mp3','-f','lavfi','-i','sine=2000:d=1')

    def pixel(self,path,t,x,y):
        raw = subprocess.run(['ffmpeg','-v','error','-ss',str(t),'-i',str(path),'-frames:v','1','-vf',f'crop=2:2:{x}:{y}','-pix_fmt','rgb24','-f','rawvideo','-'],capture_output=True,check=True).stdout
        return max(range(3),key=lambda k:raw[k])       # 0 red, 1 green, 2 blue

    async def test_render(self):
        for green in (True,False):
            said = await self.run_tool('quick_meme_render',base_video_path=self.base,meme_video_path=self.meme,sfx_path='vine boom',trigger_second=2,chroma_key_green=green,output_dir=str(self.temp/'out'))
            path = Path(said.split(': ',1)[1])
            self.assertTrue(path.is_file())
            self.assertEqual([self.pixel(path,t,180,320) for t in (1,2.5,4)],[2,0,2])
            self.assertEqual(self.pixel(path,2.5,20,320),2 if green else 1)
        self.assertEqual(path.name,'base & å_meme (2).mp4')

    async def test_a_silent_video_and_a_picture(self):
        silent = self.make('silent.mp4','-f','lavfi','-i','color=blue:s=320x240:r=25:d=4','-pix_fmt','yuv420p')
        picture = self.make('memes/cat.png','-f','lavfi','-i','color=red:s=100x100','-frames:v','1')
        said = await self.run_tool('quick_meme_render',base_video_path=silent,meme_video_path=picture,sfx_path=self.boom,trigger_second=1,output_dir=str(self.temp/'out'))
        seen = await memes.look(Path(said.split(': ',1)[1]))
        self.assertTrue(seen['sound'])
        self.assertAlmostEqual(seen['seconds'],4,delta=.1)

    async def test_timeline(self):
        out = self.temp/'t'/'edit.fcpxml'
        await self.run_tool('create_davinci_meme_timeline',base_video_path=self.base,meme_clip_path=self.meme,sfx_path=self.boom,insert_at_seconds=2,output_xml_path=str(out))
        root = ET.fromstring(out.read_text(encoding='utf-8'))
        self.assertEqual(root.get('version'),'1.9')
        line = root.find('.//sequence/spine/asset-clip')
        self.assertEqual([(c.get('ref'),c.get('lane')) for c in line],[('sfx','-1'),('meme','1')])
        frame = Fraction(1001,30000)
        for c in line:
            at = Fraction(c.get('offset')[:-1])
            self.assertEqual((at/frame).denominator,1)
            self.assertLess(abs(at-2),frame)
        self.assertEqual(root.find('.//format').get('width'),'360')
        self.assertTrue(root.find('.//media-rep').get('src').startswith('file:///'))
        await self.run_tool('create_davinci_meme_timeline',base_video_path=self.base,output_xml_path=str(out))
        self.assertTrue((self.temp/'t'/'edit (2).fcpxml').is_file())

    async def test_what_cannot_be(self):
        for args,text in ((dict(base_video_path=self.base,sfx_path=self.boom,trigger_second=9),'only'),(dict(base_video_path=self.base),'which meme'),
                          (dict(base_video_path=self.boom,sfx_path=self.boom),'must be one of'),(dict(base_video_path=self.base,sfx_path='trombone'),'cannot find')):
            with self.assertRaisesRegex(ValueError,text):
                await self.run_tool('quick_meme_render',output_dir=str(self.temp/'out'),**args)

if __name__=='__main__':
    unittest.main()
