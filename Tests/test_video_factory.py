"""ComfyUI, subtitles and the video factory, with stand-ins for ComfyUI, Ollama, Pexels and Pixabay. ffmpeg is the real one."""
import asyncio
import io
import json
import shutil
import sys
import tempfile
import time
import unittest
import wave
from pathlib import Path
from unittest.mock import AsyncMock,patch
from aiohttp import web
from PIL import Image
import activity,armory,registry,team
registry.discover()
comfy = sys.modules['jarvis_plugin_comfy_tools']
subs = sys.modules['jarvis_plugin_subtitle_tools']
factory = sys.modules['jarvis_plugin_video_factory']

FLUX = {'6':dict(class_type='CLIPTextEncode',inputs=dict(text='old',clip=['11',0]),_meta=dict(title='Text')),
        '33':dict(class_type='CLIPTextEncode',inputs=dict(text='blurry',clip=['11',0])),
        '26':dict(class_type='FluxGuidance',inputs=dict(guidance=3.5,conditioning=['6',0])),
        '31':dict(class_type='KSampler',inputs=dict(seed=1,steps=20,positive=['26',0],negative=['33',0],model=['11',1])),
        '11':dict(class_type='Loader',inputs={}),'9':dict(class_type='SaveImage',inputs=dict(images=['31',0]))}
CUSTOM = {'1':dict(class_type='CLIPTextEncode',inputs=dict(text=['5',0],clip=['9',0])),'5':dict(class_type='PrimitiveStringMultiline',inputs=dict(value='old')),
          '2':dict(class_type='BasicGuider',inputs=dict(conditioning=['1',0],model=['9',0])),'3':dict(class_type='RandomNoise',inputs=dict(noise_seed=['6',0])),
          '6':dict(class_type='PrimitiveInt',inputs=dict(value=4)),'9':dict(class_type='Loader',inputs={})}
SCRIPT = dict(title='Two facts',caption='Did you know?',hashtags=['space','#stars','space'],scenes=[
    dict(narration_segment='Space is quiet.',comfy_prompt='a dark sky',pexels_query='night sky'),
    dict(narration_segment='Stars are loud.',comfy_prompt='a bright star',pexels_query='star')])
WORDS = [(0,.4,'Space'),(.4,.6,'is'),(.6,1,'quite.'),(1.2,1.5,'Stars'),(1.5,1.7,'are'),(1.7,2.1,'loud.')]

def png(size=(96,168),color='navy'):
    out = io.BytesIO()
    Image.new('RGB',size,color).save(out,'PNG')
    return out.getvalue()

class Workflow(unittest.TestCase):
    def test_only_the_positive_prompt_and_the_seeds_change(self):
        new = comfy.fill(FLUX,'a fox')
        self.assertEqual((new['6']['inputs']['text'],new['33']['inputs']['text']),('a fox','blurry'))
        self.assertNotEqual(new['31']['inputs']['seed'],1)
        self.assertEqual((FLUX['6']['inputs']['text'],FLUX['31']['inputs']['seed']),('old',1))

    def test_text_and_seed_from_other_nodes(self):
        new = comfy.fill(CUSTOM,'a fox')
        self.assertEqual((new['5']['inputs']['value'],new['1']['inputs']['text']),('a fox',['5',0]))
        self.assertNotEqual(new['6']['inputs']['value'],4)
        self.assertEqual(new['3']['inputs']['noise_seed'],['6',0])

    def test_two_texts_without_a_sampler_are_not_guessed(self):
        flow = {n:FLUX[n] for n in ('6','33','11')}
        with self.assertRaisesRegex(comfy.Trouble,'Positive'):
            comfy.fill(flow,'x')
        flow['6'] = dict(flow['6'],_meta=dict(title='Positive prompt'))
        self.assertEqual(comfy.fill(flow,'x')['6']['inputs']['text'],'x')

    def test_wrong_files(self):
        with tempfile.TemporaryDirectory() as t,patch.object(comfy,'WORKFLOWS',Path(t)):
            (Path(t)/'ui.json').write_text(json.dumps(dict(nodes=[],links=[])))
            (Path(t)/'bad.json').write_text('{')
            for name,why in (('ui.json','Export'),('bad.json','readable'),('none','ui.json')):
                with self.assertRaisesRegex(comfy.Trouble,why):
                    comfy.load(name)
            for name in ('../.env','C:\\x.json','..\\ui.json','a/b.json'):
                with self.assertRaises(ValueError):
                    comfy.load(name)

    def test_places(self):
        for bad in ('C:\\Windows\\x','\\\\server\\x','here','C:\\Jarvis\\..\\Windows'):
            with self.assertRaises(ValueError):
                comfy.folder(bad)
        with patch.object(comfy,'URL','https://evil.example'),self.assertRaises(comfy.Trouble):
            comfy.base()

class Captions(unittest.TestCase):
    def test_the_script_spells_the_words(self):
        rows = subs.fit(WORDS,'Space is quiet. Stars are LOUD.')
        self.assertEqual([r[2] for r in rows],['Space','is','quiet.','Stars','are','LOUD.'])
        self.assertEqual(rows[2][:2],(.6,1))
        rows = subs.fit(WORDS[:3]+WORDS[5:],'Space is quiet. Stars are loud.')
        self.assertEqual(len(rows),6)
        self.assertTrue(all(a[1]<=b[0]+1e-9 and a[0]<a[1] for a,b in zip(rows,rows[1:])))

    def test_srt(self):
        text = subs.srt(WORDS)
        self.assertEqual(text.split('\n\n')[0],'1\n00:00:00,000 --> 00:00:01,000\nSpace is quite.')
        self.assertIn('2\n00:00:01,200 --> 00:00:02,100\nStars are loud.',text)
        self.assertEqual(subs.stamp(3661.5),'01:01:01,500')

    def test_ass_lights_up_one_word(self):
        rows = [r for r in subs.ass(WORDS).splitlines() if r.startswith('Dialogue')]
        self.assertEqual(len(rows),6)
        self.assertIn(subs.YELLOW+'SPACE'+subs.WHITE+' IS QUITE.',rows[0])
        self.assertIn('SPACE '+subs.YELLOW+'IS',rows[1])
        self.assertTrue(all(r.count(subs.YELLOW)==1 for r in rows))
        nasty = subs.ass([(0,1,'{\\fs900}hi')])
        self.assertIn('FS900HI',nasty)

    def test_nothing_is_overwritten(self):
        with tempfile.TemporaryDirectory() as t:
            video = Path(t)/'a.mp4'
            (Path(t)/'a.srt').write_text('mine')
            self.assertEqual([p.name for p in subs.names(video,'.srt','_captioned.mp4')],['a (2).srt','a (2)_captioned.mp4'])

class Script(unittest.IsolatedAsyncioTestCase):
    def test_clean(self):
        got = factory.clean(dict(SCRIPT,full_narration='something else',extra=1))
        self.assertEqual(got['full_narration'],'Space is quiet. Stars are loud.')
        self.assertEqual(got['hashtags'],['#space','#stars'])
        self.assertEqual(set(got),{'title','caption','hashtags','full_narration','scenes'})
        for bad in ({},dict(scenes=[]),dict(scenes='x'),dict(scenes=[dict(narration_segment='...')])):
            with self.assertRaises(ValueError):
                factory.clean(bad)

class Case(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree,self.temp,True)
        self.seen,self.loaded,self.fail,self.never,self.files = [],['qwen3:8b'],None,False,[('a.png','output'),('b.png','temp')]
        app = web.Application()
        async def ps(r):
            return web.json_response(dict(models=[dict(name=n) for n in self.loaded]))
        async def generate(r):
            data = await r.json()
            self.seen.append(('unload',data['model'],data['keep_alive']))
            self.loaded = [n for n in self.loaded if n!=data['model']]
            return web.json_response({})
        async def prompt(r):
            data = await r.json()
            self.seen.append(('prompt',data['prompt']['6']['inputs']['text'],list(self.loaded)))
            if self.fail=='refuse':
                return web.json_response(dict(error=dict(message='Prompt outputs failed validation'),node_errors={'4':dict(class_type='UNETLoader',errors=[dict(message='Value not in list',details='flux.safetensors')])}),status=400)
            return web.json_response(dict(prompt_id='p1',number=1))
        self.polls = 0
        async def history(r):
            self.polls += 1
            if self.polls<2 or self.never:
                return web.json_response({})
            if self.fail=='memory':
                return web.json_response(dict(p1=dict(outputs={},status=dict(status_str='error',messages=[['execution_error',dict(node_type='KSampler',exception_message='out of memory')]]))))
            return web.json_response(dict(p1=dict(status=dict(status_str='success'),outputs={'9':dict(images=[dict(filename=n,subfolder='',type=k) for n,k in self.files])})))
        async def view(r):
            self.seen.append(('view',r.query['filename']))
            return web.Response(body=png())
        async def note(r):
            self.seen.append((r.path,await r.json()))
            return web.Response()
        async def pexels(r):
            self.seen.append(('pexels',r.headers.get('Authorization'),r.query['query'],r.query['orientation']))
            link = lambda n:dict(file_type='video/mp4',width=1080,height=1920,link=f'https://videos.pexels.com/{n}.mp4')
            return web.json_response(dict(videos=[dict(id=n,duration=n,url=f'https://www.pexels.com/video/{n}/',user=dict(name='Ann'),
                                                       video_files=[dict(file_type='video/mp4',width=1,height=1,link='https://evil.example/x.mp4'),link(n)]) for n in (1,2,9)]))
        async def pixabay(r):
            self.seen.append(('pixabay',r.query['key'],r.query['q'],r.query['safesearch']))
            if self.fail=='key':
                return web.Response(status=400,text='[ERROR 400] Invalid or missing API key')
            size = lambda n,kind,w,h:dict(url=f'https://cdn.pixabay.com/video/{n}_{kind}.mp4' if w else '',width=w,height=h,size=1)
            def hit(n,seconds,standing):
                turn = lambda w,h:(h,w) if standing else (w,h)
                return dict(id=n,pageURL=f'https://pixabay.com/videos/id-{n}/',duration=seconds,user='Bo',tags='x',
                            videos=dict(large=size(n,'large',*turn(3840,2160)),medium=size(n,'medium',*turn(1920,1080)),small=size(n,'small',*turn(1280,720)),tiny=size(n,'tiny',0,0)))
            return web.json_response(dict(hits=[hit(1,9,False),hit(2,1,True),hit(3,9,True)] if r.query['q']!='nothing here' else []))
        app.add_routes([web.get('/pixabay',pixabay),web.get('/api/ps',ps),web.post('/api/generate',generate),web.get('/api/system_stats',lambda r:web.json_response({})),web.post('/api/prompt',prompt),
                        web.get('/api/history/p1',history),web.get('/api/view',view),web.post('/api/free',note),web.post('/api/queue',note),web.post('/api/interrupt',note),web.get('/pexels',pexels)])
        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner,'127.0.0.1',0)
        await site.start()
        self.addAsyncCleanup(runner.cleanup)
        self.url = f'http://127.0.0.1:{site._server.sockets[0].getsockname()[1]}'
        (self.temp/'flux_9x16.json').write_text(json.dumps(FLUX))
        for p in (patch.multiple(comfy,URL=self.url,OLLAMA=self.url,WORKFLOWS=self.temp,HOME=self.temp,OUTPUT=str(self.temp/'out')),patch.object(activity,'event',lambda *a:None),
                  patch.object(factory,'PEXELS',self.url+'/pexels'),patch.object(factory,'PIXABAY',self.url+'/pixabay'),patch.object(factory,'PIXABAY_KEY',''),
                  patch.object(factory,'FOUND',self.temp/'found.json'),patch.object(factory,'OWN',self.temp/'own'),patch.object(team,'game',None),patch.object(team,'gaming',False)):
            p.start()
            self.addCleanup(p.stop)

class Pictures(Case):
    async def test_the_model_leaves_first_and_comfyui_afterwards(self):
        with patch.dict('os.environ',OLLAMA_MODEL='devstral:24b'):
            path = Path(await comfy.generate_comfy_media('a fox',output_dir=str(self.temp/'out')))
        self.assertEqual((path.name,path.read_bytes()[:4]),('a.png',b'\x89PNG'))
        self.assertEqual(self.seen,[('unload','devstral:24b',0),('unload','qwen3:8b',0),('prompt','a fox',[]),('view','a.png'),('/api/free',dict(unload_models=True,free_memory=True))])
        again = Path(await comfy.generate_comfy_media('a fox',output_dir=str(self.temp/'out')))
        self.assertEqual(again.name,'a (2).png')

    async def test_without_ollama_it_goes_on(self):
        with patch.object(comfy,'OLLAMA','http://127.0.0.1:9'):
            self.assertTrue(await comfy.generate_comfy_media('a fox',output_dir=str(self.temp/'out')))

    async def test_what_comfyui_says_reaches_the_user(self):
        for fail,why in (('refuse','UNETLoader: Value not in list flux.safetensors'),('memory','KSampler: out of memory')):
            self.fail = fail
            with self.assertRaisesRegex(comfy.Trouble,why):
                await comfy.generate_comfy_media('a fox',output_dir=str(self.temp/'out'))
            self.assertEqual(self.seen[-1][0],'/api/free')
        with patch.object(comfy,'URL','http://127.0.0.1:9'),self.assertRaisesRegex(comfy.Trouble,'Start ComfyUI'):
            await comfy.generate_comfy_media('a fox',output_dir=str(self.temp/'out'))

    async def test_stop_takes_only_our_own_job_away(self):
        self.never = True
        work = asyncio.create_task(comfy.generate_comfy_media('a fox',output_dir=str(self.temp/'out')))
        while not self.polls:
            await asyncio.sleep(.05)
        work.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await work
        self.assertEqual(self.seen[-3:],[('/api/queue',dict(delete=['p1'])),('/api/interrupt',dict(prompt_id='p1')),('/api/free',dict(unload_models=True,free_memory=True))])

    async def test_not_during_a_game(self):
        with patch.object(team,'gaming',True):
            for work in (comfy.generate_comfy_media('x'),subs.add_viral_subtitles('C:\\x.mp4'),factory.build_short_video(SCRIPT,'x')):
                with self.assertRaises(RuntimeError):
                    await work
        self.assertEqual(self.seen,[])

@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'needs ffmpeg')
class Videos(Case):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        def speak(texts,stop):
            return 'test voice',[b'\x10\x20'*factory.RATE for _ in texts]
        for p in (patch.object(factory,'speak',speak),patch.object(subs,'hear',AsyncMock(return_value=WORDS)),patch.object(factory,'MUSIC',self.temp/'music'),patch.object(factory,'SFX',self.temp/'sfx'),
                  patch.dict('os.environ',VIDEO_OUTPUT_DIR=str(self.temp/'videos'),TIKTOK_EXPORT_DIR=str(self.temp/'queue'))):
            p.start()
            self.addCleanup(p.stop)

    async def shape(self,path):
        return (await subs.run('-select_streams','v:0','-show_entries','stream=width,height,r_frame_rate,pix_fmt','-of','csv=p=0',path,name='ffprobe')).strip()

    async def test_from_a_script_to_a_video(self):
        (self.temp/'music').mkdir()
        await subs.run('-f','lavfi','-i','sine=300:duration=1','-y',self.temp/'music'/'song.mp3')
        made = json.loads(await factory.build_short_video(SCRIPT,'..\\my clip.mp4'))
        video = Path(made['file'])
        self.assertEqual((video.name,video.parent),('my clip.mp4',self.temp/'videos'))
        self.assertEqual(await self.shape(video),'1080,1920,yuv420p,30/1')
        length,picture,sound = await subs.probe(video)
        self.assertTrue(picture and sound)
        self.assertAlmostEqual(length,2+factory.PAUSE+factory.TAIL,delta=.1)
        self.assertEqual((made['music'],made['voice']),('song.mp3','test voice'))
        self.assertIn('Space is quiet.',Path(made['srt']).read_text(encoding='utf-8'))
        self.assertEqual([s[1] for s in self.seen if s[0]=='prompt'],['a dark sky','a bright star'])
        self.assertEqual([s[0] for s in self.seen].count('/api/free'),1)
        self.assertEqual(made['post']['media_path'],str(video))
        self.assertIn('#space #stars',made['post']['content'])
        self.assertTrue(Path(made['tiktok_copy']).is_file())
        self.assertFalse(factory.job)
        sys.modules['jarvis_plugin_social_tools'].media(made['post']['media_path'])      # it takes this file

    async def stand_in(self):
        """Every https address gives the same small clip."""
        clip = self.temp/'stock.mp4'
        await subs.run('-f','lavfi','-i','testsrc=size=640x360:duration=1:rate=25','-pix_fmt','yuv420p','-y',clip)
        real = factory.aiohttp.ClientSession.get
        app = web.Application()
        app.router.add_get('/clip',lambda r:web.FileResponse(clip))
        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner,'127.0.0.1',0)
        await site.start()
        self.addAsyncCleanup(runner.cleanup)
        place = f'http://127.0.0.1:{site._server.sockets[0].getsockname()[1]}/clip'
        def get(c,url,**more):
            if str(url).startswith('https://'):
                self.seen.append(('fetch',url))
                url = place
            return real(c,url,**more)
        return patch.object(factory.aiohttp.ClientSession,'get',get)

    async def test_with_stock_videos(self):
        with patch.object(factory,'KEY','key'),await self.stand_in():
            made = json.loads(await factory.build_short_video(SCRIPT,'stock','pexels'))
        self.assertEqual(await self.shape(made['file']),'1080,1920,yuv420p,30/1')
        self.assertEqual([s[1] for s in self.seen if s[0]=='fetch'],['https://videos.pexels.com/2.mp4','https://videos.pexels.com/9.mp4'])
        self.assertEqual(self.seen[0],('pexels','key','night sky','portrait'))
        self.assertIn('Ann on Pexels',made['credits'][0])
        self.assertFalse([s for s in self.seen if s[0]=='unload'])       # no need for the graphics card

    async def test_with_pixabay(self):
        with patch.object(factory,'PIXABAY_KEY','key'),await self.stand_in():
            made = json.loads(await factory.build_short_video(SCRIPT,'stock'))        # with a key it is the usual source
            self.assertEqual(await self.shape(made['file']),'1080,1920,yuv420p,30/1')
            # Standing and long enough first, in the smallest size that fills the screen. Never the same one twice.
            self.assertEqual([s[1] for s in self.seen if s[0]=='fetch'],['https://cdn.pixabay.com/video/3_medium.mp4','https://cdn.pixabay.com/video/2_medium.mp4'])
            self.assertEqual(self.seen[0],('pixabay','key','night sky','true'))
            self.assertIn('Bo on Pixabay: https://pixabay.com/videos/id-3/',made['credits'][0])
            self.assertEqual(made['visuals'],'pixabay')
            self.assertNotIn('"key"',factory.FOUND.read_text(encoding='utf-8'))
            # A day long the same search is not asked again
            before = [s for s in self.seen if s[0]=='pixabay']
            await factory.build_short_video(SCRIPT,'again','pixabay')
            self.assertEqual([s for s in self.seen if s[0]=='pixabay'],before)
            old = json.loads(factory.FOUND.read_text(encoding='utf-8'))
            factory.FOUND.write_text(json.dumps({k:[time.time()-factory.DAY-1,v[1]] for k,v in old.items()}),encoding='utf-8')
            self.assertEqual(factory.remembered(),{})

    async def test_pixabay_says_what_is_wrong(self):
        self.fail = 'key'
        with patch.object(factory,'PIXABAY_KEY','key'),self.assertRaisesRegex(RuntimeError,'PIXABAY_API_KEY'):
            await factory.build_short_video(SCRIPT,'x','pixabay')
        self.fail = None
        factory.FOUND.write_text('{broken',encoding='utf-8')
        async with factory.aiohttp.ClientSession() as c:
            with patch.object(factory,'PIXABAY_KEY','key'):
                self.assertEqual((await factory.search(c,'pixabay','nothing here',5,set()))[0],3)      # a shorter search found one
                self.assertIsNone(await factory.search(c,'pixabay','stars',1,{1,2,3}))
        self.assertIsNone(factory.best_size(dict(videos=dict(large=dict(url='https://evil.example/x.mp4',width=1080,height=1920)))))

    async def test_with_my_own_clips(self):
        factory.OWN.mkdir()
        with self.assertRaisesRegex(RuntimeError,'Put your own clips'):
            await factory.build_short_video(SCRIPT,'mine','own')
        await subs.run('-f','lavfi','-i','color=green:size=640x360:duration=1:rate=25','-f','lavfi','-i','sine=300:duration=1','-pix_fmt','yuv420p','-y',factory.OWN/'2 clip.mp4')
        photo = Image.new('RGB',(400,200),'red')
        turned = Image.Exif()
        turned[274] = 6         # taken with the phone upright
        photo.save(factory.OWN/'10 photo.JPG',exif=turned)
        (factory.OWN/'notes.txt').write_text('x')
        self.assertEqual([p.name for p in factory.mine()],['2 clip.mp4','10 photo.JPG'])
        with Image.open(factory.upright(factory.OWN/'10 photo.JPG',self.temp/'up.jpg')) as up:
            self.assertEqual(up.size,(200,400))
        before = {p.name:p.read_bytes() for p in factory.OWN.iterdir()}
        made = json.loads(await factory.build_short_video(SCRIPT,'mine','own'))
        self.assertEqual(await self.shape(made['file']),'1080,1920,yuv420p,30/1')
        self.assertEqual((made['visuals'],made['credits']),('own',[]))
        async def colour(second):
            await subs.run('-ss',second,'-i',made['file'],'-frames:v',1,'-y',self.temp/'look.png')
            return Image.open(self.temp/'look.png').convert('RGB').getpixel((540,200))
        first,second = await colour(.4),await colour(1.6)
        self.assertTrue(first[1]>first[0] and second[0]>second[1],(first,second))      # the clip, then the photo
        self.assertEqual({p.name:p.read_bytes() for p in factory.OWN.iterdir()},before)
        self.assertEqual(self.seen,[])          # nothing left the PC, and the graphics card was not needed
        (factory.OWN/'10 photo.JPG').write_text('not a photo')
        with self.assertRaisesRegex(RuntimeError,'10 photo.JPG'):
            await factory.build_short_video(SCRIPT,'mine','own')
        self.assertFalse(factory.job)

    async def test_what_is_missing_is_said_before_the_work(self):
        with self.assertRaisesRegex(RuntimeError,'PIXABAY_API_KEY'):
            await factory.build_short_video(SCRIPT,'x','pixabay')
        with patch.object(factory,'KEY',''),self.assertRaisesRegex(RuntimeError,'PEXELS_API_KEY'):
            await factory.build_short_video(SCRIPT,'x','pexels')
        with patch.multiple(factory,last={},LAST=self.temp/'none.json'),self.assertRaisesRegex(ValueError,'no script'):
            await factory.build_short_video({},'x')
        (self.temp/'flux_9x16.json').unlink()
        with self.assertRaisesRegex(comfy.Trouble,'README'):
            await factory.build_short_video(SCRIPT,'x')
        self.assertFalse(factory.job)

    async def test_captions_in_a_wide_video(self):
        video = self.temp/'wide clip.mp4'
        await subs.run('-f','lavfi','-i','color=green:size=640x360:duration=2:rate=30','-f','lavfi','-i','sine=300:duration=2','-shortest','-pix_fmt','yuv420p','-y',video)
        before = video.read_bytes()
        made = json.loads(await subs.add_viral_subtitles(str(video)))
        self.assertEqual(Path(made['video']).name,'wide clip_captioned.mp4')
        self.assertEqual(await self.shape(made['video']),'1080,1920,yuv420p,30/1')
        self.assertEqual(Path(made['srt']).name,'wide clip.srt')
        self.assertEqual(video.read_bytes(),before)
        only = json.loads(await subs.add_viral_subtitles(str(video),False))
        self.assertNotIn('video',only)
        self.assertFalse(list(self.temp.glob('*.part*')))

    async def test_silent_video(self):
        video = self.temp/'silent.mp4'
        await subs.run('-f','lavfi','-i','color=red:size=64x64:duration=1','-y',video)
        with self.assertRaisesRegex(ValueError,'no sound'):
            await subs.add_viral_subtitles(str(video))

class Place(unittest.TestCase):
    def test_registered(self):
        for name,card in (('generate_comfy_media','comfyui'),('add_viral_subtitles','subtitles'),('generate_video_script','video_factory'),('build_short_video','video_factory'),('brainstorm_viral_topics','video_factory')):
            self.assertIn(name,armory.BY[card].tools)
            self.assertIn(name,team.tools_for(team.BOTS['jarvis']))

if __name__=='__main__':
    unittest.main()
