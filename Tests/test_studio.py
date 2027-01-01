"""Simulations and 3D models from the coding model, and dragging on the screen."""
import asyncio
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock,Mock,patch
import activity,agent,brains,config,eye_commands,eyes,registry,routing,studio_setup,team
import test_eyes
from test_eyes import W,item

registry.discover()
S = sys.modules['jarvis_plugin_simulation_studio']
DESK = sys.modules['jarvis_plugin_desktop']
CODE = S.code_from(re.search(r'```js.*```',S.KIND['3d_model'],re.S)[0])

class Studio(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.opened,self.asked,self.host = [],[],Mock(emit=AsyncMock(),announce=AsyncMock())
        for p in (patch.multiple(S,FOLDER=Path(d.name)/'generated_studio',host=self.host,job=None,last=None,seen={}),patch.object(activity,'DB',Path(d.name)/'log.db'),
                  patch.object(brains,'installed',AsyncMock(return_value=['devstral:24b','qwen3:8b'])),patch('firefox.open_tab',self.opened.append),patch.multiple(team,game=None,gaming=False)):
            p.start()
            self.addCleanup(p.stop)

    async def make(self,tool,answers,page=lambda n:'',**args):
        """The answers of the model, one by one. page(n) is what the open page reports about version n."""
        answers = list(answers)
        async def ask(messages,on_text=None):
            self.asked.append(messages)
            return answers.pop(0)
        turns = []
        async def checked(kind,seconds=0):
            turns.append(kind)
            return page(len(turns))
        with patch.object(S,'ask',ask),patch.object(S,'checked',checked):
            said = await registry.execute(dict(name=tool,arguments=args),AsyncMock(return_value=False),AsyncMock())
            if S.job:
                await S.job['task']
        self.assertEqual(answers,[],'unused answers')
        return said,self.host.announce.await_args.args[0] if self.host.announce.await_args else ''

    async def test_build_opens_a_whole_page(self):
        said,done = await self.make('build_simulation_or_3d',['Here it is:\n```js\nimport * as THREE from "three"\n'+CODE+'\n```\nEnjoy!'],kind='3d_model',description='a hinged box')
        self.assertIn('I am building the 3D model',said)
        self.assertEqual(done,'Your 3D model is ready in Firefox.')
        self.assertEqual(self.opened,[config.ORIGIN+'/studio/jarvis_3d_bench.html'])
        html = (S.FOLDER/'jarvis_3d_bench.html').read_text('utf-8')
        for part in ('<!doctype html>','#0d1117','OrbitControls','https://unpkg.com/three@','type="importmap"','<title>Hinged box</title>','MeshPhysicalMaterial'):
            self.assertIn(part,html)
        self.assertNotRegex(html,'%[A-Z]+%')
        self.assertEqual(S.code_in(html),CODE)
        self.assertNotIn('import * as THREE from "three"',S.code_in(html))
        self.assertIn('a hinged box',self.asked[0][1]['content'])

    async def test_change_undo_and_same_tab(self):
        await self.make('build_simulation_or_3d',['```js\n'+CODE+'\n```'],kind='3d_model',description='a box')
        html = S.path('3d_model').read_text('utf-8')
        self.assertIn('studioVersion',S.beat(S.key_in(html),dict(ok='1',seen='1')))
        edit = "<<<<<<< SEARCH\n  title:'Hinged box',\n=======\n  title:'Red box',\n>>>>>>> REPLACE\n<<<<<<< SEARCH\nvalue:'#2563eb'\n=======\nvalue:'#dc2626'\n>>>>>>> REPLACE"
        said,done = await self.make('modify_simulation_or_3d',[edit],kind='3d_model',changes='make the body red')
        self.assertEqual(done,'Done, I changed the 3D model.')
        now = S.path('3d_model').read_text('utf-8')
        self.assertIn('#dc2626',now)
        self.assertNotIn('#2563eb',S.code_in(now))
        self.assertEqual(len(self.opened),1)                     # the open tab reloads itself
        self.assertIn(S.key_in(now),S.beat(S.key_in(html),{}))   # the old page hears of the new version
        self.assertFalse(S.seen['3d_model']['ok'])               # and its word does not count for the new one
        said,_ = await self.make('modify_simulation_or_3d',[],kind='3d_model',changes='undo')
        self.assertIn('version before',said)
        self.assertEqual(S.code_in(S.path('3d_model').read_text('utf-8')),CODE)
        await self.make('modify_simulation_or_3d',[],kind='3d_model',changes='undo')
        self.assertIn('#dc2626',S.path('3d_model').read_text('utf-8'))

    async def test_mistakes_are_repaired_or_put_back(self):
        fix = "<<<<<<< SEARCH\n  update(P){lidd.rotation.x\n=======\n  update(P){lid.rotation.x\n>>>>>>> REPLACE"
        bad = CODE.replace('lid.rotation.x','lidd.rotation.x')
        _,done = await self.make('build_simulation_or_3d',['```js\n'+bad+'\n```',fix],lambda n:'update: lidd is not defined' if n==1 else '',kind='3d_model',description='a box')
        self.assertIn('ready',done)
        self.assertIn('lidd is not defined',self.asked[1][1]['content'])
        self.assertEqual(S.code_in(S.path('3d_model').read_text('utf-8')),CODE)
        whole = '```js\n'+bad+'\n// again\n```'
        _,done = await self.make('modify_simulation_or_3d',[whole,'```js\n'+bad+'\n// 2\n```','```js\n'+bad+'\n// 3\n```'],lambda n:'broken',kind='3d_model',changes='make it round')
        self.assertIn('put the old version back',done)
        self.assertEqual(S.code_in(S.path('3d_model').read_text('utf-8')),CODE)

    async def test_when_it_cannot(self):
        go = lambda **k:self.make('build_simulation_or_3d',[],kind='simulation',description='a pendulum',**k)
        with patch.object(brains,'installed',AsyncMock(return_value=['qwen3:8b'])):
            self.assertIn('Studio-Setup.cmd',(await go())[0])
        with patch.object(brains,'installed',AsyncMock(return_value=None)):
            self.assertIn('Ollama does not answer',(await go())[0])
        with patch.object(team,'game',('Euro Truck Simulator 2',0)):
            self.assertIn('Not while Euro Truck',(await go())[0])
        self.assertIn('no simulation yet',(await self.make('modify_simulation_or_3d',[],kind='simulation',changes='faster'))[0])
        _,done = await self.make('build_simulation_or_3d',['I cannot do that.','Still no.'],kind='simulation',description='a pendulum')
        self.assertIn('usable program',done)
        self.assertFalse(S.path('simulation').exists())

    async def test_stop(self):
        async def ask(*_):
            await asyncio.sleep(60)
        with patch.object(S,'ask',ask):
            await registry.execute(dict(name='build_simulation_or_3d',arguments=dict(kind='simulation',description='waves')),AsyncMock(),AsyncMock())
            await asyncio.sleep(0)
            self.assertIn('still working',await S.build_simulation_or_3d('simulation','more waves'))
            self.assertIn('Stopped',await S.modify_simulation_or_3d('simulation','stop building'))
        self.assertIsNone(S.job)
        self.host.announce.assert_not_awaited()

    def test_sealed(self):
        S.put('simulation',S.page('simulation',CODE+'\n// </script><script>alert(1)</script> <!--'))
        html,headers = S.served('jarvis_simulation.html')
        rules = headers['Content-Security-Policy']
        self.assertTrue(rules.startswith('sandbox allow-scripts allow-downloads;'))
        self.assertNotIn('allow-same-origin',rules)
        self.assertIn("connect-src 'none'",rules)
        self.assertNotIn('</script><script>alert(1)',html)
        self.assertIn('</script><script>alert(1)</script> <!--',S.code_in(html))
        for bad in ('../.env','.env','jarvis_simulation.previous.html','index.html',''):
            self.assertIsNone(S.served(bad))
        self.assertIsNone(S.beat('x'*24,{}))
        S.beat(S.key_in(html),dict(e='a'*5000))
        self.assertEqual(len(S.seen['simulation']['error']),600)

    def test_edits(self):
        code = 'a\n  b = 1\nc\nc'
        self.assertEqual(S.edited(code,'<<<<<<< SEARCH\nb = 1\n=======\nb = 2\n>>>>>>> REPLACE'),'a\n  b = 2\nc\nc')
        self.assertEqual(S.edited(code,'<<<<<<< SEARCH\n    b = 1\n=======\n  b = 3\n>>>>>>> REPLACE'),'a\n  b = 3\nc\nc')
        for wrong in ('<<<<<<< SEARCH\nc\n=======\nd\n>>>>>>> REPLACE','<<<<<<< SEARCH\nzzz\n=======\nd\n>>>>>>> REPLACE','nothing'):
            self.assertIsNone(S.edited(code,wrong))

    def test_sentences(self):
        for s,kind in {'Build a simulation of a double pendulum':'simulation','Hey Maya, simulate a ball rolling down a hill':'simulation','make me a physics simulation of the solar system':'simulation','create a wave tank simulation':'simulation',
                       'make a 3D model of a phone stand':'3d_model','design a folding bracket in 3D':'3d_model','build a CAD model of a gear with 20 teeth':'3d_model','can you create a 3d model of a truck':'3d_model','design a 3D printable hook':'3d_model'}.items():
            got = routing.direct(s)
            self.assertEqual((got[0],got[1]['kind']),('build_simulation_or_3d',kind),s)
        for s in ('build me a PC','open youtube','start truck simulator','play american truck simulator','make a folder called simulation','show me a picture of a truck','switch your model to fast','change your model to qwen','undo','make it red','make a note','what is a simulation','start euro truck simulator 2','design is important'):
            self.assertNotIn((routing.direct(s) or ('',))[0],('build_simulation_or_3d','modify_simulation_or_3d'),s)
        S.put('3d_model',S.page('3d_model',CODE))
        for s,x in {'change the model so that the lid is thicker':'the lid is thicker','in the 3D model, make the gear red':'make the gear red','make the lid blue on the model':'make the lid blue','undo the last change to the model':'undo','open my 3D model':'open'}.items():
            self.assertEqual(routing.direct(s),('modify_simulation_or_3d',dict(kind='3d_model',changes=x)),s)
        S.beat(S.key_in(S.path('3d_model').read_text('utf-8')),dict(ok='1',seen='1'))
        for s in ('make it red','make the lid twice as thick','add two holes in the bottom','undo'):
            self.assertEqual((routing.direct(s) or ('',))[0],'modify_simulation_or_3d',s)
        for s in ('make the volume lower','add milk to my shopping list','add a dentist appointment tomorrow at 10','turn the music down','remove the reminder','make it full screen','set a timer for 5 minutes','change your brain to fast'):
            self.assertNotEqual((routing.direct(s) or ('',))[0],'modify_simulation_or_3d',s)

    def test_the_sort_of_thing(self):
        for s,want in {'make a 3D model of a sports car':'vehicle','a motorcycle with a sidecar':'vehicle','a knight with a sword':'person','an avatar of a skater girl':'person','a yellow pok\u00e9mon':'creature','a sitting fox':'creature','a robot':'person',
                       'an iphone 17 pro':'gadget','a quad drone':'gadget','a fantasy sword':'structure','a small castle':'structure','a phone stand':'structure','a hinged box':'structure','a stand for a phone':'structure','a truck':'vehicle'}.items():
            self.assertEqual(S.family(s),want,s)
        self.assertEqual(S.family('Blorbo'),'')
        self.assertEqual(set(S.RECIPE),set(S.FAMILY))
        for sort in ('creature','person','vehicle'):
            code = S.code_from(re.search(r'```js.*```',S.RECIPE[sort],re.S)[0])
            self.assertGreater(S.parts(code),18,sort)
            self.assertEqual(S.polish('3d_model',code),code,sort)
            self.assertIn("key:'color'",code)

    async def test_the_right_example_is_shown(self):
        car = '```js\n'+S.code_from(re.search(r'```js.*```',S.VEHICLE,re.S)[0])+'\n```'
        await self.make('build_simulation_or_3d',[car],kind='3d_model',description='a racing car')
        guide = self.asked[0][0]['content']
        self.assertIn('KIT.car({style',guide)
        self.assertNotIn('Hinged box',guide)
        self.assertNotIn('Explorer figure',guide)
        self.asked.clear()
        animal = '```js\n'+S.code_from(re.search(r'```js.*```',S.CREATURE,re.S)[0])+'\n```'
        await self.make('build_simulation_or_3d',['Creature.',animal],kind='3d_model',description='Blorbo')
        self.assertEqual(len(self.asked),2)              # a name that says nothing: one short question first
        self.assertIn('Little forest creature',self.asked[1][0]['content'])

    def test_colors_and_round_things(self):
        dark = "studio({controls:[{key:'body',type:'color',value:'#000000'},{key:'trim',type:'color',value:'#0a0a0a'}],build(g){new THREE.SphereGeometry(5,8,6);new THREE.CylinderGeometry(2,2,9,12);new THREE.CylinderGeometry(2,2,9,6)}})"
        code = S.polish('3d_model',dark,'a phone')
        self.assertIn("value:'"+S.BRIGHT,code)
        self.assertIn('#0a0a0a',code)                    # only the main color, never an accent
        self.assertIn(S.CHARCOAL,S.polish('3d_model',dark,'a black phone'))
        for part in ('SphereGeometry(5,32,24)','CylinderGeometry(2,2,9,48)','CylinderGeometry(2,2,9,6)'):
            self.assertIn(part,code)
        self.assertEqual(S.polish('simulation',dark),dark)

    async def test_weapons_are_props(self):
        for s in ('a glock switch','a working gun for my printer','an AR-15 lower receiver','a silencer'):
            said,_ = await self.make('build_simulation_or_3d',[],kind='3d_model',description=s)
            self.assertIn('real firearms',said,s)
            self.assertIsNone(S.job)
        self.assertFalse(S.WORKING.search('a glowing plasma blaster') or S.WORKING.search('a viking axe') or S.WORKING.search('a wine barrel'))
        self.assertIn('solid display props',S.KIND['3d_model'])

class Setup(unittest.TestCase):
    def test_env(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d)/'.env'
            f.write_bytes(b'\xef\xbb\xbfMODEL=qwen3:8b\r\nOLLAMA_HEAVY_MODEL=qwen2.5:14b\r\nDEFAULT_BRAIN=heavy\r\nTELEGRAM_BOT_TOKEN=a\\1b\r\n')
            studio_setup.write(f)
            self.assertEqual(f.read_bytes(),b'MODEL=qwen3:8b\r\nOLLAMA_HEAVY_MODEL=devstral:24b\r\nDEFAULT_BRAIN=standard\r\nTELEGRAM_BOT_TOKEN=a\\1b\r\nSTUDIO_MODEL=devstral:24b\r\n')
            studio_setup.write(f,talk=True)
            self.assertIn(b'DEFAULT_BRAIN=heavy\r\n',f.read_bytes())
            f.unlink()
            studio_setup.write(f)
            self.assertIn(b'STUDIO_MODEL=devstral:24b',f.read_bytes())

class Drag(test_eyes.Base):
    def setUp(self):
        super().setUp()
        self.moves = []
        for p in (patch.object(eyes,'root_at',lambda x,y:next((w.hwnd for w in self.open if w.rect[0]<=x<w.rect[0]+w.rect[2] and w.rect[1]<=y<w.rect[1]+w.rect[3]),0)),patch.object(eyes,'aware',Mock()),patch.object(DESK,'drag',lambda *a:self.moves.append(a))):
            p.start()
            self.addCleanup(p.stop)
        self.open = [W(5,'Puzzle - Paint','mspaint.exe',(100,100,1000,800))]
        self.w = self.open[0]

    def test_words(self):
        for s,want in {'drag the red piece to the empty slot':dict(what='red piece',to='empty slot'),'drag the slider to the right':dict(what='slider',way='right',far=120),'slide the volume slider left a bit':dict(what='volume slider',way='left',far=40),
                       'drag the window title 200 pixels':None,'drag the knob up 200 pixels':dict(what='knob',way='up',far=200),'drag and drop the photo into the box':dict(what='photo',to='box')}.items():
            self.assertEqual(eye_commands.parse(s,'program'),('drag',want) if want else None,s)
        for s in ('next slide','start the slide show','drag race videos'):
            self.assertIsNone(eye_commands.parse(s,'program'),s)

    async def test_tool(self):
        async def run(yes,*a):
            return await registry.execute(dict(name='drag_item',arguments=dict(zip(('x1','y1','x2','y2'),a))),AsyncMock(return_value=yes),AsyncMock())
        self.assertEqual(await run(True,200,200,400,300),'Dragged.')
        self.assertEqual(self.moves,[(200,200,400,300)])
        with self.assertRaises(registry.Declined):
            await run(False,200,200,400,300)
        for a in ((200,200,5000,300),(5,5,200,200),(200,200,200,200)):
            with self.assertRaises(eyes.Problem):
                await run(True,*a)
        self.found = [item('Slide to complete the puzzle','Text')]
        with self.assertRaisesRegex(eyes.Problem,'human'):
            await run(True,200,200,400,300)
        self.found = []
        self.open = [W(7,'Nettbank - Mozilla Firefox','firefox.exe',(100,100,1000,800))]
        with self.assertRaises(eyes.Problem):
            await run(True,200,200,400,300)
        self.assertEqual(len(self.moves),1)

    async def test_by_name(self):
        self.found = [item('Red piece','Image'),item('Volume','Slider')]
        spot = lambda n,r:eyes.Spot(n,r,self.w,eyes.Shot(self.image.copy(),self.w.rect[:2],self.w))
        places = {'red piece':spot('Red piece',(200,200,40,40)),'empty slot':spot('Empty slot',(500,400,40,40)),'recycle bin':spot('Recycle bin',(600,600,40,40))}
        async def find(what,w,goal=False):
            return places.get(what),None,[]
        with patch.object(eyes,'find',find),patch.object(eyes,'still',AsyncMock()),patch.object(eyes,'preview',lambda s:''):
            self.assertIn('Shall I?',await self.say('Drag the red piece to the empty slot'))
            self.assertEqual(self.moves,[])
            self.assertIn('Dragged',await self.say('Yes'))
            self.assertEqual(self.moves,[(220,220,520,420)])
            await self.say('Drag the red piece to the right')
            await self.say('yes')
            self.assertEqual(self.moves[-1],(220,220,340,220))
            self.assertIn('yours to do',await self.say('Drag the red piece to the recycle bin'))
            self.assertIn('not green slot',await self.say('Drag the red piece to the green slot'))
        self.assertEqual(len(self.moves),2)

    def test_the_button_is_always_let_go(self):
        gui = Mock()
        gui.moveTo.side_effect = [None,None,OSError('no')]
        with patch.dict(sys.modules,pyautogui=gui),patch('time.sleep'):
            source = Path(DESK.__file__).read_text('utf-8')
            part = source[source.index('def drag('):source.index("@jarvis_tool('drag_item'")]
            space = dict(time=Mock())
            exec(part,space)
            with self.assertRaises(OSError):
                space['drag'](1,1,9,9)
        gui.mouseUp.assert_called_once()
