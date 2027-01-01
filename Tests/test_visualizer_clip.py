"""python -m unittest test_visualizer_clip   Without a browser, the internet or FFmpeg: those are replaced."""
import asyncio
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import registry
registry.discover()
import agent
import visual
plugin = sys.modules['jarvis_plugin_visualizer_clip']
studio,space = sys.modules['jarvis_plugin_image_studio'],sys.modules['jarvis_plugin_picture_space']

class Clips(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.home = tempfile.TemporaryDirectory()
        self.said,self.kept = [],[]
        async def say(text): self.said.append(text)
        async def show(row): self.said.append('shown'); return 'key'
        self.patches = [patch.object(plugin,'OUT',Path(self.home.name)),patch.object(studio,'say',say),patch.object(studio,'show',show),patch.object(studio,'keep',lambda **k:self.kept.append(k)),
                        patch.object(studio,'room',lambda:True),patch.object(studio,'urgent',lambda:False),patch.object(studio,'job',None),patch.object(space,'playing',lambda:False),
                        patch.object(space,'MODEL',Path(__file__)),patch.object(plugin.sfx,'play',lambda *a:None)]
        for p in self.patches: p.start()
        plugin.job = None
    def tearDown(self):
        for p in self.patches: p.stop()
        self.home.cleanup()

    def test_sentences(self):
        for text,args in (('make a 3d clip of a red panda',dict(subject='red panda')),('Record a visualizer clip about Saturn for TikTok.',dict(subject='Saturn',shape='tall')),
                          ('film a snow leopard in the visualizer',dict(subject='snow leopard')),('make a 3d video of the eiffel tower in the star map look',dict(subject='eiffel tower',look='star'))):
            self.assertEqual(agent.direct(text),('make_visualizer_clip',args),text)
        for text in ('make a clip of a red panda','make a 3d model of a lion','make a 3d animation of a lion','clip that','record a video','make a visualizer clip','make a 3d blender video of a car'):
            self.assertNotEqual((agent.direct(text) or ('',))[0],'make_visualizer_clip',text)
        with patch.object(visual,'current',dict(id=1,mode='card',loading=False,title='Red panda',items=[dict(picture='x')])):
            self.assertEqual(agent.direct('make a visualizer clip'),('make_visualizer_clip',dict(subject='Red panda')))

    def test_another_one(self):
        (Path(self.home.name)/'Red panda 3D tall.mp4').write_bytes(b'x')
        for file,tool in (('Red panda 3D tall.mp4','make_visualizer_clip'),('else.mp4','')):
            with patch.object(visual,'current',studio.card(1,'video','Red panda in 3D',file=file)):
                found = agent.direct('another one') or ('',{})
            self.assertEqual(found==('make_visualizer_clip',dict(subject='Red panda',shape='tall')),bool(tool),file)

    async def run_it(self,film,**more):
        async def collect(subject): return 'Red panda',[],['Red panda: Ann, CC0']
        with patch.object(plugin,'collect',collect),patch.object(plugin,'film',film):
            said = await plugin.make_visualizer_clip('red panda',**more)
            task = plugin.job and plugin.job['task']
            if task: await asyncio.wait({task},timeout=5)
        return said

    async def test_the_video_is_kept_with_its_makers(self):
        async def film(messages,look,shape,out):
            self.assertEqual({m['kind'] for m in messages},{'stats','provider','mic','output','team','reminders','theme'})
            out.write_bytes(b'x'); return dict(ok=True)
        for name in ('Red panda 3D.mp4','Red panda 3D (2).mp4'):
            self.assertIn('filming red panda',await self.run_it(film))
            self.assertTrue((Path(self.home.name)/name).is_file())
        self.assertIn('Ann, CC0',(Path(self.home.name)/'Red panda 3D.txt').read_text('utf-8'))
        self.assertEqual(self.kept[0]['video']['kind'],'video')
        self.assertIn('shown',self.said)
        self.assertIsNone(plugin.job)

    async def test_what_goes_wrong_is_said(self):
        async def film(*a): raise plugin.Problem('The recorder stopped halfway.')
        await self.run_it(film)
        self.assertEqual(self.said,['The recorder stopped halfway.'])
        self.assertIsNone(plugin.job)

    async def test_the_timer_stops_it(self):
        async def film(*a): await asyncio.sleep(30)
        late = []
        with patch.object(studio,'urgent',lambda:bool(late)):
            asyncio.get_running_loop().call_later(.3,late.append,1)
            await asyncio.wait_for(self.run_it(film),3)
        self.assertEqual(self.said,[])
        self.assertIsNone(plugin.job)
        with patch.object(studio,'urgent',lambda:True):
            self.assertIn('timer',await plugin.make_visualizer_clip('red panda'))

    async def test_stop_and_only_one(self):
        async def film(*a): await asyncio.sleep(30)
        async def collect(subject): return 'Red panda',[],[]
        with patch.object(plugin,'collect',collect),patch.object(plugin,'film',film):
            await plugin.make_visualizer_clip('red panda')
            self.assertIn('still filming',await plugin.make_visualizer_clip('lion'))
            self.assertEqual(agent.direct('stop the clip'),('stop_visualizer_clip',{}))
            self.assertIn('stopped',await plugin.stop_visualizer_clip())
        self.assertIsNone(plugin.job)

    async def test_not_during_a_game(self):
        with patch.object(space,'playing',lambda:True):
            self.assertIn('game',await plugin.make_visualizer_clip('red panda'))

    def test_makers(self):
        self.assertEqual(plugin.of_wikipedia('https://thumb.wikimedia.org/wikipedia/commons/thumb/e/e6/Red_Panda_%281%29.jpg/960px-Red_Panda_%281%29.jpg?x=1'),'File:Red Panda (1).jpg')
        self.assertEqual(plugin.of_wikipedia('https://upload.wikimedia.org/wikipedia/commons/e/e6/A.jpg'),'File:A.jpg')
        self.assertEqual(plugin.of_wikipedia('https://example.com/a/b/c.jpg'),'')

if __name__=='__main__':
    unittest.main()
