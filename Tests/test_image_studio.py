"""Pictures and videos from a sentence: the sentences, the workflow, the progress, and what is shown and said. ComfyUI is a stand-in here."""
import asyncio
import copy
import json
import shutil
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import AsyncMock,Mock,patch
from aiohttp import WSMsgType,web
import activity,agent,armory,comfy_hub,registry,team,visual
import main
registry.discover()
P = lambda name:sys.modules['jarvis_plugin_'+name]
studio,comfy = P('image_studio'),P('comfy_tools')

class Page:
    """What the session of the page does here."""
    def __init__(self):
        self.cards,self.said,self.logs,self.task,self.load = [],[],[],None,True
    async def emit(self,kind,data):
        if kind=='visualizer':
            self.cards.append(data and dict(data))
            if self.load and data and data.get('key') in studio.seen: studio.seen[data['key']].set()
        else: self.logs.append(data)
    async def announce(self,text,private=True): self.said.append((text,private))
    def free(self): return True

class Case(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree,self.temp,True)
        self.page = Page()
        visual.current,studio.job = None,None
        self.addCleanup(lambda:(setattr(visual,'current',None),setattr(studio,'job',None),studio.served.clear(),studio.seen.clear()))
        for p in (patch.multiple(studio,OUTPUTS=self.temp/'outputs',KEPT=self.temp/'last.json',session=lambda:self.page),patch.object(studio.sfx,'play'),
                  patch.object(activity,'event',lambda *a:None),patch.object(comfy,'playing',lambda:''),patch.object(comfy,'give_back',AsyncMock()),
                  patch.object(comfy_hub,'missing',lambda flow:[]),patch.object(comfy_hub,'left',lambda:40.0)):
            p.start();self.addCleanup(p.stop)
    def made(self,name='wolf.png',kind='image',prompt='a wolf',when=1):
        path = self.temp/name;path.write_bytes(b'x');studio.keep(**{kind:dict(kind=kind,path=str(path),prompt=prompt,when=when)});return path
    def comes(self,name,steps=()):
        """comfy_hub.make, that gives this file."""
        async def make(flow,out,tell,check,picture):
            self.flow,self.picture = flow,picture
            for step in steps: await tell(*step)
            check()
            (out/name).write_bytes(b'made');return [out/name]
        return patch.object(comfy_hub,'make',make)

class Sentences(Case):
    def test_pictures(self):
        for said,want in {'Draw a wolf in the snow':dict(prompt='a wolf in the snow'),'Maya, generate an image of a red car':dict(prompt='a red car'),'draw a wolf with a red background':dict(prompt='a wolf with a red background'),'create an oil painting of a wolf':dict(prompt='oil painting of a wolf'),
                          'Create a tall picture of a lighthouse':dict(prompt='tall picture of a lighthouse',shape='tall')}.items():
            self.assertEqual(agent.direct(said),('generate_image',want),said)
    def test_videos(self):
        self.assertEqual(agent.direct('Create a video of a wolf running'),('generate_video',dict(prompt='a wolf running')))
        for said in ('animate the last image','turn that picture into a video','bring the last picture to life'):
            self.assertEqual(agent.direct(said),('generate_video',dict(prompt=studio.MOVE,use_last_image=True)),said)
        self.assertEqual(agent.direct('Animate the last image so that the wolf howls'),('generate_video',dict(prompt='the wolf howls',use_last_image=True)))
    def test_what_belongs_to_others(self):
        for said in ('Make a video about cats','make a dragon in Blender','make a 3D model of a fox','show me a picture of a fox','send that video to my phone','write a 30-second video script about cats','render the video',
                     'make a video with my clips','She has a seizure','stop','stop the video','make it bigger','animate it','make a meme from that video','take a picture','Paint a new background','make me another wallpaper','draw a conclusion','generate an image','Make a picture of a lighthouse with the workflow sdxl_9x16'):
            self.assertNotIn((agent.direct(said) or ('',))[0],('generate_image','generate_video','show_generated','stop_generating'),said)
    def test_it_depends_on_the_card(self):
        self.made()
        visual.current = studio.card(5,'image','a wolf')
        self.assertEqual(agent.direct('animate it')[1]['use_last_image'],True)
        self.assertEqual(agent.direct('make another one'),('generate_image',dict(prompt='a wolf')))
        self.assertEqual(agent.direct('close the picture'),('close_visualizer',{}))
        self.assertEqual(agent.direct('show the last picture'),('show_generated',dict(kind='image')))
        studio.job = dict(kind='image')
        self.assertEqual(agent.direct('stop making the picture'),('stop_generating',{}))
    def test_not_on_the_phone(self):
        with patch.object(registry,'away',lambda:True):
            self.assertNotEqual((agent.direct('Draw a wolf in the snow') or ('',))[0],'generate_image')
    def test_the_card_of_comfyui(self):
        self.assertLessEqual({'generate_image','generate_video','generate_comfy_media'},set(armory.BY['comfyui'].tools))
        self.assertLessEqual({'generate_image','generate_video','generate_comfy_media'},set(team.tools_for(team.BOTS['jarvis'])))

class Workflows(Case):
    def test_words_seed_and_shape(self):
        a,b = (comfy_hub.prepare(comfy_hub.IMAGE,'a red fox','tall') for _ in range(2))
        self.assertIn('a red fox',json.dumps(a));self.assertNotEqual(a,b)
        size = lambda n,k:(lambda v:a[v[0]]['inputs']['value'] if isinstance(v,list) else v)(n['inputs'][k])       # in the node, or in one that feeds it
        sizes = [(size(n,'width'),size(n,'height')) for n in a.values() if 'width' in n['inputs']]
        self.assertTrue(sizes and all(h>w for w,h in sizes),sizes)
    def test_a_video_from_words_or_from_a_picture(self):
        flow = comfy_hub.prepare(comfy_hub.VIDEO,'a wolf runs','',comfy_hub.PICTURE)
        node = next(n for n in flow.values() if n['class_type']=='Wan22ImageToVideoLatent')
        self.assertEqual(flow[node['inputs']['start_image'][0]]['inputs']['image'],comfy_hub.PICTURE)
        flow = comfy_hub.prepare(comfy_hub.VIDEO,'a wolf runs','','')
        self.assertFalse([n for n in flow.values() if n['class_type']=='LoadImage'])
        words = [n['inputs']['text'] for n in flow.values() if n['class_type']=='CLIPTextEncode']
        self.assertIn('a wolf runs',words);self.assertEqual(len([w for w in words if '静止' in w]),1)
    def test_the_picture_of_an_example_never_stays(self):
        flow = {'1':dict(class_type='LoadImage',inputs=dict(image='example.png')),'2':dict(class_type='X',inputs=dict(start_image=['1',0],a=1))}
        self.assertEqual(comfy_hub.start_from(copy.deepcopy(flow),''),{'2':dict(class_type='X',inputs=dict(a=1))})
        with self.assertRaises(comfy.Trouble): comfy_hub.start_from({'2':dict(class_type='X',inputs={})},'p.png')
    def test_how_far(self):
        p = comfy_hub.Progress({'1':dict(class_type='CLIPTextEncode'),'2':dict(class_type='KSampler'),'3':dict(class_type='VAEDecode')})
        seen = []
        for m in (('executing',dict(node='1')),('executing',dict(node='2')),('progress',dict(node='2',value=1,max=4)),('progress',dict(node='2',value=4,max=4)),('progress_state',dict(nodes={'2':dict(state='finished')})),('executing',dict(node='3'))):
            self.assertFalse(p.hear(*m));seen.append(p.share)
        self.assertEqual(seen,sorted(seen));self.assertLess(seen[-1],1);self.assertGreater(seen[2],.2)
        self.assertTrue(p.hear('executing',dict(node=None)))
    def test_words_that_come_back(self):
        self.assertEqual(comfy_hub.texts({'1':dict(text=['a door ','']),'2':dict(images=[{}]),'3':dict(string='open')}),['a door','open'])

class Work(Case):
    async def until_done(self):
        if studio.job: await asyncio.wait({studio.job['task']},timeout=5)
    async def test_a_picture(self):
        with self.comes('wolf.png',[(.5,'Step 2 of 4')]):
            said = await studio.generate_image('a wolf')
            self.assertTrue(said.startswith("I'm making the picture."),said);self.assertTrue(studio.job)
            self.assertIn('still making',await studio.generate_video('a car'))
            await self.until_done()
        self.assertEqual(self.page.said,[('Your picture is on the screen.',False)])
        self.assertEqual([(c['loading'],c['share']) for c in self.page.cards][-2:],[(True,.5),(False,1)])
        self.assertEqual((self.temp/'outputs'/'wolf.png').read_bytes(),b'made');self.assertIsNone(self.picture);self.assertIsNone(studio.job)
        comfy.give_back.assert_awaited()
        studio.keep(image_seconds=102)
        with self.comes('fox.png'): self.assertIn('The last one took about 2 minutes',await studio.generate_image('a fox'));await self.until_done()
    async def test_a_video_from_the_last_picture(self):
        self.assertIn('no picture to start from',await studio.generate_video(studio.MOVE,True))
        from PIL import Image
        path = self.temp/'p.png';Image.new('RGB',(64,96)).save(path);studio.keep(image=dict(kind='image',path=str(path),prompt='a wolf',when=1))
        with self.comes('wolf.mp4'):
            await studio.generate_video(studio.MOVE,True);await self.until_done()
        size = next(n['inputs'] for n in self.flow.values() if n['class_type']=='Wan22ImageToVideoLatent')
        self.assertEqual((self.picture,size['height']>size['width']),(path,True));self.assertIn('a wolf. '+studio.MOVE,json.dumps(self.flow))
        self.assertEqual(self.page.said,[('Your video is playing on the screen.',False)])
    async def test_a_card_of_something_else_stays(self):
        for mode,loading in (('seizure',False),('weather',True)):
            self.page.said.clear();visual.current = other = dict(id=99,mode=mode,loading=loading)
            with self.comes('wolf.png'): await studio.generate_image('a wolf');await self.until_done()
            self.assertIs(visual.current,other)
            self.assertFalse([c for c in self.page.cards if c and c.get('open')])
            self.assertEqual(self.page.said,[('Your picture is ready. Say: show the last picture.',False)])
    async def test_a_page_that_does_not_load_it(self):
        self.page.load = False
        async def never(waits,seconds): waits.close();raise asyncio.TimeoutError
        with self.comes('wolf.png'):
            await studio.generate_image('a wolf')
            with patch.object(studio.asyncio,'wait_for',never): await self.until_done()
        self.assertIn('the page did not load it',self.page.said[0][0])
    async def test_what_goes_wrong(self):
        for error,want in ((comfy.Trouble('The graphics card ran out of memory.'),'ran out of memory'),(ValueError('secret'),'did not work out (ValueError)')):
            self.page.said.clear()
            with patch.object(comfy_hub,'make',AsyncMock(side_effect=error)): await studio.generate_image('a wolf');await self.until_done()
            self.assertIn(want,self.page.said[0][0]);self.assertIsNone(visual.current);self.assertIsNone(studio.job)
            self.assertEqual((self.page.cards[-1]['loading'],self.page.cards[-1]['open']),(False,False))
        with patch.object(comfy_hub,'missing',lambda f:['wan.safetensors']): self.assertIn('not installed yet',await studio.generate_video('a car'))
    async def test_stop(self):
        async def long(*a): await asyncio.sleep(60)
        with patch.object(comfy_hub,'make',long):
            await studio.generate_video('a car');await asyncio.sleep(.05)
            self.assertEqual(await studio.stop_generating(),'I stopped making the video.')
        self.assertIsNone(studio.job);self.assertIsNone(visual.current);self.assertEqual(self.page.said,[]);self.assertIn('not making',await studio.stop_generating())
    async def test_a_game_goes_first(self):
        with patch.object(comfy,'playing',lambda:'Doom is running'):
            self.assertIn('Not while Doom is running',await studio.generate_image('a wolf'))
            with self.assertRaisesRegex(comfy.Trouble,'Doom'): studio.check()
    async def test_the_health_timer_goes_first(self):
        care = types.SimpleNamespace(active=lambda:None)
        async def long(*a): await asyncio.sleep(60)
        with patch.dict(sys.modules,jarvis_plugin_seizure_tracker=care),patch.object(comfy_hub,'make',long):
            await studio.generate_video('a car');task = studio.job['task'];await asyncio.sleep(.05);self.assertFalse(task.done())
            care.active = lambda:dict(running=True)
            await asyncio.wait({task},timeout=1);self.assertTrue(task.cancelled());self.assertIsNone(studio.job);self.assertIsNone(visual.current)
            self.assertEqual(await studio.generate_image('a wolf'),'Not while the timer is running.')
            await studio.say('Your picture is on the screen.')
        self.assertEqual(self.page.said,[])
    async def test_too_little_memory(self):
        big = types.SimpleNamespace(info=dict(name='Resolve.exe',memory_info=types.SimpleNamespace(private=10*2**30,rss=1)))
        with patch.object(comfy_hub,'left',lambda:8.0),patch.object(studio.psutil,'process_iter',lambda a:[big]):
            said = await studio.generate_video('a car')
            self.assertIn('there are 8. The largest program is DaVinci Resolve, with 10 gigabytes.',said);self.assertIsNone(studio.job)
        with patch.object(comfy_hub,'left',lambda:1.0),self.assertRaisesRegex(comfy.Trouble,'almost out of memory'): studio.check()
    async def test_the_file_goes_only_to_the_page(self):
        key = studio.offer(self.made())
        ask = lambda key,**h:types.SimpleNamespace(match_info=dict(key=key),host=main.ORIGIN[7:],headers=h)
        self.assertIsInstance(await main.media(ask(key)),web.FileResponse);self.assertTrue(studio.seen[key].is_set())
        with self.assertRaises(web.HTTPForbidden): await main.media(ask(key,**{'Sec-Fetch-Site':'cross-site'}))
        with self.assertRaises(web.HTTPException): await main.media(ask('0'*32))

class Line(unittest.IsolatedAsyncioTestCase):
    """The real client with a ComfyUI that is a small web server."""
    async def asyncSetUp(self):
        self.temp = Path(tempfile.mkdtemp()).resolve();self.addCleanup(shutil.rmtree,self.temp,True)
        self.asked,self.dropped,self.silent,self.bad,self.outputs = [],[],False,None,{'9':dict(images=[dict(filename='a.png',subfolder='',type='output')])}
        async def ws(r):
            self.ws = web.WebSocketResponse();await self.ws.prepare(r)
            async for _ in self.ws: pass
            return self.ws
        async def prompt(r):
            self.asked.append(await r.json())
            async def play():
                await asyncio.sleep(.02)
                if self.silent: return
                for kind,data in (('progress',dict(node='2',value=1,max=2)),*([('execution_error',self.bad)] if self.bad else [('executed',dict(node=n,output=o)) for n,o in self.outputs.items()]+[('execution_success',{})])):
                    await self.ws.send_json(dict(type=kind,data=dict(data,prompt_id='n1')))
            self.play = asyncio.create_task(play());return web.json_response(dict(prompt_id='n1'))
        async def history(r): return web.json_response({} if self.silent else {'n1':dict(outputs=self.outputs,status=dict(status_str='success'))})
        async def view(r): return web.Response(body=b'picture')
        async def upload(r): self.form = await r.post();return web.json_response(dict(name=self.form['image'].filename,subfolder=''))
        async def drop(r): self.dropped.append(await r.json());return web.json_response({})
        app = web.Application()
        app.add_routes([web.get('/ws',ws),web.post('/api/prompt',prompt),web.get('/api/history/n1',history),web.get('/api/view',view),web.post('/api/upload/image',upload),web.post('/api/queue',drop),web.post('/api/interrupt',drop)])
        self.runner = web.AppRunner(app,shutdown_timeout=.1);await self.runner.setup();site = web.TCPSite(self.runner,'127.0.0.1',0);await site.start();self.addAsyncCleanup(self.runner.cleanup)
        port = site._server.sockets[0].getsockname()[1]
        for p in (patch.object(comfy,'URL',f'http://127.0.0.1:{port}'),patch.object(comfy,'answers',AsyncMock()),patch.object(comfy,'make_room',AsyncMock()),patch.object(comfy_hub,'QUIET',.2)):
            p.start();self.addCleanup(p.stop)
        self.told = []
        self.flow = {'1':dict(class_type='LoadImage',inputs=dict(image=comfy_hub.PICTURE)),'2':dict(class_type='KSampler',inputs={}),'9':dict(class_type='SaveImage',inputs={})}
    async def tell(self,share,text): self.told.append(share)
    async def test_from_picture_to_file(self):
        start = self.temp/'my holiday.png';start.write_bytes(b'start')
        files = await comfy_hub.make(self.flow,self.temp,self.tell,picture=start)
        self.assertEqual([f.read_bytes() for f in files],[b'picture']);self.assertEqual(self.told,sorted(self.told));comfy.make_room.assert_awaited_once()
        name = self.asked[0]['prompt']['1']['inputs']['image'];self.assertTrue(name.startswith('jarvis_') and 'holiday' not in name,name)
        self.assertEqual(self.flow['1']['inputs']['image'],comfy_hub.PICTURE);self.assertEqual(self.dropped,[])
    async def test_words(self):
        self.outputs = {'9':dict(text=['a red door'])}
        files,outputs = await comfy_hub.run(self.flow,self.tell)
        self.assertEqual((files,comfy_hub.texts(outputs)),([],['a red door']))
        with self.assertRaisesRegex(comfy.Trouble,'made no picture'): await comfy_hub.make(self.flow,self.temp,self.tell)
    async def test_an_error_of_comfyui(self):
        self.bad = dict(node_type='KSampler',exception_type='OutOfMemoryError',exception_message='Allocation failed')
        with self.assertRaisesRegex(comfy.Trouble,'ran out of memory'): await comfy_hub.make(self.flow,self.temp,self.tell)
    async def test_cancelled(self):
        self.silent = True
        task = asyncio.create_task(comfy_hub.make(self.flow,self.temp,self.tell));await asyncio.sleep(.5);task.cancel()
        with self.assertRaises(asyncio.CancelledError): await task
        self.assertEqual(self.dropped,[dict(delete=['n1']),dict(prompt_id='n1')])

if __name__=='__main__':
    unittest.main()
