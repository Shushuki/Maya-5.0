"""Changing the local model: profiles, names, fallbacks, and that every tool keeps working. Ollama and LangChain are stand-ins."""
import asyncio
import json
import sys
import types
import unittest
from unittest.mock import AsyncMock,Mock,patch
import aiohttp
import agent,brains,main,registry,routing,team
import test_team
from config import MODEL,VISION

registry.discover()
ALL = [MODEL,'llama3.1:8b','qwen2.5:14b','hf.co/some/Model-GGUF:Q4_K_M',VISION]

class Base(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.shown = []
        async def tell(kind,data):
            self.shown.append((kind,dict(data)))
        self.names = list(ALL)
        self.values = dict(LLM_CLIENT='native')
        async def installed():
            return self.names
        self.swap = AsyncMock()
        for p in (patch.multiple(brains,active=('standard',MODEL),_before=None,toolless=set(),tell=tell,_job=None,_langchain=None),patch.object(brains,'installed',installed),patch.object(brains,'swap',self.swap),
                  patch.object(brains,'env',lambda k,d='':self.values.get(k,d)),patch.object(brains.activity,'event'),patch.multiple(team,gaming=False,game=None)):
            p.start()
            self.addCleanup(p.stop)

class Switching(Base):
    async def test_profiles(self):
        for said,key,model in (('fast','fast','llama3.1:8b'),('heavy','heavy','qwen2.5:14b'),('normal','standard',MODEL)):
            for sentence in (f'Maya, switch your brain to {said}',f'change your brain to {said}',f'use the {said} brain'):
                self.assertEqual(routing.direct(sentence),('switch_brain',dict(name=said)),sentence)
            self.assertIn('online',await registry.tools['switch_brain'][2](said))
            self.assertEqual(brains.active,(key,model))
            self.assertEqual(self.shown[-1],('brain',dict(profile=key,model=model,state='loading')))
            await asyncio.sleep(0)
            self.assertEqual(self.swap.await_args.args[1],model)
        self.assertIn('already',await brains.switch('standard'))

    async def test_uncensored_is_your_choice(self):
        self.assertIn('OLLAMA_UNCENSORED_MODEL',await brains.switch('uncensored'))
        self.values['OLLAMA_UNCENSORED_MODEL'] = 'hf.co/some/Model-GGUF:Q4_K_M'
        self.assertIn('My uncensored brain is online',await brains.switch('uncensored'))
        self.assertEqual(brains.model(),'hf.co/some/Model-GGUF:Q4_K_M')

    async def test_cloud_does_not_exist(self):
        self.assertIn('stays on this PC',await brains.switch('cloud'))
        self.assertEqual(brains.active,('standard',MODEL))

    async def test_names(self):
        self.names += ['mistral:latest','qwen2.5:7b','nomic-embed-text:latest']
        for said,want in (('qwen2.5:14b','qwen2.5:14b'),('Quinn 2.5 14 B','qwen2.5:14b'),('mistral','mistral:latest'),('llama 3.1','llama3.1:8b'),('qwen 2.5 7b','qwen2.5:7b'),('qwen 2.5',None),('gemma',None),('nomic embed text',None)):
            self.assertEqual(brains.nearest(said,self.names),want,said)
        self.assertEqual(routing.direct('use qwen2.5:14b'),('switch_brain',dict(name='qwen2.5:14b')))
        self.assertIn('no model called falcon',await brains.switch('falcon'))
        self.assertEqual(brains.spoken('qwen2.5:14b'),'qwen 2.5, 14b')

    def test_other_sentences(self):
        for s in ('switch to the next song','change your voice','use the first link','load the 3D model','change your mind','switch off the light','use my brain','set the volume to 30 percent','train my brain'):
            self.assertNotIn((routing.direct(s) or ('',))[0],('switch_brain','which_brain'),s)
        for s in ('what brain are you using','Which model are you using?',"what's your brain"):
            self.assertEqual(routing.direct(s),('which_brain',{}),s)

    async def test_missing_or_offline(self):
        self.names = [MODEL]
        self.assertIn('Run Local-Brains-Setup.cmd once. I stay on standard.',await brains.switch('heavy'))
        self.names = None
        self.assertIn('Ollama does not answer',await brains.switch('fast'))
        self.assertEqual(self.shown[-1][1]['state'],'offline')
        self.assertEqual(brains.active,('standard',MODEL))

    async def test_start(self):
        await brains.begin()
        self.assertEqual(brains.active,('heavy','qwen2.5:14b'))                  # heavy is the default when it is there
        for names,default,want in (([MODEL],'heavy',MODEL),(None,'heavy',MODEL),(ALL,'fast','llama3.1:8b'),(ALL,'qwen2.5:14b','qwen2.5:14b'),(ALL,'cloud',MODEL)):
            brains.active = 'standard',MODEL
            self.names,self.values['DEFAULT_BRAIN'] = names,default
            await brains.begin()
            self.assertEqual(brains.model(),want,(names,default))

    async def test_gaming_mode(self):
        """The small brain during a game, by voice and when a game starts by itself."""
        mode = sys.modules['jarvis_plugin_gaming_mode']
        with patch.object(mode,'unload',AsyncMock()) as unload:
            await brains.switch('heavy')
            self.assertIn('My fast brain takes over',await registry.tools['gaming_mode'][2](True))
            self.assertEqual((brains.active,self.shown[-1][1]['profile'],team.gaming),(('fast','llama3.1:8b'),'fast',True))
            unload.assert_awaited_once()
            self.assertNotIn('takes over',await registry.tools['gaming_mode'][2](True))      # twice changes nothing
            self.assertIn('back on my heavy brain',await registry.tools['gaming_mode'][2](False))
            self.assertEqual(brains.active,('heavy','qwen2.5:14b'))
            await registry.tools['gaming_mode'][2](True)
            await brains.switch('standard')                                      # his own choice during the game stays
            self.assertNotIn('back on',await registry.tools['gaming_mode'][2](False))
            self.assertEqual(brains.active,('standard',MODEL))
            for names,value in (([MODEL],'fast'),(None,'fast'),(ALL,'off')):
                self.names,self.values['GAMING_BRAIN'] = names,value
                await registry.tools['gaming_mode'][2](True)
                self.assertEqual(brains.active,('standard',MODEL),(names,value))
            self.names,self.values['GAMING_BRAIN'] = ALL,'fast'
            team.gaming = False
            s = main.Session.__new__(main.Session)
            s.emit,s.auto_gaming,s.own_gaming,s.task = AsyncMock(),True,False,None
            await s.watch_game(('Euro Truck Simulator 2',1))
            self.assertEqual(brains.active[0],'fast')
            with patch.object(main.games,'save'):
                await s.watch_game(None)
            self.assertEqual((brains.active[0],team.gaming),('standard',False))

    async def test_games_keep_their_memory(self):
        with patch.object(team,'gaming',True):
            self.assertIn('game is running',await brains.switch('heavy'))

SPECS = [dict(type='function',function=dict(name='local_time',description='t',parameters=dict(type='object',properties={})))]
def ask(**kw):
    return dict(dict(model=MODEL,messages=[dict(role='user',content='hi')],stream=True,tools=SPECS,options=dict(num_ctx=12288,temperature=.25),keep_alive='30m'),**kw)

class Calls(Base):
    async def run_native(self,payload,*answers):
        """answers: an exception, or the pieces of an answer."""
        self.sent,rows = [],list(answers)
        async def native(p):
            self.sent.append(p)
            now = rows.pop(0)
            if isinstance(now,Exception):
                raise now
            for x in now:
                yield x
        return [x async for x in brains.think(payload,native)]

    async def test_the_active_brain_answers(self):
        for active,thinks in ((('fast','llama3.1:8b'),None),(('standard',MODEL),False)):
            brains.active = active
            self.assertEqual(await self.run_native(ask(),[dict(content='Hello')]),[dict(content='Hello')])
            self.assertEqual((self.sent[0]['model'],self.sent[0].get('think')),(active[1],thinks))
            self.assertEqual(self.sent[0]['options']['num_ctx'],12288)
        brains.active = 'fast','llama3.1:8b'
        await self.run_native(ask(messages=[dict(role='user',content='x',images=['a'])]),[dict(content='A cat')])
        self.assertEqual(self.sent[0]['model'],MODEL)                            # pictures do not follow the switch
        await self.run_native(ask(model=VISION),[dict(content='A cat')])
        self.assertEqual(self.sent[0]['model'],VISION)

    async def test_a_removed_model(self):
        brains.active = 'heavy','qwen2.5:14b'
        out = await self.run_native(ask(),RuntimeError('{"error":"model \'qwen2.5:14b\' not found"}'),[dict(content='Hello')])
        self.assertEqual((out,self.sent[1]['model'],brains.active),([dict(content='Hello')],MODEL,('standard',MODEL)))

    async def test_ollama_is_off(self):
        with self.assertRaisesRegex(brains.Offline,'Start the Ollama app'):
            await self.run_native(ask(),aiohttp.ClientError('refused'))
        self.assertEqual(self.shown[-1][1]['state'],'offline')

    async def test_a_model_without_tools(self):
        """It fills in a form instead, and the tool still runs."""
        brains.active = '','plain:latest'
        sent = []
        async def native(p):
            sent.append(p)
            if p.get('tools'):
                raise RuntimeError('plain:latest does not support tools')
            yield dict(content=json.dumps(dict(tool='local_time',arguments={})))
        turn = Mock(calls=0,log=AsyncMock())
        with patch.object(agent,'native',native):
            for _ in range(2):
                text,calls = await agent.collect(turn,team.BOTS['pc'],[dict(role='system',content='s'),dict(role='user',content='time?')],SPECS)
                self.assertEqual((text,calls[0]['function']['name']),('','local_time'))
        self.assertEqual([bool(p.get('tools')) for p in sent],[True,False,False])  # it is asked only once
        rows = brains.fit(ask(messages=[dict(role='assistant',content='',tool_calls=[dict(function=dict(name='local_time',arguments={}))]),dict(role='tool',tool_name='local_time',content='12:00')]))['messages']
        self.assertEqual([m['role'] for m in rows],['assistant','user'])
        self.assertIn('12:00',rows[1]['content'])

    def langchain(self,pieces,fail=None):
        made,bound = [],[]
        class Message:
            def __init__(self,content='',**kw): self.content,self.more = content,kw
        kinds = {n:type(n,(Message,),{}) for n in ('AIMessage','HumanMessage','SystemMessage','ToolMessage')}
        class ChatOllama:
            def __init__(self,**kw): made.append(kw)
            def bind_tools(self,tools):
                bound.append(tools)
                return self
            async def astream(self,messages):
                self.__class__.messages = messages
                if fail:
                    raise fail
                for p in pieces:
                    yield types.SimpleNamespace(**dict(dict(content='',tool_calls=[],response_metadata={}),**p))
        library = types.SimpleNamespace(ChatOllama=ChatOllama)
        brains._langchain = library
        return made,bound,library,patch.dict(sys.modules,{'langchain_core':Mock(),'langchain_core.messages':types.SimpleNamespace(**kinds)})

    async def test_through_chatollama(self):
        made,bound,library,mods = self.langchain([dict(content='He'),dict(content='llo'),dict(tool_calls=[dict(name='local_time',args=dict(a=1),id='x')]),dict(response_metadata=dict(done_reason='stop',eval_count=5,load_duration=2_000_000_000))])
        history = [dict(role='system',content='s'),dict(role='user',content='q'),dict(role='assistant',content='',tool_calls=[dict(function=dict(name='a',arguments={})),dict(function=dict(name='b',arguments={}))]),dict(role='tool',tool_name='a',content='1'),dict(role='tool',tool_name='b',content='2')]
        with mods:
            out = await self.run_native(ask(messages=history))
        self.assertEqual(self.sent,[])                                           # Ollama is not asked twice
        self.assertEqual([x.get('content') for x in out[:2]],['He','llo'])
        self.assertEqual(out[2]['tool_calls'],[dict(function=dict(name='local_time',arguments=dict(a=1)))])
        self.assertEqual((out[-1]['done_reason'],out[-1]['tokens'],out[-1]['seconds']['load']),('stop',5,2.0))
        self.assertEqual((made[0]['model'],made[0]['num_ctx'],made[0]['reasoning'],bound),(MODEL,12288,False,[SPECS]))
        rows = library.ChatOllama.messages
        self.assertEqual([type(m).__name__ for m in rows],['SystemMessage','HumanMessage','AIMessage','ToolMessage','ToolMessage'])
        self.assertEqual([m.more['tool_call_id'] for m in rows[3:]],[c['id'] for c in rows[2].more['tool_calls']])

    async def test_chatollama_fails(self):
        *_,mods = self.langchain([],TypeError('new version'))
        with mods:
            self.assertEqual(await self.run_native(ask(),[dict(content='Hello')]),[dict(content='Hello')])
        self.assertIs(brains._langchain,False)                                   # and it is not tried again

class Tools(test_team.Team):
    """The whole chatbot team once more, with another brain: the same tools, the same approvals."""
    def setUp(self):
        super().setUp()
        p = patch.multiple(brains,active=('fast','llama3.1:8b'),toolless=set())
        p.start()
        self.addCleanup(p.stop)

if __name__=='__main__':
    unittest.main()
