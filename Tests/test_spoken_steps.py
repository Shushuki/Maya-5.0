"""The spoken steps that failed on 24 December: the script, the video, the draft in Postiz, the phone in Blender and the slow music."""
import asyncio
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock,patch
import activity,agent,registry
registry.discover()
P = lambda name:sys.modules['jarvis_plugin_'+name]
factory,social,assets,blender,comfy = P('video_factory'),P('social_tools'),P('asset_downloader'),P('blender_studio'),P('comfy_tools')
SCRIPT = dict(title='Octopus',caption='c',hashtags=['#a'],full_narration='Three hearts.',scenes=[dict(narration_segment='Three hearts.',comfy_prompt='p',pexels_query='q')])

class Case(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree,self.temp,True)
        for p in (patch.object(activity,'event',lambda *a:None),patch.multiple(factory,last={},LAST=self.temp/'last.json'),patch.object(comfy,'HOME',self.temp),
                  patch.dict(os.environ,VIDEO_OUTPUT_DIR=str(self.temp/'videos'))):
            p.start()
            self.addCleanup(p.stop)
    async def run_tool(self,tool,**args):
        async def ask(name,args): self.fail('asked')
        async def log(text): pass
        return await registry.execute(dict(name=tool,arguments=args),ask,log)
    def video(self,name='octopus'):
        folder = factory.output()
        (folder/(name+'.mp4')).write_bytes(b'x')
        (folder/(name+'.json')).write_text(json.dumps(dict(file=str(folder/(name+'.mp4')),title='T',post=dict(content='text',youtube_content='T\n\ntext'))),encoding='utf-8')
        return str(folder/(name+'.mp4'))

class Video(Case):
    def test_sentences(self):
        for said,want in {'Write a 30-second video script about octopuses.':('write_video_script',dict(topic='octopuses',seconds=30)),
                          'Write a 30 second video script about octopuses.':('write_video_script',dict(topic='octopuses',seconds=30)),
                          'Hey Maya, make me a funny one-minute TikTok script about cats and dogs':('write_video_script',dict(topic='cats and dogs',seconds=60,style='funny')),
                          'Write a video script on black holes':('write_video_script',dict(topic='black holes')),
                          'Build the video with ComfyUI.':('make_the_video',dict(source='comfyui')),'Build the video with ComforUi.':('make_the_video',dict(source='comfyui')),
                          'Build the video with Komple UI.':('make_the_video',dict(source='comfyui')),'Build the video with Comfy U.I.':('make_the_video',dict(source='comfyui')),
                          'Build the video with my own clips.':('make_the_video',dict(source='own')),'make the video using stock footage':('make_the_video',dict(source='pixabay')),
                          'Build the video':('make_the_video',{})}.items():
            self.assertEqual(agent.direct(said),want,said)
        for said in ('Write a Python script for renaming files','Write a script about my day','Make a video about cats','Build the video with my sister','Build the video player','Make the video louder'):
            self.assertNotIn((agent.direct(said) or ('',))[0],('write_video_script','make_the_video'),said)
    def test_about_it(self):
        with patch.object(factory,'written',factory.time.monotonic()):
            for said,want in {'Make a video about it':{},'Can you make me a video about it?':{},'make a video about it with ComforUi':dict(source='comfyui'),'Turn it into a video':{},
                              'Make a video with ComfyUI':dict(source='comfyui'),'Create a short video from that script using my own clips':dict(source='own')}.items():
                self.assertEqual(agent.direct(said),('make_the_video',want),said)
            for said in ('Make a video about cats','Make a video with my sister','Make a video call'):
                self.assertNotEqual((agent.direct(said) or ('',))[0],'make_the_video',said)
        with patch.object(factory,'written',-9e9):
            self.assertNotEqual((agent.direct('Make a video about it') or ('',))[0],'make_the_video')
            self.assertEqual(agent.direct('Make a video from the script'),('make_the_video',{}))

    async def test_the_script_is_kept_for_the_video(self):
        with patch.object(factory,'write',AsyncMock(return_value=SCRIPT)) as write:
            said = await self.run_tool('write_video_script',topic='octopuses',seconds=30)
        self.assertEqual(write.call_args.args[:2],('octopuses',30))
        self.assertIn('Three hearts.',said)
        self.assertNotIn('{',said)
        factory.last = {}                                   # as after a restart
        self.assertEqual(factory.newest()['full_narration'],'Three hearts.')
        made = dict(file=str(self.temp/'Octopus.mp4'),seconds=30.2)
        with patch.object(factory,'ready'),patch.object(factory,'make',AsyncMock(return_value=made)) as make:
            said = await self.run_tool('make_the_video',source='own')
        self.assertEqual((make.call_args.args[0]['title'],make.call_args.args[2]),('Octopus','own'))
        self.assertIn('Octopus.mp4',said)
    async def test_what_is_wrong_is_said(self):
        self.assertIn('no script yet',await self.run_tool('make_the_video'))
        factory.last = SCRIPT
        with patch.object(factory,'OWN',self.temp/'own'):
            self.assertIn('Put your own clips',await self.run_tool('make_the_video',source='own'))

class Postiz(Case):
    def test_that_video(self):
        self.assertEqual(agent.direct('Save that video as a YouTube draft in Postiz.')[0],'no_video_yet')
        path = self.video()
        for said in ('Save that video as a YouTube draft in Postiz.','Save that video as a YouTube draft in Posties.','save the last video as a draft for YouTube'):
            self.assertEqual(agent.direct(said),('draft_or_schedule_post',dict(platform='youtube',content='T\n\ntext',media_path=path)),said)
        self.assertEqual(agent.direct('Put my video in TikTok drafts')[1]['content'],'text')
        self.assertEqual(registry.tools['draft_or_schedule_post'][1],'high')
        self.assertNotIn('draft_or_schedule_post',registry.CAN_RUN)
        for said in ('Save that video','Post that video on YouTube','Upload that video to YouTube'):
            self.assertNotEqual((agent.direct(said) or ('',))[0],'draft_or_schedule_post',said)
    def test_a_made_up_path_names_the_real_one(self):
        path = self.video()
        for bad in ('that video',str(self.temp/'output.mp4')):
            with self.assertRaises(ValueError) as e: social.media(bad)
            self.assertIn(path,str(e.exception))
    async def test_channels(self):
        for said in ('List my social channels in Postiz.','List my social channels in posties.','What social channels are connected'):
            self.assertEqual(agent.direct(said),('social_channels',{}),said)
        with patch.object(social,'channels',AsyncMock(return_value=[dict(id='1',identifier='youtube',name='Ann'),dict(id='2',identifier='linkedin-page',name='B',disabled=True)])):
            self.assertEqual(await self.run_tool('social_channels'),'Connected in Postiz: YouTube (Ann), LinkedIn (B, needs a new login).')

class Phone(Case):
    def test_as_makers_write_it(self):
        for said,want in {'an iPhone seventeen Pro':'an iPhone 17 Pro','an i phone 17 pro':'an iPhone 17 pro','a Galaxy S twenty-four':'a Galaxy S 24','ten candles':'ten candles','a cake with twenty candles':'a cake with twenty candles'}.items():
            self.assertEqual(blender.as_written(said),want)
    def test_the_file_that_is_there(self):
        with patch.object(blender,'cache',lambda:self.temp),patch.object(blender,'sound',lambda p:''):
            (self.temp/'iphone_17_pro.glb').write_bytes(b'x')
            (self.temp/'iphone_17_pro.json').write_text(json.dumps(dict(words=['iphone','17','pro'],title='iPhone 17 Pro Max')))
            for said in ('an iPhone 17 Pro','an iPhone seventeen Pro','an i phone 17 pro','an iPhone 17 Pro Max'):
                self.assertTrue(blender.kept(blender.wish(said)['words']),said)
            self.assertFalse(blender.kept(blender.wish('an iPhone 16 Pro')['words']))

class Music(Case):
    async def test_a_slow_download_goes_on_and_tells(self):
        told,go = [],asyncio.Event()
        class Here:
            async def announce(self,text,private=True): told.append(text)
        async def along(*a):
            await go.wait()
            return 'Saved 3 music tracks.'
        with patch.multiple(assets,PATIENCE=.05,along=along,session=lambda:Here(),slow=None):
            self.assertIn('I will tell you',await self.run_tool('download_music',genre_or_mood='low-fi'))
            self.assertIn('still fetching',await self.run_tool('download_music',genre_or_mood='epic'))
            go.set()
            await assets.slow.follow
            self.assertEqual(told,['Saved 3 music tracks.'])
    async def test_it_can_be_stopped(self):
        async def along(*a): await asyncio.sleep(30)
        self.assertEqual(agent.direct('Stop the download'),('stop_download',{}))
        with patch.multiple(assets,PATIENCE=.05,along=along,session=lambda:self.fail('told'),slow=None):
            await self.run_tool('download_music',genre_or_mood='lofi')
            self.assertIn('I stopped',await self.run_tool('stop_download'))
            await assets.slow.follow
    async def test_a_stock_video_gets_a_name(self):
        row = lambda **more:dict(dict(pageURL='https://pixabay.com/videos/id-73476/',user='u',videos=dict(large=dict(width=1920,height=1080,url='https://cdn.pixabay.com/1.mp4'))),**more)
        with patch.object(factory,'ask_pixabay',AsyncMock(return_value=[row(tags='city, night, cars, road'),row()])):
            self.assertEqual([r[2] for r in await assets.pixabay('city at night')],['city night cars','city at night'])

    async def test_what_the_video_is_about(self):
        row = lambda n,tags:dict(id=n,pageURL=f'https://pixabay.com/videos/v-{n}/',user='u',tags=tags,videos=dict(large=dict(width=1080,height=1920,url=f'https://cdn.pixabay.com/{n}.mp4')))
        found = [row(1,'earth, planet, space, universe, star, galaxy, sun, orbit, city lights, night'),row(2,'cities, city, night'),row(3,'night, city')]
        ask = AsyncMock(return_value=found)
        with patch.object(factory,'ask_pixabay',ask):
            self.assertEqual([r[3][-2:] for r in await assets.pixabay('city at night',2)],['2/','3/'])
            self.assertEqual(len(await assets.pixabay('city at night',3)),3)

if __name__=='__main__':
    unittest.main()
