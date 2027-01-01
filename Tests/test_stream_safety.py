"""She is safe to stream with: nothing goes live by accident, nothing private is said while people listen, and every message gets one answer.
OBS, Twitch, YouTube, the voice, the brain and every file are stand-ins. Nothing leaves the PC and nothing makes a sound."""
import asyncio
import contextlib
import importlib.util
import io
import itertools
import json
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest.mock import AsyncMock,Mock,patch
import conftest

# Some plugins begin something when they are loaded: the avatar, a keyboard hook, an upload. Not for a test.
STARTED,_real_start = [],threading.Thread.start
def _held(self):
    home = getattr(getattr(self,'_target',None),'__module__','') or ''
    if home.startswith('jarvis_plugin_'):
        STARTED.append(home)
        return None
    return _real_start(self)
import registry
with patch.object(threading.Thread,'start',_held):
    registry.discover()
import agent,character,director,learned,main,mind,routing,speech_gate,stage,stream_memory,team,twitch_chat
import test_live_show,test_obs_tools,test_seizure_tracker
P = lambda n:sys.modules['jarvis_plugin_'+n]
small,body,show,tube,suite,games,obs,trainer = map(P,('small_talk','maya_vtuber','maya_twitch_live','maya_social_live','stream_suite','maya_games_and_highlights','obs_tools','maya_trainer'))
E = twitch_chat.Event
READY = small.ready                # the real one, the shows in here get a stand-in
ROOT = Path(__file__).resolve().parents[1]/'Source'

EVERYDAY = ("what should we do before we start streaming","don't stop streaming yet","do not stop streaming","never stop streaming","I want to start streaming next week","how do I start streaming",
    "when do you want to start streaming","should we start streaming tomorrow","did you end stream chat yesterday","at the end stream chat was really quiet","what happens when I stop streaming","why do people start streaming",
    "I read that he will stop streaming","my friend wants to start streaming too","before we go live on obs I need water","is it hard to go live on obs","he told me to go live on obs","we could start streaming on fridays",
    "remind me to start streaming at eight","remember that I stop streaming at ten","what does start obs stream do","can you explain how to end stream alerts","I am scared to start streaming","let me think before we start streaming",
    "if I start streaming, will you help me","after I stop streaming I will eat","the end stream button is red","I almost hit stop streaming","please don't end the stream","do not go live","don't go live yet","are we live",
    "how was the vtuber convention","tell me about the vtuber on that song","I like that vtuber","what is a vtuber","is the vtuber on youtube","don't start the vtuber","my favourite vtuber went live","vtube studio is confusing",
    "I bought a mini game yesterday","do you know a good mini game","what is your favourite trivia question","I lost at trivia once","don't start trivia now","we never play trivia any more","that was a fun mini game",
    "the show was great last night","what time does the show start","don't end your show yet","I watched the end of the show","should I start a poll","how do I end poll spam","don't end the poll yet","who won the poll",
    "don't pause chat","what if I pause chat","the stream was laggy","I had a dream about streaming","streaming is fun","can we talk about streaming","how long can we stream for","what game should we stream")
DANGER = {'obs_go_live','obs_stop_live','obs_start_stream','obs_stop_stream','start_twitch_live','stop_twitch_live','start_youtube_live','stop_youtube_live','start_maya_vtuber','stop_maya_vtuber','start_trivia_game','stop_trivia_game',
    'start_twitch_poll','end_twitch_poll','pause_maya_chat','simulate_twitch_chat','simulate_twitch_stream'}

def chosen(text):
    """Every command that this sentence could start, with all the parts that agent.py asks."""
    plain = agent.tidy(text)
    found = [p.parse(plain) for p in (body,trainer,games)]
    found += [routing.direct(text),obs.parse(plain),obs.parse(plain,True)]
    return {f[0] for f in found if f}

class Words(unittest.TestCase):
    def test_everyday_sentences_start_and_stop_nothing(self):
        self.assertGreaterEqual(len(set(EVERYDAY)),50)
        for on in (False,True):                                                  # OBS closed, and OBS open and live
            with patch.object(obs,'status',dict(on=on,live=on)):
                for s in EVERYDAY:
                    for said in (s,'Hey Maya, '+s,s.capitalize()+'.'):
                        with self.subTest(said):
                            self.assertEqual(chosen(said)&DANGER,set())
    def test_clear_commands(self):
        for said,want in (('go live','obs_start_stream'),('Maya, start streaming','obs_start_stream'),('start the stream','obs_start_stream'),('go live on obs','obs_start_stream'),('start the obs stream','obs_start_stream'),('go live on twitch','obs_start_stream'),
                ('start the twitch stream please','obs_start_stream'),('stop streaming','obs_stop_stream'),('end the stream','obs_stop_stream'),('end the twitch stream','obs_stop_stream'),('stop the obs stream','obs_stop_stream')):
            with self.subTest(said):
                self.assertEqual(chosen(said)&DANGER,{want})
        for said,want in (('start your show','start_twitch_live'),('Hey Maya, can you start your twitch show please','start_twitch_live'),('start the co-host','start_maya_vtuber'),('start the vtuber','start_maya_vtuber'),('turn on vtuber mode','start_maya_vtuber'),
                ('end your show','stop_maya_vtuber'),('stop the vtuber','stop_maya_vtuber'),('vtuber off','stop_maya_vtuber'),('start trivia','start_trivia_game'),("let's play trivia",'start_trivia_game'),('stop the trivia game','stop_trivia_game'),
                ('end the poll','end_twitch_poll'),('start a poll: cats or dogs','start_twitch_poll'),('pause chat','pause_maya_chat'),('resume chat','pause_maya_chat')):
            with self.subTest(said):
                self.assertEqual(chosen(said)&DANGER,{want})
        for name,want in (('twitch','stop_twitch_live'),('youtube','stop_youtube_live'),('cohost','stop_maya_vtuber')):
            with patch.object(stage,'showing',lambda:name):
                self.assertEqual(body.parse('end your show')[0],want)
                self.assertTrue(callable(getattr(body,want)))                    # agent.py looks for it there
    def test_only_one_file_starts_or_ends_the_stream(self):
        for f in (*(ROOT/'plugins').glob('*.py'),*(ROOT/'python').glob('*.py')):
            text = f.read_text('utf-8-sig',errors='replace')
            if f.name!='obs_tools.py':
                for sign in ('StartStream','StopStream','start_stream(','stop_stream(','.start_stream','.stop_stream','ToggleStream'):
                    self.assertNotIn(sign,text.replace('obs_start_stream','').replace('obs_stop_stream',''),f.name)
            self.assertNotRegex(text,r'(?i)hotkey[^\n]*f(?:9|10)\b',f.name)
        for name in ('obs_go_live','obs_stop_live','obs_start_stream','obs_stop_stream'):
            self.assertIn(name,team.HIDDEN)

class Going(test_obs_tools.Obs.__mro__[1]):
    """Through the whole program, with a pretend OBS."""
    def setUp(self):
        super().setUp()
        self.studio,self.badges = test_obs_tools.Studio(),[]
        async def emit(kind,data): self.badges.append(data)
        for p in (patch.dict(sys.modules,obsws_python=types.SimpleNamespace(ReqClient=self.studio.client)),patch.object(obs,'find_spec',lambda n:True),patch.multiple(obs,status=dict(on=False),emit=emit,scenes=[],inputs=[],_client=None,_seen_live=False),
                  patch.object(stage,'_show',None),patch.dict('os.environ',OBS_PASSWORD='secret',OBS_HOST='',OBS_PORT='')):
            p.start();self.addCleanup(p.stop)
    async def test_every_way_asks_first(self):
        for said in ('start streaming','go live on obs','start the obs stream'):
            self.assertIn('Shall I go live',await self.say(said))
            self.assertFalse(self.studio.live)
            await self.say('no')
        for tool in (body.obs_go_live,obs.obs_start_stream):
            self.assertIn('Shall I go live',await tool())
        self.assertEqual(self.studio.asked,[])
        self.studio.live = True
        for tool in (body.obs_stop_live,obs.obs_stop_stream):
            self.assertIn('Shall I end the stream?',await tool())
        self.assertEqual(self.studio.asked,[])
    async def test_goodbye_before_the_end(self):
        self.studio.live,order = True,[]
        self.assertEqual(stage.claim('twitch'),'')
        stop = asyncio.Event()
        async def pretend():
            await stop.wait()
            stage.leaving('twitch')
            order.append(('goodbye',self.studio.live))
            stage.release('twitch')
        stage.started('twitch',asyncio.create_task(pretend()),stop.set)
        self.assertEqual(await self.say('end the stream'),'You are live. Shall I end the stream?')
        self.assertTrue(self.studio.live and stage.showing())
        self.assertEqual(await self.say('yes'),'The stream has ended.')
        self.assertEqual((order,self.studio.live,stage.showing()),([('goodbye',True)],False,''))
    async def test_a_show_that_hangs_does_not_keep_the_stream_on(self):
        self.studio.live,seen = True,[]
        stage.claim('twitch')
        async def stuck():
            try:
                await asyncio.sleep(60)
            finally:
                seen.append('goodbye')
        stage.started('twitch',asyncio.create_task(stuck()),lambda:None)
        await asyncio.sleep(0)
        await self.say('end the stream')
        self.assertEqual(await self.say('yes'),'The stream has ended.')
        self.assertEqual((seen,self.studio.live),(['goodbye'],False))
    async def test_a_broken_line_to_obs_is_not_the_end_of_the_stream(self):
        self.studio.live = True
        await obs.refresh()
        self.assertTrue(obs.on_air() and stage.live())
        obs.hang_up();self.studio.up = False
        with patch.object(obs,'there',lambda:True):
            await obs.refresh()
        self.assertTrue(stage.live())
        with patch.object(obs,'there',lambda:False):
            await obs.refresh()
        self.assertFalse(stage.live())

class Show(test_live_show.Base):
    """The stand-ins of test_live_show.py, and files in a folder of their own."""
    async def asyncSetUp(self):
        await super().asyncSetUp()
        folder = Path(tempfile.mkdtemp())
        self.live,self.boxes,self.sent = False,[],[]
        no_question = patch.object(obs,'ask_for_later',lambda row:'')
        no_question.start();self.addCleanup(no_question.stop)
        async def box(*a,**k): self.boxes.append(a)
        def client(*a,**k):
            def send(what,data=None,raw=False):
                self.sent.append((what,data or {}))
                return dict(GetCurrentProgramScene=dict(currentProgramSceneName='S'),GetSceneItemList=dict(sceneItems=[dict(sourceName=n,sceneItemId=i) for i,n in enumerate(suite.ALL_OVERLAY_NAMES)])).get(what,{})
            return types.SimpleNamespace(send=send,disconnect=lambda:None)
        def kokoro(line,mood=''):
            if stage.may(line):
                self.said.append(line)
        self.real_kokoro = body._speak_kokoro
        for p in (patch.object(small,'live',lambda:bool(self.live or stage.showing())),patch.object(body,'POLL_FILE',folder/'poll.txt'),patch.object(body,'_obs_set_poll_overlay_visible',box),patch.object(games,'_obs_toggle_text_source',box),
                  patch.multiple(games,JARVIS_DIR=folder,SCORES_FILE=folder/'s.json',HIGHLIGHT_FILE=folder/'h.txt',TRIVIA_FILE=folder/'t.txt',CROSS_LORE_FILE=folder/'l.json',_ACTIVE_GAME=None),patch.multiple(body,_ACTIVE_POLL=None,_TWITCH_RUNNING=False,_TWITCH_TASK=None,_CHAT_MUTED=False),
                  patch.object(body,'_ensure_vts_and_obs',lambda:'Ready.'),patch.object(body,'_wait_port',AsyncMock(return_value=True)),patch.object(body,'_start_bg',lambda:None),patch.object(stage,'_show',None),patch.dict(stage._fine,clear=True),patch.dict(suite._PASSED,clear=True),
                  patch.dict(director._known,clear=True),patch.multiple(suite,BINGO_FILE=folder/'b.json',HIGHLIGHTS_FILE=folder/'hl.jsonl',LORE_FILE=folder/'lore.json',ARGUMENTS_FILE=folder/'arg.json',CHAT_MEMORIES_FILE=folder/'mem.jsonl',generate_ai_bingo_board=lambda:[f'Cell {n}' for n in range(9)]),
                  patch.object(suite,'_obs_connect',lambda c=None:(client(),True)),patch.object(obs,'status',dict(on=False)),patch.object(obs,'_seen_live',False),patch.object(small,'on_air',AsyncMock(return_value=None)),patch.object(small,'ready',lambda t:False),
                  patch.dict(sys.modules,{'audio_switcher':types.SimpleNamespace(switch_speaker=lambda x:None)}),patch.object(obs,'connect',side_effect=AssertionError('a show has no business with OBS'))):
            p.start();self.addCleanup(p.stop)
        self.folder = folder
        self.addAsyncCleanup(self.close)
    async def close(self):
        await stage.close_show(8)
        for task in (body._TWITCH_TASK,show._LIVE_TASK,tube._LIVE_TASK):
            if task and not task.done() and task.get_loop() is asyncio.get_running_loop():
                task.cancel()
                await asyncio.wait([task],timeout=5)
    def shown(self):
        """The texts that reached OBS or one of the files that OBS reads."""
        texts = [str((d.get('inputSettings') or {}).get('text') or '') for w,d in self.sent if w in ('SetInputSettings','CreateInput')]
        return [t for t in (*texts,*(f.read_text('utf-8') for f in self.folder.glob('*.txt'))) if t]

class OneShow(Show):
    LINES = [('Erik','Maya, are you smarter than Robin?','a1'),('Kari','maya what is the best soup?','a2'),('Tuva','maya do you ever sleep?','a3')]
    def world(self,again=1):
        """Twitch and YouTube with the same three messages for everybody who connects, each of them sent again times."""
        self.open_now = self.most = 0
        self.answers = []
        lines = [f'@badges=;display-name={u};first-msg=0;id={i} :{u.lower()}!{u.lower()}@x PRIVMSG #x :{t}\r\n' for u,t,i in self.LINES]*again
        async def connect(*a,**k):
            rows = list(lines)
            self.open_now += 1
            self.most = max(self.most,self.open_now)
            state = dict(open=True)
            def shut():
                self.open_now -= state.pop('open',False)
            class In:
                async def readline(me):
                    if rows:
                        await asyncio.sleep(0)
                        return rows.pop(0).encode()
                    await asyncio.sleep(9)
                    return b'PING :x\r\n'
            return In(),types.SimpleNamespace(write=lambda b:None,drain=AsyncMock(),close=shut)
        item = lambda u,t,i:types.SimpleNamespace(id=i,type='textMessage',message=t,amountString='',author=types.SimpleNamespace(name=u,isChatOwner=False))
        def create(**k):
            rows = [[item(*r) for r in self.LINES] for _ in range(again)]
            return types.SimpleNamespace(is_alive=lambda:True,get=lambda:types.SimpleNamespace(sync_items=lambda:rows.pop() if rows else []))
        async def perform(event,*a,lineup=None,**k):
            if event.kind=='chat':
                self.answers.append(event.text)
            return 'said','An answer.'
        for p in (patch.object(twitch_chat.asyncio,'open_connection',connect),patch.dict(sys.modules,{'pytchat':types.SimpleNamespace(create=create)}),patch.object(director,'perform',perform)):
            p.start();self.addCleanup(p.stop)
    async def test_all_combinations(self):
        begin = dict(cohost=lambda:body.start_maya_vtuber('x'),twitch=lambda:show.start_twitch_live('x'),youtube=lambda:tube.start_youtube_live('abc'),poll=lambda:body.start_twitch_poll('Cats or dogs?'),trivia=lambda:games.start_trivia_game())
        orders = [o for n in (2,5) for o in itertools.permutations(begin,n)]
        orders = [o for o in orders if len(o)==2]+orders[-120::17]
        for order in orders:
            with self.subTest(order):
                self.world()
                director._known.clear()
                replies = await asyncio.gather(*[begin[k]() for k in order])
                first = stage.showing()
                self.assertTrue(first)
                refused = [r for r in replies if 'one show at a time' in r]
                self.assertEqual(len(refused),len({'cohost','twitch','youtube'}&set(order))-(first in order))
                await self.until(lambda:len(self.answers)>=3,8)
                await asyncio.sleep(.3)
                self.assertEqual(sorted(self.answers),sorted(t for _,t,_ in self.LINES))      # every message once
                self.assertLessEqual(self.most,1)
                await self.close()
                self.assertEqual((stage.showing(),self.open_now),('',0))
                body._ACTIVE_POLL = games._ACTIVE_GAME = None
    async def test_the_same_message_again(self):
        """Twitch and YouTube send the last lines once more after a new connection."""
        for start in (lambda:body.start_maya_vtuber('x'),lambda:show.start_twitch_live('x'),lambda:tube.start_youtube_live('abc')):
            self.world(again=3)
            director._known.clear()
            await start()
            await self.until(lambda:len(self.answers)>=3,8)
            await asyncio.sleep(2.2)
            self.assertEqual(len(self.answers),3)
            await self.close()
    def test_twice(self):
        self.assertFalse(director.twice(E('chat','A','hi maya',id='1')))
        self.assertTrue(director.twice(E('chat','A','hi maya',id='1')))
        self.assertFalse(director.twice(E('chat','A','hi maya',id='2')))         # they really wrote it a second time
        self.assertFalse(director.twice(E('chat','B','hello')))
        self.assertTrue(director.twice(E('chat','b','hello')))                   # without a number: the same words within seconds
        self.assertFalse(director.twice(E('gone','b','hello')))
        with patch.object(director.time,'monotonic',lambda:time.perf_counter()+1e6):
            self.assertFalse(director.twice(E('chat','B','hello')))
        self.assertEqual(twitch_chat.parse('@id=abc-1;display-name=A :a!a@a PRIVMSG #x :hey\r\n').id,'abc-1')
    async def test_a_crash_gives_the_stream_back(self):
        self.world()
        with patch.object(body,'_cohost',AsyncMock(side_effect=RuntimeError('broken'))):
            await body.start_maya_vtuber('x')
            with contextlib.suppress(RuntimeError):
                await body._TWITCH_TASK
        body._TWITCH_RUNNING = False
        self.assertEqual(stage.showing(),'')
        self.assertIn('My show is on',await show.start_twitch_live('x'))
        self.assertIn('my own Twitch show is running',await body.start_maya_vtuber('x'))
        with patch.object(body,'_ensure_vts_and_obs',side_effect=OSError):
            await self.close()
            with self.assertRaises(OSError):
                await body.start_maya_vtuber('x')
        self.assertEqual(stage.showing(),'')
    async def test_small_talk_reads_nothing_while_a_show_does(self):
        self.world()
        seen = []
        async def reader(wanted): seen.append(wanted)
        with patch.object(small,'chat_reader',reader),patch.object(small,'live',lambda:True):
            self.page.scroll = []
            await small.step()
            await body.start_maya_vtuber('x')
            await small.step()
        self.assertEqual(seen,[True,False])
        before = small.chat_at
        body._heard(E('chat','Nils','a normal sentence of a viewer',id='zz'))
        self.assertGreater(small.chat_at,before)                                 # it still hears about the chat
    async def test_votes_and_guesses_reach_the_show_that_runs(self):
        self.world()
        await show.start_twitch_live('x')
        body._ACTIVE_POLL = dict(question='q',options=['a','b'],votes={},end_time=time.monotonic()+30)
        self.assertTrue(director.game(E('chat','Per','!vote 2')))
        self.assertEqual(body._ACTIVE_POLL['votes'],dict(per=1))
        games._ACTIVE_GAME = dict(question='q',answer='mars',aliases=['mars'],end_time=time.monotonic()+30,started_by='R')
        self.assertTrue(director.game(E('chat','Per','mars!')))
        self.assertIsNone(games._ACTIVE_GAME)
    async def test_starting_a_show_does_not_go_live(self):
        self.world()
        press = Mock()
        with patch.dict(sys.modules,{'pyautogui':types.SimpleNamespace(hotkey=press)}):
            for start,stop in ((show.start_twitch_live,show.stop_twitch_live),(lambda:tube.start_youtube_live('abc'),tube.stop_youtube_live)):
                self.assertIn('You are not live yet. Say: go live.',await start())
                self.assertIn('is over',await stop())
        press.assert_not_called()
        self.assertFalse([w for w,_ in self.sent if 'Stream' in w and w!='GetStreamStatus'])
        self.assertTrue(any(s in character.CLOSE for s in self.said))            # and she said goodbye

SECRET = 'The bank letter from Vestre Sparebank says 48213 kroner.'
class Private(Show):
    """The real way from an answer to the voice: Session.speak and speak_local, the queue and its thread."""
    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.heard = []
        path = ROOT/'plugins'/'kokoro_voice.py'
        kv = types.SimpleNamespace(_KV_MTIME=path.stat().st_mtime,prepare=lambda *a:None,_synth_and_play=lambda t,*a,**k:self.heard.append(t))
        s = self.s = main.Session.__new__(main.Session)
        s.far,s.where,s.scroll,s.last_voice_time = None,'pc',main.collections.deque(maxlen=10),0
        s.voice = types.SimpleNamespace(quiet=False,output=True,speak=lambda *a:self.heard.append('other voice'),speak_local=lambda *a:self.heard.append('other voice'))
        self.page_text = ''
        async def emit(kind,data):
            if kind=='token': self.page_text += str(data)
        s.emit = emit
        for p in (patch.dict(sys.modules,{'_maya_kv_direct':kv}),patch.object(agent.longterm,'on',False),patch.object(main.phone,'lines',{})):
            p.start();self.addCleanup(p.stop)
    async def quiet(self):
        await asyncio.to_thread(main._MAYA_SPEAK_Q.join)
    async def ask(self,question,name,how):
        """One question that ends in this tool: as a direct command, or because the brain picks it."""
        self.heard.clear();self.page_text,self.s.hinted = '',-1e9
        async def execute(call,*a,**k): return SECRET
        steps = iter(({'tool_calls':[{'function':dict(name=name,arguments={})}]},SECRET))
        async def chat(payload):
            reply = next(steps,SECRET) if how=='brain' else SECRET
            yield {'content':reply} if isinstance(reply,str) else reply
        with patch.object(agent,'execute',execute),patch.object(agent,'chat',chat),patch.object(agent,'direct',lambda q:(name,{}) if how=='direct' else None),patch.object(team,'tools_for',lambda bot:set(registry.tools)),patch.object(team,'quick_look',lambda *a:None),patch.object(agent.weather_truth,'asks',lambda q:False),patch.object(agent.quick,'fits',lambda *a:False),patch.object(agent,'SAVES',agent.re.compile('')):
            await agent.answer(question,[],self.s.emit,self.s.speak,AsyncMock(return_value=True),self.s.speak_local,{})
        await self.quiet()
    async def test_every_private_tool(self):
        self.assertGreater(len(team.PRIVATE),20)
        for name,how in itertools.product(team.PRIVATE,('direct','brain')):
            if how=='brain' and name in team.HIDDEN:
                continue                 # no brain can pick these
            for live in (True,False):
                with self.subTest(name=name,how=how,live=live):
                    self.live = live
                    await self.ask('search for the project papers of last month',name,how)
                    self.assertIn('48213',self.page_text)                        # on the page always
                    said = ' '.join(self.heard)
                    if live:
                        self.assertNotRegex(said,'48213|Sparebank|bank')
                        self.assertEqual(self.heard,[stage.ON_SCREEN])
                    else:
                        self.assertIn('48213',said)
    async def test_public_answers_are_checked_while_live(self):
        for verdict,want in ((True,1),(False,0),(None,0)):
            self.verdict = verdict
            for live in (True,False):
                self.live,n = live,len(self.asked)
                stage._fine.clear();self.heard.clear()
                self.s.speak('A spoon is a small shovel.')
                await self.quiet()
                self.assertEqual(len(self.heard),want if live else 1)
                self.assertEqual(len(self.asked)-n,1 if live else 0)
    async def test_the_order_stays(self):
        self.live = True
        for n in range(5):
            self.s.speak(f'Sentence number {"abcde"[n]}.')
        await self.quiet()
        self.assertEqual(self.heard,[f'Sentence number {c}.' for c in 'abcde'])
    async def test_going_live_catches_what_still_waits(self):
        gate = threading.Event()
        kv = sys.modules['_maya_kv_direct']
        kv._synth_and_play = lambda t,*a,**k:(self.heard.append(t),gate.wait(3))
        self.s.speak('First.');self.s.speak_local(SECRET);self.verdict = False;self.s.speak('Third.')
        await asyncio.sleep(.1)
        self.live = True
        gate.set()
        await self.quiet()
        self.assertEqual(self.heard,['First.'])
    async def test_stop_ends_a_check(self):
        self.live = True
        async def slow(*a,**k):
            await asyncio.sleep(.5)
            return json.dumps(dict(ok=True))
        with patch.object(stage,'ask',slow):
            self.s.speak('Something long.')
            speech_gate.stop()
            await self.quiet()
        self.assertEqual(self.heard,[])
    async def test_nothing_waits_for_the_check(self):
        """speak() is called on the loop that also listens. It may never stand still."""
        self.live = True
        async def slow(*a,**k):
            await asyncio.sleep(1)
            return ''
        with patch.object(stage,'ask',slow):
            t = time.perf_counter()
            self.s.speak('One.');self.s.speak_local('Two.');stage.live()
            self.assertLess(time.perf_counter()-t,.2)
            await self.quiet()
    async def test_reminders_and_messages(self):
        self.live,self.s.hinted = True,-1e9
        await self.s.announce(SECRET,private=True)
        await self.quiet()
        self.assertEqual(self.heard,[stage.ON_SCREEN])
        self.verdict = False;self.heard.clear()
        await self.s.announce('Your picture is ready.',private=False)
        await self.quiet()
        self.assertEqual(self.heard,[])
    async def test_telegram_is_not_the_stream(self):
        self.live,self.s.far = True,types.SimpleNamespace(say=Mock())
        self.s.speak_local(SECRET);self.s.speak('Hello.')
        self.assertEqual(self.s.far.say.call_count,2)
        self.assertEqual(self.heard,[])
    async def test_what_was_private_leaves_the_conversation(self):
        history,memory = [],{}
        async def first(q,plain,history,emit,speak,approve,local,memory,say):
            local(SECRET)
            history.extend([dict(role='user',content='read my letter'),dict(role='assistant',content=SECRET)])
            return 'talk'
        async def second(q,plain,history,*a):
            self.seen = list(history)
            history.extend([dict(role='user',content='hi'),dict(role='assistant',content='hello')])
            return 'talk'
        for live,left in ((False,2),(True,2)):                                  # not live: all of it. Live: only the harmless part
            self.live = live
            if not live:
                with patch.object(agent,'_hear',first):
                    await agent.answer('a',history,self.s.emit,lambda t:None,None,lambda t:None,memory)
            with patch.object(agent,'_hear',second):
                await agent.answer('b',history,self.s.emit,lambda t:None,None,lambda t:None,memory)
            self.assertEqual(len(self.seen),left)
            self.assertEqual(SECRET in str(self.seen),not live)
    async def test_the_fixed_lines_need_no_brain(self):
        self.live,self.verdict = True,None
        for text in stage.PLAIN:
            self.heard.clear()
            self.s.speak_local(text)
            await self.quiet()
            self.assertEqual(self.heard,[text])

class Unchecked(Show):
    """Every line or text that did not go through the check yet. While live it needs a clear yes, otherwise all is as before."""
    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.kokoro = types.SimpleNamespace(_synth_and_play=lambda t,*a,**k:self.said.append(t))
        for p in (patch.dict(sys.modules,{'kokoro_voice':self.kokoro}),patch.object(P('kokoro_voice'),'_synth_and_play',lambda t,*a,**k:self.said.append(t) or 'spoke'),patch.object(body,'read_chat_for_game',lambda:''),
                  patch.object(body,'_CHAT_BUFFER',director.Lineup())):
            p.start();self.addCleanup(p.stop)
        games._save_lore_arcs([dict(summary='somebody wrote something odd',viewer='X',topic='t',mood='smug',gesture='nod',callbacks=0)])
        def guess(name):
            games._ACTIVE_GAME = dict(question='q',answer='mars',aliases=['mars'],end_time=time.monotonic()+30,started_by='R')
            games.handle_incoming_game_chat(name,'mars')
        async def poll_ends():
            body._ACTIVE_POLL = dict(question='A or B?',options=['A','B'],votes=dict(x=0),end_time=0)
            await body.end_twitch_poll()
        async def nobody():
            body._ACTIVE_POLL = dict(question='A or B?',options=['A','B'],votes={},end_time=0)
            await body.end_twitch_poll()
        async def too_late():
            games._ACTIVE_GAME = dict(question='q',answer='mars',aliases=['mars'],end_time=0,started_by='R')
            await games._trivia_timeout_watcher()
        async def later(fn): fn()
        t = asyncio.to_thread
        self.ways = dict(
            exact=lambda:body.maya_say_exact('hello there'),vocals=lambda:body.test_maya_vocals(),poll=lambda:body.start_twitch_poll('Cats or dogs?','Cats | Dogs'),poll_ends=poll_ends,nobody=nobody,
            lore=lambda:games.recap_stream_lore(),trivia=lambda:games.start_trivia_game(),too_late=too_late,winner=lambda:later(lambda:guess('Erik')),kokoro=lambda:P('kokoro_voice').kokoro_speak('hello there'),
            github=lambda:t(P('github_watcher')._announce_update,'New version.'),youtube=lambda:t(P('yt_channel_radar')._announce_upload,'New video.'),briefing=lambda:t(P('sitdown_briefing')._speak_briefing,'- Sunny.'),
            small=lambda:small.say(self.page,small.Talk('story','A small story.')))
        self.banners = dict(
            plain=lambda:t(suite.set_obs_overlay_state,['maya_subtitle_text'],dict(maya_subtitle_text='a text')),on_the_loop=lambda:later(lambda:suite.set_obs_overlay_state(['chat_highlight_text'],dict(chat_highlight_text='a text'))),
            highlight=lambda:games.show_chat_highlight('a text'),manage=lambda:suite.manage_obs_overlays('highlight','a text'),reaction=lambda:t(suite.trigger_chat_reaction,'Erik','!dance'),
            lore=lambda:t(suite.process_lore_reactor,'Erik','soup please'),argument=lambda:t(suite.track_stream_argument,'Erik','skill issue'),bingo=lambda:t(suite.push_bingo_to_obs))
    async def one(self,way):
        self.said.clear();self.sent.clear();stage._fine.clear();suite._PASSED.clear()
        for f in self.folder.glob('*.txt'): f.unlink()
        body._ACTIVE_POLL = games._ACTIVE_GAME = None
        real = body._speak_kokoro
        await way()
        await asyncio.sleep(.25)
    async def test_lines(self):
        for name,way in self.ways.items():
            for live,verdict in ((True,False),(True,None),(True,True),(False,False)):
                with self.subTest(name=name,live=live,verdict=verdict):
                    self.live,self.verdict = live,verdict
                    await self.one(way)
                    if live and not verdict:
                        self.assertEqual(self.said,[])
                        self.assertEqual([t for t in self.shown() if 'Cats' in t],[])
                    else:
                        self.assertEqual(len(self.said),1)
    async def test_banners(self):
        for name,way in self.banners.items():
            for live,verdict in ((True,False),(True,None),(True,True),(False,False)):
                with self.subTest(name=name,live=live,verdict=verdict):
                    self.live,self.verdict = live,verdict
                    await self.one(way)
                    self.assertEqual(bool(self.shown()),not live or bool(verdict))
    async def test_a_poll_bar_is_checked_once(self):
        self.live = True
        for n in range(6):
            await asyncio.to_thread(suite.set_obs_overlay_state,['chat_highlight_text'],dict(chat_highlight_text=suite.render_live_poll_bar('Cats or dogs',n,2)))
        self.assertEqual(len(self.asked),1)
        await asyncio.to_thread(suite.set_obs_overlay_state,['chat_highlight_text'],dict(chat_highlight_text='call 912 34 567'))
        self.assertNotIn('912',str(self.shown()))
    async def test_a_late_yes_shows_nothing(self):
        self.live = True
        with patch.object(suite,'_fit',lambda t:True),patch.object(suite.time,'monotonic',Mock(side_effect=[0,10])):
            self.assertEqual(suite._for_viewers(['a'],dict(a='x')),([],{}))
    async def test_the_real_voice_function(self):
        self.live,self.verdict = True,False
        await asyncio.to_thread(self.real_kokoro,'not this one')
        self.assertEqual(self.said,[])
        self.verdict = True
        await asyncio.to_thread(self.real_kokoro,'this one')
        self.assertEqual(self.said,['this one'])
    async def test_words_of_a_viewer_above_her_line(self):
        self.live = True
        self.verdict = lambda t:'rude' not in t
        self.assertEqual(await stage.say('What a day.',header='@Erik: something rude',titles=True),'said')
        await asyncio.sleep(.05)
        self.assertIn(('','What a day.'),self.titles)
        self.assertNotIn('rude',str(self.titles))
    async def test_the_pretend_shows_have_no_real_viewers(self):
        self.live = True
        for fn in (body.simulate_twitch_chat,show.simulate_twitch_stream):
            self.assertIn('when nobody is watching',await fn())
        self.assertEqual(self.said,[])

def _health(base):
    """All tests of the health log once more, now in the middle of a stream and with a brain that never answers. Nothing may change for it."""
    class Same(base):
        def setUp(self):
            super().setUp()
            async def never(*a,**k):
                raise AssertionError('a health command asked the stream check')
            for p in (patch.object(stage,'ask',never),patch.object(stage,'live',lambda:True),patch.object(stage,'fit',never),patch.object(stage,'ahead',Mock(side_effect=AssertionError('health went through the stream check')))):
                p.start();self.addCleanup(p.stop)
    Same.__name__ = Same.__qualname__ = 'Health'+base.__name__
    return Same
for _name in ('Words','Log','Live'):
    globals()['Health'+_name] = _health(getattr(test_seizure_tracker,_name))
del _name

class Repairs(Show):
    def fresh(self,name):
        spec = importlib.util.spec_from_file_location('fresh_'+name,ROOT/'plugins'/(name+'.py'))
        mod = importlib.util.module_from_spec(spec)
        keep = dict(registry.tools)
        try:
            with patch.dict(registry.tools,clear=True):
                spec.loader.exec_module(mod)
        finally:
            registry.tools.update(keep)
        return mod
    def test_no_upload_starts_by_itself(self):
        self.assertNotIn('jarvis_plugin_github_sync',STARTED)
        for value,threads in (('',0),('0',0),('1',1)):
            with patch.dict('os.environ',GITHUB_AUTO_SYNC=value),patch.object(threading,'Thread') as T:
                self.fresh('github_sync')
                self.assertEqual(T.call_count,threads,value)
        for name in ('sync_github_update','upload_jarvis_to_github','create_github_release'):
            self.assertEqual(registry.tools[name][1],'high',name)                # these ask first
    def urls(self,fn,answer=b'[]'):
        seen = []
        def opened(req,*a,**k):
            seen.append(getattr(req,'full_url',req))
            return contextlib.closing(io.BytesIO(answer))
        with patch('urllib.request.urlopen',opened),contextlib.suppress(Exception):
            fn()
        return seen
    def test_addresses(self):
        self.assertEqual(self.urls(lambda:P('github_watcher')._check_repo_once('a/b',{})),['https://api.github.com/repos/a/b/releases/latest','https://api.github.com/repos/a/b/tags?per_page=1','https://api.github.com/repos/a/b/commits?per_page=1'][0:1]+['https://api.github.com/repos/a/b/tags?per_page=1','https://api.github.com/repos/a/b/commits?per_page=1'])
        self.assertEqual(self.urls(lambda:trainer.research_vtuber_upgrades('a b'))[0],'https://html.duckduckgo.com/html/?q=a+b')
        with patch.object(P('github_release').subprocess,'run',side_effect=FileNotFoundError),patch.dict('os.environ',GITHUB_TOKEN='x'):
            self.assertEqual(self.urls(lambda:P('github_release')._publish_to_github('a/b','v1','t','n')),['https://api.github.com/repos/a/b/releases'])
        n = P('feed_radar')._normalize_url
        self.assertEqual((n('r/BeamNG'),n('r/BeamNG/'),n('a/b')),('https://www.reddit.com/r/BeamNG/.rss',)*2+('https://github.com/a/b/releases.atom',))
        xml = b'<feed xmlns="http://www.w3.org/2005/Atom" xmlns:yt="http://www.youtube.com/xml/schemas/2015"><entry><yt:videoId>v1</yt:videoId><title>T</title></entry></feed>'
        with patch('urllib.request.urlopen',lambda *a,**k:contextlib.closing(io.BytesIO(xml))):
            self.assertEqual(P('yt_channel_radar')._fetch_feed_videos('UC')[0]['id'],'v1')
    def test_conversation_mode_is_real(self):
        lock,conversation = P('convo_lock'),sys.modules['conversation']
        with patch.object(sys.modules['engine'],'_three',True),patch.object(conversation,'STATE',self.folder/'lock.json'),patch.object(conversation,'_mode',None),patch.object(stage,'session',lambda:None):
            self.assertIn('is on',lock.set_conversation_mode('on'))              # it works now, see test_conversation.py
            self.assertEqual(conversation.mode()[0],'on')
    async def test_topics_when_it_is_quiet(self):
        for text in suite.NEURO_TOPICS:
            self.assertEqual(stage.bad(text),'',text)
        real = asyncio.sleep
        with patch.object(suite.asyncio,'sleep',lambda n:real(min(n,.02))):
            await suite.toggle_topic_loop('start',30)
            await self.until(lambda:self.said)
            await suite.toggle_topic_loop('stop')
            n = len(self.said)
            self.is_free = False
            await suite.toggle_topic_loop('start',30)
            await real(.2)
            await suite.toggle_topic_loop('stop')
        self.assertLessEqual(len(self.said),n+1)
        self.assertIn(self.said[0],suite.NEURO_TOPICS)
    async def test_bingo_never_holds_up_her_voice(self):
        s = main.Session.__new__(main.Session)
        s.far,s.where,s.scroll,s.voice = Mock(),'pc',main.collections.deque([['user','do it']]),None
        calls = []
        with patch.object(suite,'auto_check_bingo_event',lambda *a:(time.sleep(.3),calls.append(a))):
            t = time.perf_counter()
            s.speak('Not live.');self.live = True;s.speak('Maya laughs.')
            self.assertLess(time.perf_counter()-t,.2)
            await self.until(lambda:calls)
        self.assertEqual(calls,[('do it','Maya laughs.')])                       # one card, the one that is loaded, and only on a stream

if __name__=='__main__':
    unittest.main()
