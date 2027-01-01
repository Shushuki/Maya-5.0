"""Models made with Blender. Blender itself is replaced here: its program, its bpy module, and the add-on at the other side of the bridge."""
import ast
import asyncio
import contextlib
import hashlib
import hmac
import importlib.util
import json
import re
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import AsyncMock,MagicMock,Mock,patch
import activity,armory,blender_side,brains,config,registry,routing,team

registry.discover()
B = sys.modules['jarvis_plugin_blender_studio']
S = sys.modules['jarvis_plugin_simulation_studio']
FIND_MODEL,PLAN_STEP = B.find_model,B.plan          # the real ones, because most tests do without them
GOOD = "jk.box(40,30,20,(0,0,10),jk.paint('#ff0000'))\njk.ball(8,8,8,(0,0,28),jk.metal())"
answer = lambda code:'Here it is:\n```python\n'+code+'\n```\nEnjoy!'

def glb(box=(.04,.02,.03)):
    """A small, real .glb file: one box, in meters."""
    v,f = blender_side.block(*box)
    pos = b''.join(struct.pack('<3f',x,z,-y) for x,y,z in v)
    ix = b''.join(struct.pack('<3H',q[0],q[i],q[i+1]) for q in f for i in (1,2))
    lo,hi = [min(p) for p in zip(*[(x,z,-y) for x,y,z in v])],[max(p) for p in zip(*[(x,z,-y) for x,y,z in v])]
    head = dict(asset=dict(version='2.0'),scene=0,scenes=[dict(nodes=[0])],nodes=[dict(mesh=0,name='Box')],meshes=[dict(primitives=[dict(attributes=dict(POSITION=0),indices=1,material=0)])],
        materials=[dict(pbrMetallicRoughness=dict(baseColorFactor=[.8,.05,.05,1],metallicFactor=.2,roughnessFactor=.4))],buffers=[dict(byteLength=len(pos)+len(ix))],
        bufferViews=[dict(buffer=0,byteOffset=0,byteLength=len(pos)),dict(buffer=0,byteOffset=len(pos),byteLength=len(ix))],
        accessors=[dict(bufferView=0,componentType=5126,count=len(v),type='VEC3',min=lo,max=hi),dict(bufferView=1,componentType=5123,count=len(ix)//2,type='SCALAR')])
    j = json.dumps(head).encode()
    j += b' '*(-len(j)%4)
    b = pos+ix+b'\0'*(-len(pos+ix)%4)
    return struct.pack('<4sII',b'glTF',2,28+len(j)+len(b))+struct.pack('<I4s',len(j),b'JSON')+j+struct.pack('<I4s',len(b),b'BIN\0')+b

class Program:
    """Stands in for blender.exe: reads the job as Blender does, and leaves the files."""
    def __init__(self,results):
        self.results,self.calls,self.killed = list(results),[],0
    async def __call__(self,*args,**more):
        self.calls.append((args,more))
        job = json.loads(Path(args[-1]).read_text('utf-8'))
        self.job = job
        what = self.results.pop(0)
        async def communicate():
            if what=='slow':
                await asyncio.sleep(60)
            if what=='crash':
                return b'Segmentation fault',None
            if what.get('ok'):
                for end,data in (('.glb',glb()),('.stl',b'stl'),('.blend',b'BLENDER')):
                    if end!=what.get('without'):
                        Path(job['out']+end).write_bytes(data)
            Path(job['result']).write_text(json.dumps(what),'utf-8')
            return b'Blender quit',None
        def kill():
            self.killed += 1
        return Mock(communicate=communicate,kill=kill,wait=AsyncMock())

DONE = dict(ok=True,blender='5.2.0',size=[40.,30.,36.],triangles=1200,objects=2,materials=2)

class Blender(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = Path(d.name)
        self.exe = self.dir/'Blender 5.2'/'blender.exe'
        self.exe.parent.mkdir()
        self.exe.write_bytes(b'')
        self.opened,self.asked,self.host = [],[],Mock(emit=AsyncMock(),announce=AsyncMock())
        for p in (patch.multiple(S,FOLDER=self.dir/'generated_studio',host=self.host,job=None,last=None,seen={}),patch.multiple(B,OUT=self.dir/'Exports_3D',KEY=self.dir/'bridge.key',last=None,live_model=None),
                  # Finding a real model and making a plan have tests of their own. Nothing here goes to the internet
                  patch.object(B,'find_model',AsyncMock(return_value=None)),patch.object(B,'plan',AsyncMock(return_value=None)),
                  patch.object(activity,'DB',self.dir/'log.db'),patch.object(brains,'installed',AsyncMock(return_value=['qwen2.5-coder:14b','qwen3:8b'])),patch('firefox.open_tab',self.opened.append),
                  patch.multiple(team,game=None,gaming=False),patch.dict('os.environ',{'BLENDER_PATH':str(self.exe),'BLENDER_PORT':'1'})):       # never the Blender that the user has open
            p.start()
            self.addCleanup(p.stop)

    def model(self,answers):
        async def ask(messages,on_text=None,on_part=None):
            self.asked.append(messages)
            text = answers.pop(0)
            for i in range(0,len(text),40):               # as Ollama does: a little at a time
                if on_part:
                    await on_part(text[:i+40])
                    await asyncio.sleep(.002)
            return text
        return ask

    async def do(self,tool,answers=(),results=(),**args):
        if tool=='build_in_blender':
            args = dict(background=True)|args
        answers,program = list(answers),Program(results)
        with patch.object(S,'ask',self.model(answers)),patch('asyncio.create_subprocess_exec',program):
            said = await registry.execute(dict(name=tool,arguments=args),AsyncMock(return_value=False),AsyncMock())
            if S.job:
                await S.job['task']
        self.assertEqual((answers,program.results),([],[]),'unused')
        self.program = program
        return said,self.host.announce.await_args.args[0] if self.host.announce.await_args else ''

    # ---- building without a window ----
    async def test_build_saves_files_and_opens_the_studio(self):
        said,done = await self.do('build_in_blender',[answer(GOOD)],[DONE],description='a red toy tank')
        self.assertIn('I am making it with Blender, without a window',said)
        self.assertIn('Your Blender model is ready in Firefox. It is 40 by 30 by 36 millimeters.',done)
        self.assertEqual(sorted(p.name for p in B.OUT.iterdir()),['red_toy_tank.blend','red_toy_tank.glb','red_toy_tank.py','red_toy_tank.stl'])
        self.assertEqual(self.opened,[config.ORIGIN+'/studio/jarvis_blender.html'])
        self.assertIn('a red toy tank',self.asked[0][1]['content'])
        for tool in ('jk.bevel','jk.mirror','jk.subsurf','jk.curve','Principled BSDF','bmesh'):
            self.assertIn(tool,self.asked[0][0]['content'])
        self.assertIsNone(S.job)

    async def test_how_blender_is_started(self):
        with patch.dict('os.environ',{'TELEGRAM_BOT_TOKEN':'secret','OBS_PASSWORD':'secret'}):
            await self.do('build_in_blender',[answer(GOOD)],[DONE],description='a chair')
        args,more = self.program.calls[0]
        self.assertEqual(args[0],str(self.exe))
        for flag in ('--background','--factory-startup','--disable-autoexec'):
            self.assertIn(flag,args)
        self.assertEqual(Path(args[args.index('--python')+1]),config.CODE/'blender_side.py')
        self.assertNotIn('secret',str(more['env']))
        self.assertEqual(self.program.job['code'],GOOD)

    async def test_the_viewer_page_is_sealed(self):
        await self.do('build_in_blender',[answer(GOOD)],[DONE],description='a "nice" </script> cup')
        html,headers = S.served('jarvis_blender.html')
        self.assertIn("connect-src 'none'",headers['Content-Security-Policy'])
        self.assertIn('id="glb"',html)
        self.assertEqual(html.count('</script>'),html.count('<script'))
        self.assertLess(html.index('/studio/beat/'),6000)
        key = S.key_in(S.head('blender'))
        self.assertEqual(S.beat(key,dict(ok='1',seen='1')),'studioVersion('+json.dumps(key)+')')
        self.assertTrue(S.alive('blender',True))
        # The simulations and models of the studio do not notice any of this
        self.assertEqual(S.on_screen(),'')
        self.assertIsNone(S.served('jarvis_3d_bench.html'))

    async def test_a_mistake_is_repaired(self):
        said,done = await self.do('build_in_blender',[answer('jk.bx(1)'),answer(GOOD)],[dict(ok=False,error="AttributeError: no attribute 'bx' (line 1)"),DONE],description='a box')
        self.assertIn('is ready',done)
        self.assertIn("no attribute 'bx'",self.asked[1][1]['content'])

    async def test_a_forbidden_program_never_reaches_blender(self):
        bad = answer('import os\nos.remove("C:/x")\njk.box(1,1,1)')
        said,done = await self.do('build_in_blender',[bad]*4,[],description='a box')
        self.assertIn('kept failing',done)
        self.assertEqual(self.program.calls,[])
        self.assertFalse(list(B.OUT.glob('*')) if B.OUT.is_dir() else [])

    async def test_crash_missing_file_and_time_limit(self):
        for result,words in (('crash','Blender stopped'),(dict(DONE,without='.glb'),'did not write the .glb')):
            said,done = await self.do('build_in_blender',[answer(GOOD)],[result],description='a box')
            self.assertIn(words,done)
        with patch.object(B,'SECONDS',.05):
            said,done = await self.do('build_in_blender',[answer(GOOD)]*4,['slow']*4,description='a box')
        self.assertIn('kept failing',done)
        self.assertEqual(self.program.killed,4)

    async def test_stop_building(self):
        program = Program(['slow'])
        with patch.object(S,'ask',AsyncMock(return_value=answer(GOOD))),patch('asyncio.create_subprocess_exec',program):
            await B.begin('a castle',background=True)
            await asyncio.sleep(.1)
            self.assertIn('Blender model',await S.begin('3d_model','a box',True))
            self.assertTrue(await S.halt())
        self.assertEqual((program.killed,S.job),(1,None))

    async def test_change_undo_and_open(self):
        await self.do('build_in_blender',[answer(GOOD)],[DONE],description='a lamp')
        new = GOOD.replace('#ff0000','#00ff00')
        said,done = await self.do('change_blender_model',[answer(new)],[DONE],changes='make it green')
        self.assertIn('I changed the Blender model',done)
        self.assertIn('#ff0000',self.asked[1][1]['content'])
        self.assertIn('#00ff00',(B.OUT/'lamp.py').read_text('utf-8'))
        said,_ = await self.do('change_blender_model',[],[DONE],changes='undo')
        self.assertIn('version before',said)
        self.assertIn('#ff0000',(B.OUT/'lamp.py').read_text('utf-8'))
        B.last = None                                     # after a restart
        with patch('subprocess.Popen') as popen:
            self.assertEqual(await B.open_in_blender(),'I am opening the Lamp in Blender.')
        self.assertEqual(popen.call_args.args[0],[str(self.exe),'--disable-autoexec',str(B.OUT/'lamp.blend')])

    async def test_a_second_model_keeps_the_first(self):
        for _ in range(2):
            await self.do('build_in_blender',[answer(GOOD)],[DONE],description='a lamp')
        self.assertTrue((B.OUT/'lamp.glb').is_file() and (B.OUT/'lamp_2.glb').is_file())

    async def test_refusals(self):
        self.assertIn('real firearms',await B.begin('a working gun'))
        self.assertIn('There is no Blender model yet',await B.open_in_blender())
        self.assertIn('There is no Blender model yet',await B.begin('make it red',change=True))
        with patch.object(team,'gaming',True):
            self.assertIn('gaming mode',await B.begin('a cup'))
        with patch.dict('os.environ',{'BLENDER_PATH':str(self.dir/'nothing')}):
            self.assertIn('BLENDER_PATH',await B.begin('a cup',background=True))

    # ---- finding Blender ----
    async def test_find(self):
        base = self.dir/'Program Files'
        for v in ('3.6','4.10','4.2'):
            p = base/'Blender Foundation'/f'Blender {v}'/'blender.exe'
            p.parent.mkdir(parents=True)
            p.write_bytes(b'')
        with patch.dict('os.environ',{'BLENDER_PATH':'','ProgramFiles':str(base),'ProgramW6432':str(base),'ProgramFiles(x86)':'','LOCALAPPDATA':''}):
            self.assertEqual(B.find().parent.name,'Blender 4.10')
        with patch.dict('os.environ',{'BLENDER_PATH':str(self.exe.parent)}):
            self.assertEqual(B.find(),self.exe)
        with patch.dict('os.environ',{'BLENDER_PATH':''}),patch.object(B,'places',return_value=[]):
            with patch('shutil.which',return_value=str(self.exe)):
                self.assertEqual(B.find(),self.exe)
            with patch('shutil.which',return_value=None):
                self.assertIsNone(B.find())
                self.assertIn('Blender is not on this PC yet',await B.begin('a cup'))
                self.assertEqual(armory.state(armory.BY['blender']),'off')

    # ---- sentences ----
    async def test_sentences(self):
        new = lambda x,**k:('build_in_blender',dict(description=x,**k))
        for s,want in {'make a dragon in blender':new('a dragon'),'create a red sports car with blender':new('a red sports car'),'build me an old lamp using Blender':new('an old lamp'),
                       'in blender, make a castle with four towers':new('a castle with four towers'),'make a robot in blender with glowing eyes':new('a robot with glowing eyes'),
                       'make a chair in my open blender':new('a chair'),'build a castle live in blender':new('a castle'),'make a chair in blender live':new('a chair'),
                       'make a chair in blender in the background':new('a chair',background=True),'make a chair in blender without a window':new('a chair',background=True),'render it with cycles on my gpu':('blender_scene',dict(action='render')),
                       'export the blender model as red car':('blender_scene',dict(action='export',name='red car')),'clear the blender scene':('blender_scene',dict(action='clear')),
                       'open it in blender':('open_in_blender',{}),'open the model in blender':('open_in_blender',{}),
                       'make it blue in blender':('change_blender_model',dict(changes='make it blue')),'change the blender model so that the wheels are bigger':('change_blender_model',dict(changes='the wheels are bigger')),
                       'add a hat to the blender model':('change_blender_model',dict(changes='add a hat'))}.items():
            self.assertEqual(B.parse(s),want,s)
            self.assertEqual(routing.route(s) if hasattr(routing,'route') else B.parse(s),want,s)
        for s in ('open blender','make a 3d model of a blender','make a smoothie in the blender','what is blender','make a 3d model of a gear','make it red'):
            got = B.parse(s)
            self.assertIsNone(got,s)

    async def test_follow_up_sentences_while_a_live_model_is_there(self):
        for s in ('render it','export it as an stl','make the wheels wider','show it rendered'):
            self.assertIsNone(B.parse(s,True),s)
        with patch.object(B,'live_model',dict(title='Car',when=time.monotonic())):
            for s,want in {'render it':('blender_scene',dict(action='render')),'export it as an stl':('blender_scene',dict(action='export')),'export it for 3d printing':('blender_scene',dict(action='export')),
                           'save the model as green dragon':('blender_scene',dict(action='export',name='green dragon')),'show it rendered':('blender_scene',dict(action='rendered_view')),
                           'make the wheels wider':('change_blender_model',dict(changes='make the wheels wider')),'make it metallic red':('change_blender_model',dict(changes='make it metallic red')),
                           'make the key light warmer':('change_blender_model',dict(changes='make the key light warmer')),'undo that':('change_blender_model',dict(changes='undo'))}.items():
                self.assertEqual(B.parse(s,True),want,s)
            for s in ('save it','turn up the volume','remove the reminder','make a note'):
                self.assertIsNone(B.parse(s,True),s)
        with patch.object(B,'live_model',dict(title='Car',when=time.monotonic()-4000)):
            self.assertIsNone(B.parse('make it metallic red',True))

    async def test_colors_need_no_model(self):
        self.assertEqual(B.quick('make it metallic red'),"jk.recolor(None,'#c1121f',metallic=.9,roughness=.24)")
        self.assertIn('roughness=.85',B.quick('paint it matte black'))
        self.assertIn('#102b77',B.quick('make it dark blue'))
        for s in ('make the wheels red','make it faster','make it red and add a wing','make it bigger'):
            self.assertEqual(B.quick(s),'',s)

    async def test_make_it_red_is_about_what_is_in_front(self):
        self.assertIsNone(B.parse('make it red',True))
        with patch.object(S,'alive',lambda k,front=False:k=='blender'):
            self.assertEqual(B.parse('make it red',True),('change_blender_model',dict(changes='make it red')))
        with patch.object(S,'alive',lambda k,front=False:True):
            self.assertIsNone(B.parse('make it red',True))

    # ---- the open window ----
    def window(self,scene=None,key=b'k'*32,answer_key=None):
        """The real add-on and the real builder. Only bpy is a stand-in."""
        B.KEY.write_text(key.hex(),'ascii')
        self.bpy = bpy = Bpy()
        spec = importlib.util.spec_from_file_location('jarvis_live_bridge',config.SETUP/'jarvis_live_bridge.py')
        addon = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules,{'bpy':bpy}):
            spec.loader.exec_module(addon)
        self.addon,self.engine = addon,blender_side.Live(bpy,str(self.dir/'Exports_3D'))
        server = socket.create_server(('127.0.0.1',0))
        addon.state.update(server=server,engine=self.engine,running=None)
        threading.Thread(target=addon.serve,args=(server,answer_key or key),daemon=True).start()
        on = [True]
        def blender():
            with patch.dict(sys.modules,{'bpy':bpy,'bmesh':MagicMock(),'mathutils':types.SimpleNamespace(Vector=Vector)}),patch.object(blender_side,'triangles',lambda b,o:[((0,0,2),(10,0,2),(10,20,32))] if o else []),patch.object(blender_side,'forms',lambda b,o:[]),patch.object(blender_side.Live,'picture',lambda s:(str(self.dir/'check.png'),True)):
                while on[0]:
                    addon.pump()
                    threading.Event().wait(.001)
        t = threading.Thread(target=blender,daemon=True)
        t.start()
        def off():
            on[0] = False
            addon.stop()
            t.join(5)
        self.addCleanup(off)
        p = patch.dict('os.environ',{'BLENDER_PORT':str(server.getsockname()[1])})
        p.start()
        self.addCleanup(p.stop)
        return server.getsockname()[1]

    async def live(self,tool,answers,**args):
        answers = list(answers)
        with patch.object(S,'ask',self.model(answers)):
            said = await registry.execute(dict(name=tool,arguments=args),AsyncMock(return_value=False),AsyncMock())
            if S.job:
                await asyncio.wait_for(S.job['task'],30)
        self.assertEqual(answers,[],'unused')
        return said,self.host.announce.await_args.args[0] if self.host.announce.await_args else ''

    STEPS = "# Step 1: body\nred=jk.paint('#ff0000')\njk.box(40,30,20,(0,0,10),red,name='Body')\n# Step 2: wheels\nfor x in (-1,1):\n    jk.wheel(9,5,(x*20,0,9))\n# Step 3: roof\njk.ball(8,8,8,(0,0,28),red,name='Roof')"

    async def test_live_build_part_by_part(self):
        self.window()
        self.bpy.data.objects.new('Cube of the user',Mesh())
        self.bpy.user_scene = self.bpy.window.scene
        seen,sent = [],B.bridge
        def spy(action,seconds=60,**more):
            seen.append((action,more.get('steps',[''])[0][:16]))
            return sent(action,seconds,**more)
        with patch.object(B,'bridge',spy):
            said,done = await self.live('build_in_blender',[answer(self.STEPS)],description='a toy car')
        self.assertIn('so you can watch',said)
        self.assertEqual(done,'Your Toy car is ready in Blender. It is 10 by 20 by 30 millimeters. I found no free model of it, so I built it myself.')
        self.assertEqual(seen,[('ping',''),('ping',''),('stage',''),('exec_steps','# Step: body\n# S'),('exec_steps','# Step: wheels\n#'),('exec_steps','# Step: roof\n# S'),('check',''),('finish','')])
        # A scene of its own, with lights and camera, the viewport in Material Preview, and nothing of the user is gone
        scene = self.bpy.window.scene
        self.assertIsNot(scene,self.bpy.user_scene)
        self.assertIn('Cube of the user',[o.name for o in self.bpy.data.objects])
        self.assertLessEqual({'Key light','Fill light','Rim light','Jarvis camera','Body','Roof','Tire'},{re.sub(r'\.\d+$','',o.name) for o in scene.objects})
        self.assertEqual(self.bpy.area.spaces.active.shading.type,'MATERIAL')
        self.assertIs(scene.camera.name,next(o.name for o in scene.objects if o.name=='Jarvis camera'))
        self.assertFalse([o.name for o in scene.objects if o.hidden])
        root = next(o for o in scene.objects if o.get('jarvis_root'))
        self.assertEqual(tuple(root.location),(-5,-10,-2))
        self.assertTrue(B.recent())
        self.assertIn('Jarvis: wheels',self.bpy.headers)
        self.assertIsNone(self.bpy.headers[-1])

    async def test_parts_of_one_statement_appear_one_after_the_other(self):
        self.window()
        await self.live('build_in_blender',[answer("# Step 1: car\njk.car(style='sports')")],description='a sports car')
        self.assertGreater(self.bpy.most_hidden,60)
        self.assertGreater(len(self.bpy.shown),60)

    async def test_live_mistakes_are_left_out_and_repaired(self):
        self.window()
        said,done = await self.live('build_in_blender',[answer(self.STEPS.replace('jk.ball(8,8,8','jk.boll(8,8,8')),answer("jk.ball(8,8,8,(0,0,28),red,name='Roof')")],description='a toy car')
        self.assertIn('is ready in Blender',done)
        self.assertNotIn('left',done)
        self.assertIn("jk.boll",self.asked[1][1]['content'])
        self.assertNotIn("name='Body'",self.asked[1][1]['content'])          # what worked is not made again
        names = [o.name for o in self.bpy.window.scene.objects]
        self.assertEqual((names.count('Body'),names.count('Roof')),(1,1))
        bad = answer("# Step 1: body\njk.box(4,3,2,name='Body')\n# Step 2: bad\nopen('x')")
        said,done = await self.live('build_in_blender',[bad]+[answer("open('x')\njk.nothing")]*2,description='a box')
        self.assertIn('did not work, so I left',done)

    async def test_live_change_keeps_the_scene(self):
        self.window()
        await self.live('build_in_blender',[answer(self.STEPS)],description='a toy car')
        scene = self.bpy.window.scene
        before = {o.name for o in scene.objects}
        said,done = await self.live('change_blender_model',[],changes='make it metallic red')       # no model needed
        self.assertEqual((said,done),('I am changing it in Blender.','Done.'))
        said,done = await self.live('change_blender_model',[answer("jk.stretch('Wheel',x=1.5)\njk.discard('Roof')\njk.box(2,2,2,(0,0,30),name='Horn')")],changes='make the wheels wider and replace the roof by a horn')
        self.assertEqual(done,'Done.')
        self.assertIn('"name": "Body"',self.asked[-1][1]['content'])
        self.assertIs(self.bpy.window.scene,scene)
        self.assertEqual(({o.name for o in scene.objects}-before,before-{o.name for o in scene.objects}),({'Horn'},{'Roof'}))
        self.assertEqual({o.scale[0] for o in scene.objects if o.name.startswith('Wheel')},{1.5})
        said,_ = await self.live('change_blender_model',[],changes='undo')
        self.assertIn('took back the last step',said)

    async def test_live_programs_are_checked_in_blender_too(self):
        self.window()
        await self.live('build_in_blender',[answer(self.STEPS)],description='a toy car')
        for code in ('import os','bpy.data.objects.remove(bpy.data.objects[0])','bpy.ops.wm.quit_blender()','open("x")'):
            got = await asyncio.to_thread(B.bridge,'exec_steps',20,steps=[code])
            self.assertIn('not allowed',got['failed'][0]['error'],code)

    async def test_export_and_render(self):
        self.window()
        await self.live('build_in_blender',[answer(self.STEPS)],description='a toy car')
        said,done = await self.live('blender_scene',[],action='export')
        self.assertEqual((said,done),('I am saving it.','Saved as toy_car in Exports_3D: a .glb, an .stl for printing, and the Blender file.'))
        self.assertEqual(sorted(p.name for p in B.OUT.iterdir()),['toy_car.blend','toy_car.glb','toy_car.stl'])
        said,done = await self.live('blender_scene',[],action='export',name='My Best Car!')
        self.assertTrue((B.OUT/'my_best_car.glb').is_file())
        with patch.object(B,'free_memory',AsyncMock()) as free:
            said,done = await self.live('blender_scene',[],action='render')
        free.assert_awaited_once()
        self.assertIn('on your Radeon RX 7800 XT',done)
        self.assertEqual((self.bpy.window.scene.render.engine,self.bpy.window.scene.cycles.device),('CYCLES','GPU'))
        self.assertEqual(self.bpy.cycles.compute_device_type,'HIP')
        # The other side gives a name, never a place
        for name in ('../x','C:\\x','a b',''):
            self.assertIn('not a file name',(await asyncio.to_thread(B.bridge,'export',20,name=name))['error'])

    async def test_only_his_own_scene(self):
        self.window()
        for action in ('exec_steps','export','render','clear'):
            got = await asyncio.to_thread(B.bridge,action,20,steps=['jk.box(1,1,1)'],name='x')
            self.assertIn('not one of mine',got['say'])
        self.bpy.context.mode = 'EDIT_MESH'
        self.assertIn('Leave Edit Mode',(await asyncio.to_thread(B.bridge,'stage',20,title='x'))['say'])

    async def test_clear_takes_only_what_jarvis_built(self):
        self.window()
        mine = self.bpy.data.objects.new('Mine',Mesh())
        await self.live('build_in_blender',[answer(self.STEPS)],description='a toy car')
        said,_ = await self.live('blender_scene',[],action='clear')
        self.assertIn('Your own things are untouched',said)
        self.assertIn(mine,list(self.bpy.data.objects))
        self.assertEqual({o.name for o in self.bpy.window.scene.objects},{'Key light','Fill light','Rim light','Jarvis camera'})

    async def test_the_key_is_needed_on_both_sides(self):
        port = self.window(answer_key=b'x'*32)
        self.assertIsNone(await asyncio.to_thread(B.bridge,'exec_steps',5,steps=['jk.box(1,1,1)']))
        # A web page that posts to this port gets nothing done either
        def web():
            with socket.create_connection(('127.0.0.1',port),2) as s:
                s.sendall(b'POST / HTTP/1.1\r\n\r\n{"action":"exec_steps","steps":["jk.box(1,1,1)"]}')
                s.settimeout(2)
                got = b''
                with contextlib.suppress(OSError):
                    while part := s.recv(500):
                        got += part
                return got
        self.assertRegex(await asyncio.to_thread(web),rb'^JARVIS-BLENDER-2 \w+\n$')
        self.assertTrue(self.addon.jobs.empty())

    async def test_blender_is_opened_when_it_is_closed(self):
        with socket.create_server(('127.0.0.1',0)) as s:
            free = s.getsockname()[1]
        pings = [None,None,dict(ok=True)]
        with patch.dict('os.environ',{'BLENDER_PORT':str(free)}),patch('subprocess.Popen') as popen,patch.object(B,'bridge',lambda *a,**k:pings.pop(0)):
            popen.return_value.poll.return_value = None
            self.assertEqual(await B.window(),'')
        args,env = popen.call_args.args[0],popen.call_args.kwargs['env']
        self.assertEqual(args,[str(self.exe),'--disable-autoexec','--python',str(config.SETUP/'jarvis_live_bridge.py'),'--','--port',str(free)])
        self.assertNotIn('--background',args)
        self.assertNotIn('BLENDER_PATH',env)
        self.assertGreater(len(B.KEY.read_text()),60)

    async def test_the_start_up_script_of_blender(self):
        bpy = Bpy()
        bpy.context.preferences.view = types.SimpleNamespace(show_splash=True)
        later = []
        bpy.app.timers.register = lambda f,**k:later.append(f)
        bpy.app.timers.is_registered.return_value = False
        with patch.dict(sys.modules,{'bpy':bpy}),patch.object(sys,'argv',['blender','--python','x','--','--port','0']):
            sys.modules.pop('jarvis_live_bridge',None)
            exec(compile((config.SETUP/'jarvis_live_bridge.py').read_text('utf-8'),str(config.SETUP/'jarvis_live_bridge.py'),'exec'),dict(__name__='__main__',__file__=str(config.SETUP/'jarvis_live_bridge.py')))
            module = sys.modules['jarvis_live_bridge']
            self.addCleanup(module.stop)
            self.assertFalse(bpy.context.preferences.view.show_splash)
            self.assertEqual(bpy.utils.register_class.call_count,2)         # the button and the panel; the settings only when installed
            with patch.object(module,'folder_of',return_value=self.dir):
                self.assertIn('Choose the jarvis folder',module.start(0))
            app = self.dir/'app'/'Source';(app/'python').mkdir(parents=True);(app.parent/'Data').mkdir()
            (app/'python'/'blender_side.py').write_text((config.CODE/'blender_side.py').read_text('utf-8'),'utf-8')
            with patch.object(module,'folder_of',return_value=app):
                self.assertIn('Start Jarvis once',module.start(0))
                (app.parent/'Data'/'blender_bridge.key').write_text('ab'*32)
                later[0]()
            self.assertTrue(bpy.context.preferences.view.show_splash)
            self.assertIsNotNone(module.state['server'])
            self.assertIn(module.pump,later)
            self.assertEqual(module.pump(),.1)

    async def test_blender_does_not_open(self):
        with socket.create_server(('127.0.0.1',0)) as s:
            free = s.getsockname()[1]
        with patch.dict('os.environ',{'BLENDER_PORT':str(free)}),patch('subprocess.Popen') as popen,patch.object(B,'OPENING',.7):
            popen.return_value.poll.return_value = 1
            self.assertIn('closed right after',await B.window())
            popen.return_value.poll.return_value = None
            self.assertIn('Start Jarvis Live Bridge',await B.window())
            self.assertIn('cannot reach an open Blender window',(await self.live('blender_scene',[],action='render'))[0])
        with socket.create_server(('127.0.0.1',0)) as other,patch.dict('os.environ',{'BLENDER_PORT':str(other.getsockname()[1])}),patch.object(B,'bridge',return_value=None):
            self.assertIn('does not answer me',await B.window())

    async def test_blender_is_closed_while_building(self):
        self.window()
        real = B.bridge
        with patch.object(B,'bridge',lambda a,s=60,**k:None if a=='exec_steps' else real(a,s,**k)):
            said,done = await self.live('build_in_blender',[answer(self.STEPS)],description='a toy car')
        self.assertIn('Was it closed?',done)
        self.assertIsNone(S.job)

PHONE = json.dumps(dict(size=[72,10,150],palette=dict(body=dict(kind='metal',color='#8f949b'),screen=dict(kind='glass',color='#ff0000')),parts=[
    dict(name='Body',size=[72,8,150],at=[0,0,75],material='body',shape='slab',corner=12),dict(name='Screen',size=[68,.6,146],at=[0,-4,75],material='screen',shape='slab'),
    dict(name='Lens',size=[14,1,14],at=[20,300,130],material='screen',shape='cylinder along y'),dict(name='Button',size=[1,3,16],at=[90,0,100],material='body',shape='box')]))

class RealModels(Blender):
    """Tier 1: a model from the internet. The internet and Blender are replaced here."""
    def setUp(self):
        super().setUp()
        self.found = [dict(points=12,id='a'*32,title='Toyota Supra',author='Ann',license='CC Attribution',page='p',url='https://huggingface.co/a.glb'),dict(points=11,id='b'*32,title='Supra',author='Bob',license='CC0',page='p',url='https://huggingface.co/b.glb')]
        self.fetched,self.broken = [],set()
        def download(url,path,*a):
            self.fetched.append(url)
            path.write_bytes(b'nothing' if url in self.broken else glb())
        def look(words):
            got = [(c,B.rate(words,c['title'],['toyota'],likes=99 if c['author']=='Ann' else 0,faces=20000)) for c in self.found]
            return [dict(c,points=p) for c,p in got if p is not None]
        async def judge(thing,found):
            return found
        for q in (patch.object(B,'find_model',FIND_MODEL),patch.object(B,'from_sketchfab',look),patch.object(B,'from_museum',lambda w:[]),patch.object(B,'from_github',lambda w:[]),patch.object(B,'download',download),patch.object(B,'judge',judge)):
            q.start()
            self.addCleanup(q.stop)

    async def test_it_is_kept_and_not_fetched_again(self):
        got = await B.find_model('a metallic crimson Toyota Supra')
        self.assertEqual((got['file'],got['color'],got['author']),('toyota_supra.glb',('#a5122a',.9,.24),'Ann'))
        again = await B.find_model('Toyota Supra')
        self.assertEqual((again['kept'],again['title'],len(self.fetched)),(True,'Toyota Supra',1))
        other = await B.find_model('another Toyota Supra')
        self.assertEqual(other['author'],'Bob')
        self.assertEqual(json.loads((B.cache()/'toyota_supra.json').read_text('utf-8'))['license'],'CC0')

    async def test_a_damaged_file_is_passed_over(self):
        self.broken.add('https://huggingface.co/a.glb')
        self.assertEqual((await B.find_model('Toyota Supra'))['author'],'Bob')
        self.broken.add('https://huggingface.co/b.glb')
        B.spoil(dict(file='toyota_supra.glb'))
        self.assertIsNone(await B.find_model('Toyota Supra'))
        self.assertEqual([p.name for p in B.cache().iterdir()],[])

    async def test_no_internet(self):
        def gone(words):
            raise OSError('no network')
        with patch.multiple(B,from_sketchfab=gone,from_museum=gone,from_github=gone):
            self.assertIsNone(await B.find_model('Toyota Supra'))

    async def test_a_file_of_the_user_comes_first(self):
        B.cache().mkdir(parents=True)
        (B.cache()/'My Mountain Bike.glb').write_bytes(glb())
        got = await B.find_model('a mountain bike')
        self.assertEqual((got['file'],self.fetched),('my_mountain_bike.glb',[]))
        B.spoil(got)
        self.assertTrue((B.cache()/'My Mountain Bike.glb').is_file())

    async def test_without_a_window(self):
        said,done = await self.do('build_in_blender',[],[dict(DONE,asset=True,colored=1)],description='a crimson Toyota Supra with a big wing')
        self.assertIn('It is a real model, "Toyota Supra" by Ann, CC Attribution. I left out: with a big wing.',done)
        self.assertEqual(blender_side.check(self.program.job['code']),'')
        self.assertIn("jk.asset('toyota_supra.glb','#a5122a')",self.program.job['code'])
        self.assertEqual(Path(self.program.job['assets']),B.cache())

    async def test_live_and_what_does_not_open(self):
        seen,bad = [],["Toyota Supra"]
        def bridge(action,seconds=60,**more):
            seen.append((action,more.get('kind','')))
            if action=='exec_steps' and bad:
                bad.pop()
                return dict(ok=False,failed=[dict(code='',error='RuntimeError: bad file')])
            return dict(ok=True,assets=True,seen=True,size=[2,1,.6],colored=0)
        with patch.object(B,'bridge',bridge),patch.object(B,'from_behind',AsyncMock(return_value=True)):
            said,done = await self.live('build_in_blender',[],description='a red Toyota Supra')
        self.assertIn('real model of it first',said)
        self.assertIn('by Bob',done)
        self.assertIn('Its color is fixed',done)
        self.assertEqual([a for a in seen if a[0]!='ping'],[('stage','asset'),('exec_steps',''),('exec_steps',''),('check',''),('check',''),('finish','')])
        self.assertTrue(B.recent())
        self.assertIs(B.note_of(B.cache()/'toyota_supra.glb')['back'],True)
        with patch.object(B,'bridge',bridge),patch.object(B,'from_behind',AsyncMock(return_value=None)) as looked:
            await self.live('build_in_blender',[],description='a Toyota Supra')
        looked.assert_not_awaited()                     # it is remembered

    async def test_no_coding_model_is_needed(self):
        with patch.object(brains,'installed',AsyncMock(return_value=None)):
            said,done = await self.do('build_in_blender',[],[dict(DONE,asset=True)],description='a Toyota Supra')
            self.assertIn('real model',done)
            self.found = []
            B.spoil(dict(file='toyota_supra.glb'))
            said,done = await self.do('build_in_blender',[],[],description='a Toyota Supra')
            self.assertIn('Ollama does not answer',done)
            self.assertIn('Ollama does not answer',await B.begin('a custom bracket'))

    async def test_an_older_window_is_said(self):
        with patch.object(B,'bridge',lambda *a,**k:dict(ok=True)):
            said,done = await self.live('build_in_blender',[],description='a Toyota Supra')
        self.assertIn('older connection',done)

# The tests of the class above it are not run a second time
for _name in [n for n in dir(Blender) if n.startswith('test_') and n not in RealModels.__dict__]:
    setattr(RealModels,_name,None)

class Words(unittest.TestCase):
    def test_what_he_wants(self):
        for text,words,color,rest in (('a metallic crimson Toyota Supra','toyota supra',('#a5122a',.9,.24),''),('iPhone 17 Pro','iphone 17 pro',None,''),('a Tesla Model S in dark blue','tesla model s',('#102b77',None,None),''),
                                      ('a Supra with a wing, in red','supra',('#c1121f',None,None),'with a wing'),('a very detailed 3D model of a samurai','samurai',None,'')):
            w = B.wish(text)
            self.assertEqual((' '.join(w['words']),w['color'],w['rest']),(words,color,rest),text)
        for text,yes in {'Pikachu':1,'office chair':1,'a mountain bike':1,'a custom bracket':0,'a box 40 x 30 mm':0,'a parametric vase':0,'a car from scratch':0,'a robot with glowing eyes':0,'a Toyota Supra with a wing':1}.items():
            self.assertEqual(B.named_thing(text),bool(yes),text)

    def test_which_model_fits(self):
        r = lambda words,name,**k:B.rate(words.split(),name,**k)
        self.assertIsNone(r('iphone 17 pro','iPhone 14 Pro',tags=['iphone 17']))
        self.assertIsNone(r('pikachu','Charizard',tags=['pikachu']))
        self.assertIsNone(r('cat','Cat',size=500_000_000))
        self.assertGreater(r('iphone 17 pro','iPhone17Pro'),r('iphone 17 pro','iPhone 17 Pro Max'))
        self.assertGreater(r('mountain bike','Mountain Bike',likes=5),r('mountain bike','Mountain Bike Wheel',likes=900))
        self.assertGreater(r('horse','Horse',faces=20000),r('horse','Horse',faces=300))

    def test_only_known_places_and_whole_files(self):
        for url,yes in {'https://huggingface.co/x':1,'https://cas-bridge.xethub.hf.co/x':1,'http://huggingface.co/x':0,'https://huggingface.co.evil.com/x':0,'https://evilhf.co/x':0,'file:///c:/x':0}.items():
            self.assertEqual(B.trusted(url),bool(yes),url)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'a.glb'
            p.write_bytes(glb())
            self.assertEqual(B.sound(p),'')
            far = glb().replace(b'"buffers": [{"byteLength"',b'"buffers": [{"uri":"file:///c:/x","byteLength"')
            j = struct.unpack('<I',glb()[12:16])[0]+len(far)-len(glb())
            p.write_bytes(far[:8]+struct.pack('<I',len(far))+struct.pack('<I',j)+far[16:])
            self.assertIn('other files',B.sound(p))
            for data in (b'',b'<html>',glb()[:-5]):
                p.write_bytes(data)
                self.assertTrue(B.sound(p))

    def test_downloading_checks_every_step(self):
        class Answer:
            def __init__(self,status,data=b'',to=None):
                self.status,self.data,self.to = status,[data[i:i+5] for i in range(0,len(data),5)],to
            getheader = lambda self,name:self.to
            read1 = lambda self,n:self.data.pop(0) if self.data else b''
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'a.glb'
            def go(*answers,limit=100):
                left = list(answers)
                with patch('fetching.connect',lambda *a:(left.pop(0),Mock())):
                    B.download('https://huggingface.co/a',p,limit)
            go(Answer(302,to='https://cdn.hf.co/b'),Answer(200,b'0123456789'))
            self.assertEqual(p.read_bytes(),b'0123456789')
            for answers,limit in (([Answer(302,to='https://elsewhere.com/b')],100),([Answer(404)],100),([Answer(200,b'0123456789')],7)):
                with self.assertRaises(OSError):
                    go(*answers,limit=limit)
            self.assertEqual([q.name for q in Path(d).iterdir()],['a.glb'])

class Plans(Blender):
    """Tier 2: first the plan, then the program."""
    async def test_the_plan_is_corrected(self):
        sheet = B.blueprint('Here:\n```json\n'+PHONE+'\n```')
        size = sheet['size']
        for p in sheet['parts']:
            for j,(low,high) in enumerate(((-size[0]/2,size[0]/2),(-size[1]/2,size[1]/2),(0,size[2]))):
                self.assertGreaterEqual(p['at'][j]-p['size'][j]/2,low-.02,p['name'])
                self.assertLessEqual(p['at'][j]+p['size'][j]/2,high+.02,p['name'])
        boxes = [([p['at'][j]-p['size'][j]/2 for j in range(3)],[p['at'][j]+p['size'][j]/2 for j in range(3)]) for p in sheet['parts']]
        self.assertEqual(len(blender_side.islands(len(boxes),lambda i,j:blender_side.near(boxes[i],boxes[j],.05))),1)
        self.assertNotEqual(sheet['palette']['screen']['color'],'#ff0000')
        for code in (B.draft(sheet),B.materials(sheet)):
            self.assertEqual(blender_side.check(code,True),'')
        for bad in ('no','{"size":[1,2],"parts":[]}','{"size":[1,2,3],"parts":[{"name":"a","size":[1,1,1],"at":[0,0,0]}]}','{"size":["a",2,3],"parts":[]}'):
            with self.assertRaises((ValueError,TypeError)):
                B.blueprint(bad)

    async def test_what_is_hidden_comes_out(self):
        sheet = B.blueprint(PHONE.replace('"at": [0, -4, 75]','"at": [0, -3.5, 75]'))
        body,screen = sheet['parts'][:2]
        self.assertLess(screen['at'][1]-screen['size'][1]/2,body['at'][1]-body['size'][1]/2-.05)

    async def test_what_holds_things_is_open(self):
        part = lambda name,size,at,shape:dict(name=name,size=size,at=at,shape=shape,material='a')
        sheet = B.blueprint(json.dumps(dict(size=[100,80,50],palette=dict(a=dict(kind='plastic',color='#808890')),parts=[part('Base',[100,80,5],[0,0,2.5],'slab'),part('Compartment 1',[100,60,40],[0,10,30],'box'),
            part('Pen cup',[20,20,46],[-40,-30,27],'cylinder along z'),part('Front trim',[100,60,3],[0,10,48.5],'slab')])))
        self.assertEqual([(p['name'],p['shape']) for p in sheet['parts']],[('Base','slab'),('Compartment 1','tray'),('Pen cup','cup')])
        # No two sides in one plane: that flickers
        base,tray = sheet['parts'][:2]
        self.assertLess(base['at'][0]+base['size'][0]/2+tray['size'][0]/2,100-.01)
        # The compartment stands on the base, and ends where the cup begins
        self.assertLess(abs(tray['at'][2]-tray['size'][2]/2-5),.5)
        cup = sheet['parts'][2]
        self.assertGreaterEqual(tray['at'][1]-tray['size'][1]/2,cup['at'][1]+cup['size'][1]/2-.5)
        self.assertIn('Bin left',B.plan_guide('a custom desk organizer'))
        self.assertIn('Snout',B.plan_guide('a little dragon'))
        self.assertIn('Lens top',B.plan_guide('a phone from scratch'))

    async def test_two_steps(self):
        with patch.object(B,'plan',PLAN_STEP):
            said,done = await self.do('build_in_blender',['I think so.',PHONE,PHONE,answer("jk.box(72,8,150,(0,0,75),m_body,name='Body')\njk.ball(3,3,3,(0,0,150),m_body,name='Knob')")],[dict(DONE,checked=dict(redone=['Lens']))],description='a custom phone')
        self.assertIn('is ready',done)
        self.assertIn('no JSON',self.asked[1][1]['content'])
        self.assertIn('only 4 parts',self.asked[2][1]['content'])
        self.assertIn("jk.part('slab',",self.asked[3][1]['content'])
        code = self.program.job['code']
        self.assertTrue(code.startswith("m_body=jk.metal('#8f949b')"))
        self.assertIn("jk.part('slab'",code)            # the plain box lost its round corners
        self.assertIn("name='Knob'",code)
        self.assertEqual(set(self.program.job['plan']['lines']),{'Body','Screen','Lens','Button'})

    async def test_an_animal_gets_a_body(self):
        told = dict(fits=True,stance='upright',body='#5f8f56',ears='wrong',wings='bat',tail='thick',snout='short',horns='small',spikes=True,feet='claws',head=99,plump='x',extra=[])
        with patch.object(B,'plan',PLAN_STEP):
            said,done = await self.do('build_in_blender',[json.dumps(told)],[DONE],description='a custom baby dragon')
            self.assertIn('is ready',done)
            self.assertEqual(len(self.asked),1)                 # no program has to be written
            code = self.program.job['code']
            self.assertIn("jk.creature(stance='upright',ears='none',wings='bat'",code)
            self.assertIn('head=1.6,plump=1.0',code)
            self.assertEqual(blender_side.check(code),'')
            # What it wears is written by the model, the body stays
            said,done = await self.do('build_in_blender',[json.dumps(dict(told,extra=['a red scarf'])),answer("jk.creature(stance='sits')\njk.torus(12,3,(0,0,60),m_cloth,name='Scarf')")],[DONE],description='a custom baby dragon with a scarf')
        self.assertIn('Your work is only this: a red scarf',self.asked[-1][1]['content'])
        self.assertIn("jk.creature(stance='upright'",self.program.job['code'])
        self.assertIn("name='Scarf'",self.program.job['code'])

    async def test_what_everybody_knows_about_animals(self):
        look = lambda task,**k:B.shaped(json.dumps(dict(fits=True,**k)),task)['parts'][0]['line']
        self.assertIn("horns='one'",look('a unicorn',stance='upright',wings='bat'))
        self.assertIn("stance='stands'",look('a horse',stance='sits'))
        self.assertIn("wings='feathers'",look('an owl',snout='none'))
        self.assertIsNone(B.shaped('{"fits":false}','an octopus'))
        for stance in blender_side.TRAITS['stance']:
            for one in blender_side.TRAITS.items():
                for word in one[1]:
                    parts,where,k = blender_side.anatomy(**{'stance':stance,one[0]:word})
                    self.assertGreater(len(parts),12)
                    self.assertGreater(where['top_of_head'][2],where['chest'][2])

    async def test_no_plan_no_guessing(self):
        with patch.object(B,'plan',PLAN_STEP):
            said,done = await self.do('build_in_blender',['no']*3,[],description='a custom phone')
        self.assertIn('could not make a good plan',done)

    async def test_when_the_program_keeps_failing_the_plan_is_built(self):
        bad = dict(ok=False,error='x')
        with patch.object(B,'plan',AsyncMock(return_value=B.blueprint(PHONE))):
            said,done = await self.do('build_in_blender',[answer('jk.no()')]*4,[bad]*3+[DONE],description='a custom phone')
        self.assertIn('is ready',done)
        self.assertIn(B.draft(B.blueprint(PHONE)),self.program.job['code'])
for _name in [n for n in dir(Blender) if n.startswith('test_') and n not in Plans.__dict__]:
    setattr(Plans,_name,None)

class LookingAgain(unittest.TestCase):
    def test_boxes(self):
        s = blender_side
        a,b,c = ([0,0,0],[10,10,10]),([9,0,0],[20,10,10]),([25,0,0],[30,10,10])
        self.assertEqual(s.gap(a,b),[0,0,0])
        self.assertEqual(s.gap(c,b),[-5,0,0])
        boxes = [a,b,c]
        self.assertEqual(s.islands(3,lambda i,j:s.near(boxes[i],boxes[j],1)),[[0,1],[2]])
        self.assertTrue(s.upside_down([(0,90),(50,50),(100,5)]))
        self.assertFalse(s.upside_down([(0,5),(50,50),(100,90)]))
        self.assertFalse(s.upside_down([(5,5),(5,5),(5,5)]))

    def test_names_and_colors(self):
        s = blender_side
        self.assertTrue(s.matches('Front leg left','Front_leg.003'))
        self.assertFalse(s.matches('Lens','Body'))
        for c in ('#ff0000','#00ff00','#0000ff','#ff0'):
            self.assertNotEqual(s.natural(c),c)
        for c in ('#c1121f','#8f949b','#ffffff',(1,0,0)):
            self.assertEqual(s.natural(c),c)

    def test_a_floor_that_came_along(self):
        car = dict(box=([-1,-2,0],[1,2,1]),count=900)
        floor,sky,wheel = dict(box=([-9,-9,-.01],[9,9,0]),count=4),dict(box=([-50,-50,-50],[50,50,50]),count=90),dict(box=([-1,-2,0],[-.8,-1,.5]),count=100)
        for q,yes in ((floor,True),(sky,True),(wheel,False),(car,False)):
            self.assertEqual(blender_side.backdrop(q,[car,floor,wheel] if q is not sky else [car,sky]),yes)

REAL = next(iter(B.places()),None)
@unittest.skipUnless(REAL,'Blender is not on this PC')
class RealBlender(unittest.TestCase):
    """The same jobs in the real Blender, without a window."""
    def job(self,code,**more):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        d = Path(d.name)
        (d/'cache').mkdir()
        (d/'cache'/'box.glb').write_bytes(glb())
        (d/'job.json').write_text(json.dumps(dict(code=code,title='Test',out=str(d/'model'),result=str(d/'result.json'),assets=str(d/'cache'),**more)),'utf-8')
        subprocess.run([str(REAL),'--background','--factory-startup','--disable-autoexec','-noaudio','--python',str(config.CODE/'blender_side.py'),'--',str(d/'job.json')],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=120)
        return json.loads((d/'result.json').read_text('utf-8')),d

    def test_a_downloaded_model(self):
        got,d = self.job("r=jk.asset('box.glb','#a5122a',metallic=.9)\no=bpy.context.scene.objects['Box']\nbpy.context.view_layer.update()\nassert abs(max(o.dimensions)-2)<1e-4 and abs(o.location.z-o.dimensions.z/2)<1e-4 and abs(o.location.x)<1e-4\nassert abs(o.data.materials[0].node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value-.9)<1e-4")
        self.assertTrue(got['ok'],got)
        self.assertEqual((got['colored'],max(got['size'])),(1,100.0))
        for name in ('../job.json','no.glb'):
            self.assertIn('ValueError',self.job(f'jk.asset({name!r})')[0]['error'])

    def test_animals(self):
        code = '\n'.join(f"jk.move(jk.creature(stance={s!r},wings={w!r},tail={t!r},ears={e!r},snout={m!r},horns={h!r},spikes='yes',mane='yes',feet={f!r}),at=({i*200},0,0))" for i,(s,w,t,e,m,h,f) in enumerate((
            ('sits','none','bushy','pointed','long','none','paws'),('stands','bat','thin','floppy','short','one','hooves'),('upright','feathers','thick','round','beak','large','claws'))))
        got,_ = self.job(code)
        self.assertTrue(got['ok'],got)
        self.assertGreater(got['size'][2],90)
        self.assertLess(got['size'][2],190)

    def test_a_tray_and_a_cup_are_open(self):
        got,_ = self.job('''m=jk.plastic('#808890')
for kind in ('tray','cup'):
    o=jk.part(kind,[60,40,30],[0,0,15],m,kind.title())
    bpy.context.view_layer.update()
    assert [round(q,1) for q in o.dimensions]==[60,40,30],tuple(o.dimensions)
    hit,where,_,_=o.ray_cast((0,0,40),(0,0,-1))
    assert hit and where.z<-8,(kind,tuple(where))''')
        self.assertTrue(got['ok'],got)

    def test_mistakes_are_corrected(self):
        sheet = B.blueprint(PHONE)
        code = B.materials(sheet)+"\n"+B.draft(sheet)
        code = '\n'.join(l for l in code.split('\n') if "'Lens'" not in l and "'Screen'" not in l)
        code += "\njk.no(1)\njk.box(68,.6,146,(0,-90,75),m_screen,name='Screen')\njk.cylinder(2,3,(20,-9,40),m_body,name='Knob')\njk.box(300,3,3,(0,0,60),m_body,name='Pole')"
        got,_ = self.job(code,plan=B.measure(sheet))
        self.assertTrue(got['ok'],got)
        self.assertIn("'no'",got['skipped'][0])
        look = got['checked']
        self.assertLessEqual({'Lens','Screen'},set(look['redone']))
        self.assertIn('pole',look['dropped'])
        self.assertFalse(look['loose'])
        self.assertLess(got['size'][0],76)
        self.assertLess(got['size'][1],16)

    def test_on_its_head_and_loose(self):
        plan = dict(size=[40,40,100],parts=[dict(name=n,size=[20,20,20],at=[0,0,z]) for n,z in (('Foot',10),('Stem',50),('Head',90))],lines={})
        got,_ = self.job("jk.box(20,20,20,(0,0,90),name='Foot')\njk.box(8,8,62,(0,0,50),name='Stem')\njk.ball(10,10,10,(0,0,10),name='Head')\njk.ball(3,3,3,(17,0,50),name='Loose')\nbpy.context.view_layer.update()",plan=dict(plan,parts=plan['parts']))
        self.assertTrue(got['ok'],got)
        self.assertTrue(got['checked']['turned'])
        self.assertIn('loose',got['checked']['moved']+got['checked']['dropped'])
        self.assertFalse(got['checked']['loose'])

class Vector(tuple):
    """As much of mathutils as the builder uses."""
    def __new__(cls,v):
        return super().__new__(cls,v)
    __add__ = lambda a,b:Vector(x+y for x,y in zip(a,b))
    __mul__ = lambda a,k:Vector(x*k for x in a)
    normalized = lambda a:Vector(blender_side.unit(a))
    to_track_quat = lambda a,x,y:('turned',tuple(a))

class Mesh:
    def __init__(self):
        self.materials,self.polygons,self.points = [],[],[]
    def from_pydata(self,v,e,f):
        self.points = v
    validate = update = lambda self:None

class Thing(dict):
    """An object of Blender: also a dict, for its own notes."""
    __hash__ = object.__hash__
    __eq__ = object.__eq__
    def __init__(self,bpy,name,data):
        super().__init__()
        self.bpy,self.name,self.data,self.parent,self.hidden = bpy,name,data,None,False
        self.type = 'EMPTY' if data is None else 'MESH' if isinstance(data,Mesh) else 'LIGHT'
        self.location,self.scale,self.rotation_euler = Vector((0,0,0)),(1,1,1),(0,0,0)
        self.modifiers,self.users_collection = MagicMock(),()
        self.bound_box,self.dimensions = [(0,0,0),(5,5,5)],(5,5,5)
        self.matrix_world = types.SimpleNamespace(translation=(0,0,0))
    @property
    def material_slots(self):
        return [types.SimpleNamespace(material=m) for m in self.data.materials] if self.type=='MESH' else []
    def hide_set(self,on):
        self.hidden = on
        self.bpy.most_hidden = max(self.bpy.most_hidden,sum(o.hidden for o in self.bpy.data.objects))
        if not on:
            self.bpy.shown.append(self.name)
    visible_get = lambda self:not self.hidden

class Matrix:
    translation = (0,0,0)
    def __matmul__(self,v):
        return v

class Many(list):
    def __init__(self,make):
        super().__init__()
        self.make = make
    def new(self,name,*more):
        names,n,first = {o.name for o in self},1,name
        while name in names:
            name,n = f'{first}.{n:03d}',n+1
        self.append(self.make(name,*more))
        return self[-1]
    def remove(self,o,do_unlink=False):
        super().remove(o)
        for s in o.bpy.data.scenes:
            if o in s.objects:
                s.objects.remove(o)

class Scene(dict):
    __hash__ = object.__hash__
    __eq__ = object.__eq__
    def __init__(self,name):
        super().__init__()
        self.name,self.objects,self.unit_settings,self.render,self.cycles = name,[],Mock(),Mock(image_settings=Mock()),Mock()
        self.collection = types.SimpleNamespace(objects=types.SimpleNamespace(link=self.objects.append))

class Bpy(types.ModuleType):
    """A stand-in for the bpy module, with one window."""
    def __init__(self):
        super().__init__('bpy')
        self.headers,self.shown,self.most_hidden = [],[],0
        def thing(name,data):
            t = Thing(self,name,data)
            t.matrix_world = Matrix()
            return t
        def material(name):
            inputs = {k:types.SimpleNamespace(default_value=None) for k in ('Base Color','Metallic','Roughness','Coat Weight','Transmission Weight','Emission Color','Emission Strength')}
            return types.SimpleNamespace(name=name,node_tree=types.SimpleNamespace(nodes=[types.SimpleNamespace(type='BSDF_PRINCIPLED',inputs=inputs)]))
        plain = lambda name,*a:Mock(**{'name':name})
        world = lambda name:types.SimpleNamespace(name=name,node_tree=MagicMock(nodes=MagicMock()))
        self.data = types.SimpleNamespace(objects=Many(thing),meshes=Many(lambda n:Mesh()),materials=Many(material),lights=Many(plain),cameras=Many(plain),worlds=Many(world),scenes=Many(Scene),curves=Many(plain))
        self.data.meshes.new = lambda n:Mesh()
        space = types.SimpleNamespace(shading=Mock(type='SOLID'),region_3d=types.SimpleNamespace(view_distance=1.,view_location=(0,0,0)),clip_start=.1,clip_end=100)
        self.area = types.SimpleNamespace(type='VIEW_3D',width=900,height=700,regions=[types.SimpleNamespace(type='WINDOW')],spaces=types.SimpleNamespace(active=space),header_text_set=self.headers.append,tag_redraw=lambda:None)
        self.window = types.SimpleNamespace(screen=types.SimpleNamespace(areas=[self.area]),scene=self.data.scenes.new('Scene'))
        card = types.SimpleNamespace(type='HIP',name='Radeon RX 7800 XT',use=False)
        class Cycles:
            devices = [card,types.SimpleNamespace(type='CPU',name='CPU',use=True)]
            kind = 'NONE'
            compute_device_type = property(lambda s:s.kind,lambda s,v:s.choose(v))
            def choose(s,v):
                if v in ('OPTIX','CUDA'):
                    raise TypeError('enum')
                s.kind = v
            refresh_devices = get_devices = lambda s:None
        self.cycles = Cycles()
        bpy = self
        class Context:
            mode,view_layer = 'OBJECT',types.SimpleNamespace(update=lambda:None)
            window_manager = types.SimpleNamespace(windows=[self.window])
            preferences = types.SimpleNamespace(addons={'cycles':types.SimpleNamespace(preferences=self.cycles)})
            scene = property(lambda s:bpy.window.scene)
            collection = property(lambda s:bpy.window.scene.collection)
            temp_override = lambda s,**k:contextlib.nullcontext()
        self.context = Context()
        hold = types.SimpleNamespace(render_complete=[],render_cancel=[])
        self.app = types.SimpleNamespace(version=(5,2,0),handlers=hold,timers=MagicMock())
        def write(filepath,**k):
            Path(filepath).write_bytes(b'x')
        gltf = Mock(side_effect=write)
        gltf.get_rna_type.return_value.properties = [types.SimpleNamespace(identifier='filepath')]
        self.ops = types.SimpleNamespace(ed=Mock(),wm=types.SimpleNamespace(save_as_mainfile=write),export_scene=types.SimpleNamespace(gltf=gltf),render=types.SimpleNamespace(render=lambda *a,**k:[f() for f in list(hold.render_complete)]))
        self.types = types.SimpleNamespace(AddonPreferences=object,Operator=object,Panel=object)
        self.props,self.utils,self.path = MagicMock(),MagicMock(),MagicMock()

class Guard(unittest.TestCase):
    def test_good_programs(self):
        for text in B.EXAMPLES.values():
            self.assertEqual(blender_side.check(B.program(text)),'')
        for code in ('import bpy\nimport math\nbpy.ops.mesh.primitive_cube_add(size=2)\no=bpy.context.object\nm=o.modifiers.new("S","SUBSURF")\nm.levels=2',
                     'bm=bmesh.new()\nbmesh.ops.create_cube(bm,size=1)\nme=bpy.data.meshes.new("a")\nbm.to_mesh(me)\nbm.free()','from math import sin\nx=[sin(i) for i in range(9)]\njk.box(1,1,1)'):
            self.assertEqual(blender_side.check(code),'',code)
            self.assertEqual(blender_side.check(code,True),'',code)

    def test_everything_else(self):
        for code in ('import os','import subprocess','from os import system','import bpy as b','import bpy.app','import urllib.request','open("x")','exec("1")','eval("1")','__import__("os")','getattr(bpy,"app")',
                     'bpy.ops.wm.save_as_mainfile(filepath="x")','o=bpy.ops\no.wm.quit_blender()','bpy.app.timers','bpy.data.texts.new("x")','bpy.data.libraries.load("x")','bpy.data.images.load("x")','bpy.ops.export_scene.gltf()',
                     'bpy.context.preferences','().__class__.__bases__','(lambda:0).__globals__','bpy.utils.register_class(int)','bpy.ops.script.python_file_run()','bpy.ops.object.bake(filepath="x")',
                     'x.driver_add("location")','x.driver.expression="1"','while True: pass','breakpoint()','x=open','bpy.ops.text.run_script()','import socket','import ctypes','from . import a','def f(:'):
            self.assertTrue(blender_side.check(code),code)
        self.assertEqual(blender_side.check('bpy.ops.object.delete()'),'')
        self.assertTrue(blender_side.check('bpy.ops.object.delete()',True))
        self.assertTrue(blender_side.check('bpy.data.objects.remove(o)',True))

    def test_steps(self):
        code = "a=1\n# Step 1: body\nb=2\nfor i in range(2):\n    c=i\n# step 2 - wheels\n    d=i\n#Step 3: roof\ne=5"
        self.assertEqual(blender_side.stages(code),[('body',code[:code.index('#Step 3')]),('roof','#Step 3: roof\ne=5')])
        self.assertEqual([n for n,_ in blender_side.stages(code,True)],['body'])
        self.assertEqual(blender_side.stages(code[:code.index('e=5')],True),[])
        self.assertEqual(blender_side.stages('x=1'),[('Model','x=1')])
        self.assertEqual(blender_side.stages('x=1',True),[])
        self.assertEqual(blender_side.pieces('a=1\nfor i in x:\n    b=i\nc=3'),['a=1','for i in x:\n    b=i','c=3'])
        for text in B.EXAMPLES.values():
            self.assertGreater(len(blender_side.stages(B.program(text))),1)

    def test_inside_blender_the_builtins_are_short_too(self):
        with patch.dict(sys.modules,{'bmesh':MagicMock(),'mathutils':MagicMock()}):
            with self.assertRaises(PermissionError):
                blender_side.execute(MagicMock(),'import os')
        safe = blender_side.safe_builtins()
        self.assertFalse({'open','eval','exec','getattr'}&set(safe))
        with self.assertRaises(ImportError):
            safe['__import__']('os')

class Shapes(unittest.TestCase):
    """The shapes need no Blender. Each is closed, so it can be printed."""
    def closed(self,shape,name=''):
        points,faces = shape
        ids = {}
        k = [ids.setdefault(tuple(round(q,3) for q in p),len(ids)) for p in points]
        edges = Counter()
        for f in faces:
            f = [k[i] for i in f]
            f = [a for i,a in enumerate(f) if a!=f[i-1]]
            for i,a in enumerate(f if len(set(f))>2 else ()):
                b = f[(i+1)%len(f)]
                edges[min(a,b),max(a,b)] += 1 if a<b else -1
        self.assertFalse([e for e,n in edges.items() if n],name)
        self.assertGreater(blender_side.volume(points,faces),0,name)

    def test_parts(self):
        s = blender_side
        for name,shape in dict(block=s.block(4,5,6),egg=s.egg(3,4,5),tube=s.tube([(0,0,0),(0,5,9),(4,5,12)],[2,3,.5]),turned=s.turned([[0,0],[9,0],[9,4],[3,8],[0,8]]),
                               plate=s.prism_shape(s.rounded_outline(20,10,3),4),curved=s.prism_shape(s.spline_outline([[0,0],[10,1],[8,9],[1,7]]),3)).items():
            self.closed(shape,name)
        self.assertAlmostEqual(s.volume(*s.block(4,5,6)),120,3)

    def test_every_car(self):
        for style in blender_side.CARS:
            o = dict(style=style,wing='high',stripes='#ffffff',scoop=True,exhausts=4,lights='double')
            parts = blender_side.car_parts(o)
            self.assertGreater(len(parts),60)
            for name,shape,color in parts:
                self.closed(shape,style+' '+name)
                self.assertIn(color,blender_side.car_colors(o))
            ys = [p[1] for _,(points,_f),_c in parts for p in points]
            self.assertLess(abs(max(ys)-min(ys)-blender_side.CARS[style].get('L',190)),14)

    def test_strange_car_options_do_no_harm(self):
        for o in ({},dict(style='spaceship',width='wide',wing='huge',exhausts=99,lights=None),dict(length=90,height=20,round=0)):
            self.assertGreater(len(blender_side.car_parts(o)),40)

    def test_the_toolbox_runs_every_example(self):
        """With a stand-in for bpy: this finds typing mistakes in the toolbox, not differences between versions of Blender."""
        for text in [*B.EXAMPLES.values(),"```python\na=jk.box(9,9,9)\nb=jk.cylinder(2,20)\na=jk.cut(a,b)\njk.mirror(jk.subsurf(jk.solidify(jk.prism([[0,0],[5,0],[5,5]],2,curved=True))))\njk.array(jk.torus(5,1),3,(9,0,0))\njk.wheel(9,5,(0,0,9))\njk.move(a,(1,2,3),(0,0,9),2)\n```"]:
            bpy = MagicMock()
            with patch.dict(sys.modules,{'bmesh':MagicMock(),'mathutils':MagicMock(),'bpy':bpy}):
                blender_side.execute(bpy,B.program(text))
            made = [c.args for c in bpy.data.meshes.new.return_value.from_pydata.call_args_list]
            self.assertGreater(len(made),5)
            for points,_,faces in made:
                self.assertTrue(all(0<=i<len(points) for f in faces for i in f))

    def test_a_mistake_names_the_line_of_the_program(self):
        with patch.dict(sys.modules,{'bmesh':MagicMock(),'mathutils':MagicMock()}):
            try:
                blender_side.execute(MagicMock(),'x=1\njk.boks(1)')
            except AttributeError as exc:
                self.assertIn('(line 2)',blender_side.mistake(exc))

    def test_the_stl_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'a.stl'
            blender_side.stl(str(p),[((0,0,0),(1,0,0),(0,1,0))])
            data = p.read_bytes()
        self.assertEqual((len(data),struct.unpack('<I',data[80:84])[0]),(134,1))
        self.assertEqual(struct.unpack('<3f',data[84:96]),(0,0,1))

if __name__=='__main__':
    unittest.main()
