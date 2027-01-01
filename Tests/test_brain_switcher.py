"""The brains by name: the list, switching with a default that stays, the way back, and the download. Ollama is a stand-in on another port."""
import asyncio
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock,patch
from aiohttp import web
import agent,armory,brains,eyes,registry,routing,team
from config import MODEL,VISION
registry.discover()
plugin = sys.modules['jarvis_plugin_brain_switcher']
use = lambda name,**kw:registry.execute(dict(name=name,arguments=kw),AsyncMock(return_value=False),AsyncMock())
ALL = [MODEL,'devstral:24b','llama3.1:8b','qwen2.5:14b','qwen2.5-coder:14b',VISION,'nomic-embed-text:latest','mistral:latest']
DOLPHIN = 'ikiru/Dolphin-Mistral-24B-Venice-Edition:latest'
SECRET = 'SOME_API_KEY=a\\1b=c'

class Sentences(unittest.TestCase):
    def test_list(self):
        for s in ('Maya, list my brains','list my brains.','show me all your available brains','what brains do I have','which brains are installed','list available brains','list all installed models','Hey Maya, list my brians','which ollama models do I have on this PC'):
            self.assertEqual(agent.direct(s),('list_available_brains',{}),s)
        self.assertEqual(agent.direct('what brain are you using'),('which_brain',{}))

    def test_switch(self):
        for s,name in (('Maya, switch brain to dolphin-mistral:24b','dolphin-mistral:24b'),('switch brain to Dolphin Mistral 24B.','Dolphin Mistral 24B'),('switch your brain to fast','fast'),('switch brain back to qwen3:8b','qwen3:8b'),
                       ('use qwen2.5:14b','qwen2.5:14b'),('switch my brain to devstral colon 24b','devstral:24b')):
            self.assertEqual(agent.direct(s),('switch_brain',dict(model_name=name)),s)
        for s in ('switch brain to devstral:24b and save as default','switch brain to devstral:24b and make it my default','switch brain to devstral:24b as default','switch brain to devstral:24b permanently','set my default brain to devstral:24b','make devstral:24b my default brain'):
            self.assertEqual(agent.direct(s),('switch_brain',dict(model_name='devstral:24b',save_as_default=True)),s)

    def test_reset(self):
        for s in ('Maya, reset my brain','reset brain','reset default brain','reset to the default brain','go back to your default brain','switch brain to default','switch your brain back to default','reset your brain to default'):
            self.assertEqual(agent.direct(s),('reset_default_brain',{}),s)

    def test_nothing_else_changes(self):
        for s in ('reset the model','list my models','show me the 3D model','what brands are available','change your mind','switch to the next song','stop the download','make the model red','use my brain','set the volume to 30 percent','switch to local mode','go back','list my notes',
                  'set the theme to forest','what models of phone are there','make firefox my default browser','train my brain','what does the brain do'):
            found = agent.direct(s)
            self.assertNotIn((found or ('',))[0],('switch_brain',*plugin.NEW),s)
            if s not in ('stop the download','switch to local mode'):
                with patch.object(plugin,'parse',lambda text:None):
                    self.assertEqual(agent.direct(s),found,s)

    def test_registered_once(self):
        self.assertEqual(list(registry.tools['switch_brain'][0]['function']['parameters']['properties']),['model_name','save_as_default'])
        self.assertIn('which_brain',registry.tools)
        for name in ('switch_brain',*plugin.NEW):
            self.assertTrue(name in armory.INSIDE and name in team.HIDDEN,name)

    def test_guesses(self):
        self.assertEqual(plugin.guesses('Dolphin Mistral 24 B'),['dolphin-mistral:24b','dolphinmistral:24b'])
        self.assertIn('llama3.2:3b',plugin.guesses('llama 3.2 3b'))
        self.assertEqual(plugin.guesses(DOLPHIN.removesuffix(':latest')),[DOLPHIN])
        self.assertEqual(plugin.guesses('hf.co/a/b:Q4_K_M'),['hf.co/a/b:Q4_K_M'])
        for bad in ('http://x/y:1','../../x:1','a/b/c/d:1','x:1?y=2'):
            self.assertFalse(any('?' in n or '..' in n or '//' in n for n in plugin.guesses(bad)),bad)

class Case(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree,self.temp,True)
        self.env = self.temp/'.env'
        self.env.write_bytes(f'MODEL={MODEL}\r\nDEFAULT_BRAIN=standard\r\n{SECRET}\r\nOLLAMA_MODEL=devstral:24b\r\n'.encode())
        self.seen,self.names,self.loaded,self.stuck,self.pull,self.refuse = [],list(ALL),[MODEL],False,'good',False
        app = web.Application()
        async def tags(r):
            return web.json_response(dict(models=[dict(name=n,size=14.3e9 if n in ('devstral:24b',DOLPHIN) else 5.2e9) for n in self.names]))
        async def ps(r):
            return web.json_response(dict(models=[dict(name=n) for n in self.loaded]))
        async def generate(r):
            d = await r.json()
            if d['keep_alive']==0:
                self.seen.append(('out',d['model']))
                if not self.stuck:
                    self.loaded = [n for n in self.loaded if n!=d['model']]
            else:
                self.seen.append(('in',d['model'],list(self.loaded),d['options']['num_ctx'],*([d['options']['num_gpu']] if 'num_gpu' in d['options'] else [])))
                if self.refuse and 'num_gpu' in d['options']:
                    return web.json_response(dict(error='llama runner process has terminated'),status=500)
                self.loaded.append(d['model'])
            return web.json_response({})
        async def pull(r):
            d = await r.json()
            self.seen.append(('pull',d['model']))
            out = web.StreamResponse()
            await out.prepare(r)
            for row in (dict(status='pulling',total=13e9,completed=6.5e9),dict(error='pull model manifest: file does not exist') if self.pull=='bad' else dict(status='verifying')):
                await out.write(json.dumps(row).encode()+b'\n')
            while self.pull=='slow':
                await asyncio.sleep(.02)
            if self.pull=='good':
                self.names.append(d['model'])
                await out.write(b'{"status":"success"}\n')
            return out
        app.add_routes([web.get('/api/tags',tags),web.get('/api/ps',ps),web.post('/api/generate',generate),web.post('/api/pull',pull)])
        runner = web.AppRunner(app,shutdown_timeout=.1)
        await runner.setup()
        site = web.TCPSite(runner,'127.0.0.1',0)
        await site.start()
        self.addAsyncCleanup(runner.cleanup)
        url = f'http://127.0.0.1:{site._server.sockets[0].getsockname()[1]}'
        self.library = AsyncMock(return_value=0)
        values = self.values = dict(OLLAMA_FAST_MODEL='llama3.1:8b',OLLAMA_HEAVY_MODEL='devstral:24b',DEFAULT_BRAIN='standard')
        for p in (patch.object(plugin.places,'CONFIG',self.temp),patch.multiple(brains,URL=url,active=('standard',MODEL),_before=None,_job=None,tell=None,env=lambda k,d='':values.get(k,d)),patch.multiple(plugin,URL=url,BASE=self.temp,pulling=None,library=self.library,space=lambda:500e9,sizes={},unfit=set(),env=lambda k,d='':self.values.get(k,d)),
                  patch.multiple(team,gaming=False,game=None),patch.object(brains.activity,'event'),patch.object(eyes,'pending',None),patch.dict(os.environ)):
            p.start()
            self.addCleanup(p.stop)
    async def loadeds(self):
        await brains._job

class Switching(Case):
    async def test_list(self):
        text = await use('list_available_brains')
        self.assertTrue(text.startswith(f'You have 8 models. Active now: {MODEL}, my standard brain.'),text)
        self.assertIn('devstral:24b (heavy)',text)
        self.assertIn('nomic-embed-text (search)',text)
        self.assertEqual((text.count(MODEL+','),self.seen),(1,[]))

    async def test_switch_unloads_before_it_loads(self):
        before = self.env.read_bytes()
        text = await use('switch_brain',model_name='qwen2.5-coder:14b')
        self.assertTrue(text.startswith(f'Switched active brain to qwen2.5-coder:14b. {MODEL} is out of the graphics memory.'),text)
        await self.loadeds()
        self.assertEqual(self.seen,[('out',MODEL),('in','qwen2.5-coder:14b',[],12288)])
        self.assertEqual((brains.model(),self.loaded,self.env.read_bytes()),('qwen2.5-coder:14b',['qwen2.5-coder:14b'],before))
        self.assertEqual(brains.fit(dict(model=MODEL,messages=[]))['model'],'qwen2.5-coder:14b')       # the next question goes there
        self.assertIn('already',await use('switch_brain',model_name='qwen2.5-coder:14b'))

    async def test_reset(self):
        await use('switch_brain',model_name='mistral')
        await self.loadeds()
        self.seen.clear()
        self.assertIn(f'Switched active brain to {MODEL}. mistral is out',await use('reset_default_brain'))
        await self.loadeds()
        self.assertEqual((self.seen,brains.active),([('out','mistral:latest'),('in',MODEL,[],12288)],('standard',MODEL)))
        self.assertIn('already',await use('reset_default_brain'))

    async def test_dolphin_and_devstral_by_name(self):
        self.names.append(DOLPHIN)
        for said in ('dolphin-mistral:24b','Dolphin Mistral 24 B','dolphin','Dolphin Mistral'):
            self.assertIn('Switched active brain to '+DOLPHIN.removesuffix(':latest'),await use('switch_brain',model_name=said),said)
            self.assertEqual(brains.model(),DOLPHIN)
            await use('reset_default_brain')
        for said in ('devstral','devstral:24b','Devstral 24B','heavy'):
            await use('switch_brain',model_name=said)
            self.assertEqual(brains.active,('heavy','devstral:24b'),said)
            await use('reset_default_brain')

    async def test_save(self):
        text = await use('switch_brain',model_name='qwen2.5-coder:14b',save_as_default=True)
        self.assertIn('I start with it from now on',text)
        self.assertEqual(self.env.read_bytes(),f'MODEL={MODEL}\r\nDEFAULT_BRAIN=qwen2.5-coder:14b\r\n{SECRET}\r\nOLLAMA_MODEL=qwen2.5-coder:14b\r\n'.encode())
        self.assertEqual((os.environ['OLLAMA_MODEL'],os.environ['DEFAULT_BRAIN'],os.listdir(self.temp)),('qwen2.5-coder:14b','qwen2.5-coder:14b',['.env']))
        brains.active = 'standard',MODEL                       # a new start really takes it
        with patch.object(brains,'env',lambda k,d='':os.environ.get(k,d)):
            await brains.begin()
        self.assertEqual(brains.model(),'qwen2.5-coder:14b')
        await use('switch_brain',model_name='devstral:24b',save_as_default=True)
        self.assertIn(b'DEFAULT_BRAIN=heavy\r\n',self.env.read_bytes())

    async def test_env_refused(self):
        with patch.object(Path,'replace',side_effect=PermissionError):
            text = await use('switch_brain',model_name='devstral:24b',save_as_default=True)
        self.assertIn('only for now',text)
        self.assertEqual((brains.model(),os.listdir(self.temp)),('devstral:24b',['.env']))

    async def test_old_model_is_busy(self):
        self.stuck = True
        real = plugin.unloaded
        with patch.object(plugin,'unloaded',lambda name:real(name,.5)):
            self.assertIn('still finishing something',await use('switch_brain',model_name='devstral:24b'))

    async def test_game(self):
        with patch.object(team,'gaming',True):
            self.assertIn('a game is running',await use('switch_brain',model_name='devstral:24b'))
            await self.loadeds()
        self.assertEqual(self.seen,[('out',MODEL)])

    async def test_offline(self):
        with patch.multiple(brains,URL='http://127.0.0.1:9'):
            self.assertIn('does not answer',await use('list_available_brains'))
            self.assertIn('does not answer',await use('switch_brain',model_name='devstral:24b'))
        self.assertEqual(brains.active,('standard',MODEL))

QUESTION = dict(model=MODEL,messages=[dict(role='user',content='hi')],options=dict(num_ctx=12288,temperature=.25),keep_alive='30m')
class Big(Case):
    """A 24B model gets a fixed number of layers on the card. Everything else goes out exactly as before."""
    async def ask(self,fails=lambda now:None):
        sent = []
        async def native(now):
            sent.append(now)
            if why := fails(now):
                raise RuntimeError(why)
            yield dict(content='Good day.')
        return ''.join([p['content'] async for p in brains.think(QUESTION,native)]),[(s['model'],s['options']) for s in sent]

    async def test_same_number_when_it_loads_and_when_it_answers(self):
        await use('switch_brain',model_name='heavy')
        await self.loadeds()
        self.assertEqual(self.seen,[('out',MODEL),('in','devstral:24b',[],12288,26)])
        self.assertEqual(await self.ask(),('Good day.',[('devstral:24b',dict(num_ctx=12288,temperature=.25,num_gpu=26))]))
        self.assertNotIn('num_gpu',QUESTION['options'])

    async def test_the_everyday_brain_stays_as_it_is(self):
        await use('list_available_brains')                      # the sizes are known now
        self.assertEqual(brains.fit(QUESTION),plugin._fit(QUESTION))
        self.assertEqual((await self.ask())[1],[(MODEL,QUESTION['options'])])
        other = dict(QUESTION,model='devstral:24b')               # the builder of 3D models has its own way
        self.assertIs(brains.fit(other),other)
        await use('switch_brain',model_name='heavy');await self.loadeds();self.seen.clear()
        await use('reset_default_brain');await self.loadeds()
        self.assertEqual(self.seen,[('out','devstral:24b'),('in',MODEL,[],12288)])

    async def test_off_and_another_number(self):
        for text,want in (('0',()),('off',()),('30',(30,)),('',(26,))):
            self.values['BIG_BRAIN_LAYERS'] = text
            brains.active = 'standard',MODEL
            self.seen.clear();self.loaded = [MODEL]
            await use('switch_brain',model_name='heavy');await self.loadeds()
            self.assertEqual(self.seen[-1],('in','devstral:24b',[],12288,*want),text)
            self.assertEqual((await self.ask())[1][0][1].get('num_gpu'),want[0] if want else None,text)

    async def test_beast_mode_when_the_number_does_not_suit(self):
        self.refuse = True
        modes = sys.modules['jarvis_plugin_noctilux_modes']
        modes.before.clear()
        self.assertIn('Beast Mode',await use('noctilux_mode',mode='beast',on=True))
        await self.loadeds()
        self.assertEqual(self.seen,[('out',MODEL),('in','devstral:24b',[],12288,26),('in','devstral:24b',[],12288)])
        self.assertEqual((await self.ask())[1],[('devstral:24b',QUESTION['options'])])
        await use('noctilux_mode',mode='beast',on=False);await self.loadeds()
        self.assertEqual(brains.active,('standard',MODEL))

    async def test_a_question_goes_again_without_it(self):
        await use('switch_brain',model_name='heavy');await self.loadeds()
        fails = lambda now:'model requires more system memory' if 'num_gpu' in now['options'] else None
        text,sent = await self.ask(fails)
        self.assertEqual((text,[o.get('num_gpu') for _,o in sent]),('Good day.',[26,None]))
        self.assertEqual([o.get('num_gpu') for _,o in (await self.ask(fails))[1]],[None])      # and he remembers it
        with self.assertRaises(RuntimeError):
            await self.ask(lambda now:'broken')

class Missing(Case):
    async def test_not_in_the_library(self):
        text = await use('switch_brain',model_name='dolphin-mistral:24b',save_as_default=True)
        self.assertIn("Ollama's library has no model with that name",text)
        self.assertIn(f'I stay on {MODEL}',text)
        self.library.return_value = None
        self.assertIn('could not reach',await use('switch_brain',model_name='dolphin-mistral:24b'))
        self.assertEqual((brains.model(),eyes.pending,self.seen),(MODEL,None,[]))
        self.assertIn(b'DEFAULT_BRAIN=standard',self.env.read_bytes())

    async def test_other_words_stay_here(self):
        self.assertIn('no brain called',await use('switch_brain',model_name='my sister Anna'))
        self.assertIn('is for search',await use('switch_brain',model_name='nomic-embed-text'))
        self.assertIn('Which one',await use('switch_brain',model_name='qwen 2.5'))
        self.library.assert_not_awaited()

    async def test_yes_downloads(self):
        self.library.return_value = 13.1e9
        text = await use('switch_brain',model_name='dolphin-mistral:24b')
        self.assertIn('Shall I download it? It is 13.1 GB.',text)
        self.assertEqual(self.seen,[])                          # nothing before the yes
        here = AsyncMock()
        said = []
        async def say(text,private=False): said.append(text)
        with patch.object(sys.modules['__main__'],'present',here,create=True):
            self.assertTrue(await eyes.hear('yes',AsyncMock(),say,AsyncMock(),{}))
            self.assertIn('I am downloading dolphin-mistral:24b',said[0])
            await plugin.pulling['task']
        self.assertIn('switch brain to dolphin-mistral:24b',here.announce.await_args.args[0])
        self.assertIn('Switched active brain to dolphin-mistral:24b',await use('switch_brain',model_name='Dolphin Mistral 24B'))

    async def test_no(self):
        self.library.return_value = 13.1e9
        await use('switch_brain',model_name='dolphin-mistral:24b')
        await eyes.hear('no',AsyncMock(),AsyncMock(),AsyncMock(),{})
        self.assertEqual((self.seen,plugin.pulling),([],None))

    async def test_stop_and_failure(self):
        self.pull = 'slow'
        plugin.start('dolphin-mistral:24b')
        for _ in range(100):
            await asyncio.sleep(.02)
            if plugin.pulling['percent']: break
        self.assertIn('50 percent',await use('switch_brain',model_name='gemma:7b'))
        self.assertEqual(agent.direct('stop the download'),('stop_brain_download',{}))
        self.assertIn('I stopped',await use('stop_brain_download'))
        await asyncio.wait({plugin.pulling['task']})
        self.assertIn('No brain',await use('stop_brain_download'))
        self.pull = 'bad'
        here = AsyncMock()
        with patch.object(sys.modules['__main__'],'present',here,create=True):
            plugin.start('dolphin-mistral:24b')
            await plugin.pulling['task']
        self.assertIn('did not work: pull model manifest',here.announce.await_args.args[0])

    async def test_no_room(self):
        self.library.return_value = 13.1e9
        with patch.object(plugin,'space',lambda:9e9):
            self.assertIn('only 9 GB free',await use('switch_brain',model_name='dolphin-mistral:24b'))
        self.assertIsNone(eyes.pending)

if __name__=='__main__':
    unittest.main()
