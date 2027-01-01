"""Gemma 4 as a brain that can be switched on: the words, the way back, one brain at a time, and what happens when it is missing or does
not start. Ollama is a stand-in on another port."""
import asyncio
import inspect
import re
import sys
from unittest.mock import AsyncMock,patch
import agent,brains,godseye,hearing,language,learned,mind,registry,routing,stage,team
import test_brain_switcher
from test_brain_switcher import Case,QUESTION,plugin,use
from config import MODEL,PLUGINS
GEMMA = brains.GEMMA
ON = ('switch_brain',dict(model_name='gemma'))

class Words(test_brain_switcher.unittest.TestCase):
    def test_on(self):
        for s,name in (('switch to Gemma','gemma'),('Maya, switch to gemma.','gemma'),('use the Gemma brain','gemma'),('use Gemma','gemma'),('switch brain to Gemma','gemma'),('switch your brain to gemma 4','gemma 4'),
                       ('switch to the Gemma brain','gemma'),('change to Gemma four','gemma four'),('activate Gemma','gemma'),('Hey Maya, switch to Jemma','jemma'),('load the gemma model','gemma')):
            tool,args = agent.direct(s) or ('',{})
            self.assertEqual((tool,args.get('model_name','').lower(),args.get('save_as_default')),('switch_brain',name,None),s)
            self.assertEqual(brains.SAID[name],'gemma')
        self.assertTrue(agent.direct('switch to Gemma and make it my default')[1]['save_as_default'])

    def test_back(self):
        for s in ('Reset my brain','Maya, reset my brain.','go back to your default brain'):
            self.assertEqual(agent.direct(s),('reset_default_brain',{}),s)
        self.assertEqual(agent.direct('switch to your normal brain'),('switch_brain',dict(model_name='normal')))

    def test_not(self):
        for s in ('what is Gemma','what is gemma 4','tell me about gemma rays','switch to gamma','use gamma','gamma','Gemma','go to Gemma','call Gemma','say hi to Gemma','is Gemma faster than you','switch to Gemma Collins on YouTube','use Gemma as the name of the cat',
                  'write to Gemma that I am late','my brain hurts','use your brain','what does the brain do','I have brain fog today','switch to the next song','switch to Firefox','load the game','Gemma is my cousin','who is Gemma','open Gemma','do not switch to Gemma','should I switch to Gemma','can the brain feel pain'):
            self.assertNotIn((agent.direct(s) or ('',))[0],('switch_brain',*plugin.NEW),s)

    def test_nobody_takes_the_sentence_before(self):
        """The parts that hear a sentence before the brain switcher does, in the order of agent._hear."""
        for s in ('switch to Gemma','use the Gemma brain','switch to gemma','Reset my brain'):
            plain = agent.tidy(s)
            for look in (learned.workflow,learned.first,godseye.parse,language.parse,*(m.parse for n in ('video_coach','maya_vtuber','maya_trainer','maya_games_and_highlights') if (m := sys.modules.get('jarvis_plugin_'+n)))):
                self.assertFalse(look(plain),(s,look.__module__))
            self.assertFalse(hearing.urgent(s),s)

    def test_said(self):
        self.assertEqual((brains.spoken(GEMMA),plugin.short(GEMMA)),('Gemma 4','Gemma 4'))

class Gemma(Case):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.names.append(GEMMA)
        self.broken = False
        self.here = AsyncMock()
        p = patch.object(sys.modules['__main__'],'present',self.here,create=True)
        p.start();self.addCleanup(p.stop)
    async def on(self):
        text = await use('switch_brain',model_name='Gemma')
        await self.loadeds()
        return text
    async def ask(self,fails=lambda now:None):
        sent = []
        async def native(now):
            sent.append(now)
            if why := fails(now):
                raise RuntimeError(why)
            yield dict(content='Good day.')
        return ''.join([p['content'] async for p in brains.think(QUESTION,native)]),sent

    async def test_one_brain_at_a_time(self):
        text = await self.on()
        self.assertTrue(text.startswith(f'Switched active brain to Gemma 4. {MODEL} is out of the graphics memory.'),text)
        self.assertEqual(self.seen,[('out',MODEL),('in',GEMMA,[],12288)])              # nothing else loaded, no fixed layers, the same context
        self.assertEqual((brains.active,self.loaded),(('gemma',GEMMA),[GEMMA]))
        self.seen.clear()
        self.assertIn(f'Switched active brain to {MODEL}. Gemma 4 is out of the graphics memory.',await use('reset_default_brain'))
        await self.loadeds()
        self.assertEqual((self.seen,brains.active,self.loaded),([('out',GEMMA),('in',MODEL,[],12288)],('standard',MODEL),[MODEL]))
        self.here.announce.assert_not_awaited()

    async def test_not_a_big_brain(self):
        plugin.sizes[GEMMA] = 7.3e9
        self.assertIsNone(plugin.layers(GEMMA))

    async def test_everything_follows(self):
        await self.on()
        now = (await self.ask())[1][0]
        self.assertEqual((now['model'],now['think'],now['options']['num_ctx'],'num_gpu' in now['options']),(GEMMA,False,12288,False))
        self.assertEqual((stage.model(),brains.daily()),((GEMMA,{}),GEMMA))
        await use('reset_default_brain');await self.loadeds()
        self.assertEqual((stage.model()[0],brains.daily()),(MODEL,MODEL))
        for other in ('heavy','mistral'):                      # for the other brains the helpers stay on the standard model, as before
            await use('switch_brain',model_name=other);await self.loadeds()
            self.assertEqual(brains.daily(),MODEL)

    async def test_no_helper_names_the_standard_model(self):
        for name in ('github_release','maya_trainer','self_debugger','smart_clipboard','stream_suite'):
            self.assertFalse(re.search(r'"model": *MODEL\b',(PLUGINS/(name+'.py')).read_text('utf-8-sig')),name)

    async def test_missing(self):
        self.names.remove(GEMMA)
        text = await use('switch_brain',model_name='gemma')
        self.assertIn('Gemma 4, is not on this PC yet.',text)
        self.assertIn('I stay on standard.',text)
        self.assertEqual((brains.active,self.seen,self.loaded),(('standard',MODEL),[],[MODEL]))
        self.library.assert_not_awaited()

    async def test_does_not_start(self):
        self.values['BIG_BRAIN_LAYERS'] = '0'
        real = plugin.aiohttp.ClientSession.post
        def post(client,url,**kw):
            if kw.get('json',{}).get('model')==GEMMA and kw['json'].get('keep_alive'):
                url = url.replace('/api/generate','/api/nothing')           # the stand-in answers 404
            return real(client,url,**kw)
        with patch.object(plugin.aiohttp.ClientSession,'post',post):
            await self.on()
        await asyncio.sleep(.05)
        self.assertEqual(brains.active,('standard',MODEL))
        self.assertIn(f'Gemma 4 did not start, so I am back on {MODEL}.',self.here.announce.await_args.args[0])
        self.assertEqual((await self.ask())[1][0]['model'],MODEL)

    async def test_fails_later(self):
        await self.on()
        text,sent = await self.ask(lambda now:'llama runner process has terminated' if now['model']==GEMMA else None)
        await asyncio.sleep(.05)
        self.assertEqual((text,[s['model'] for s in sent],brains.active),('Good day.',[GEMMA,MODEL],('standard',MODEL)))
        self.here.announce.assert_awaited_once()
        with self.assertRaises(RuntimeError):                   # any other fault is reported as before
            await self.on();await self.ask(lambda now:'broken')
        self.assertEqual(brains.active[0],'gemma')

    async def test_stays_after_a_restart_only_when_asked(self):
        before = self.env.read_bytes()
        await self.on()
        self.assertEqual(self.env.read_bytes(),before)
        self.assertIn('I start with it from now on',await use('switch_brain',model_name='gemma',save_as_default=True))
        self.assertIn(b'DEFAULT_BRAIN=gemma\r\n',self.env.read_bytes())
        brains.active = 'standard',MODEL
        self.values['DEFAULT_BRAIN'] = 'gemma'
        await brains.begin()
        self.assertEqual(brains.active,('gemma',GEMMA))
        self.names.remove(GEMMA);brains.active = 'standard',MODEL
        await brains.begin()
        self.assertEqual(brains.active,('standard',MODEL))

    async def test_game_and_beast_mode(self):
        await self.on()
        with patch.object(team,'gaming',True):
            self.assertEqual(await brains.for_game(True),'fast')
            game = sys.modules['jarvis_plugin_gaming_mode']
            with patch.object(game,'URL',brains.URL):
                self.seen.clear();await game.unload()
            self.assertEqual((self.seen,self.loaded),([('out',GEMMA)],[]))
        self.assertEqual((await brains.for_game(False),brains.active),('gemma',('gemma',GEMMA)))
        modes = sys.modules['jarvis_plugin_noctilux_modes'];modes.before.clear()
        await use('noctilux_mode',mode='beast',on=True);await self.loadeds()
        self.assertEqual(brains.active[0],'heavy')
        await use('noctilux_mode',mode='beast',on=False);await self.loadeds()
        self.assertEqual(brains.active,('gemma',GEMMA))

    async def test_health_log_without_a_brain(self):
        """What hears the health log asks no model: with every way to a brain broken it still knows its sentence."""
        care = sys.modules['jarvis_plugin_seizure_tracker']
        self.assertFalse(re.search(r'\b(?:brains|agent|stage|ollama)\b',inspect.getsource(care.parse)+inspect.getsource(care.hear)+inspect.getsource(care.early),re.I))
        await self.on()
        boom = AsyncMock(side_effect=AssertionError('a brain was asked'))
        with patch.multiple(agent,chat=boom,native=boom,answer=boom),patch.multiple(brains,think=boom,switch=boom),patch.object(stage,'ask',boom):
            self.assertTrue(hearing.urgent('start the seizure timer'))
        self.assertEqual(plugin.parse('start the seizure timer'),None)

if __name__=='__main__':
    test_brain_switcher.unittest.main()
