"""Practice Mode: the sentences, starting, the timer, stopping at once, nothing kept, no Twitch and no OBS, and the check whether she is heard."""
import asyncio
import json
import random
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest.mock import AsyncMock,Mock,patch
import conftest
import test_stream_safety as safe
import character,conversation,director,engine,intent,practice,sound_check,speech_gate,stage,stream_memory
from test_stream_safety import P,body
mine,studio,games = P('maya_practice'),P('obs_tools'),P('maya_games_and_highlights')
E = director.Event

class Words(unittest.TestCase):
    def test_starting(self):
        for text,minutes,viewers,way in (('Start practice',0,'no','practice'),('Maya, start practice mode',0,'no','practice'),('start practice mode with viewers',0,'yes','practice'),('begin practising for 20 minutes',20,'no','practice'),
                ('start practice with viewers for half an hour',30,'yes','practice'),('hey Maya, entertain me for five minutes',5,'no','company'),('keep me company while I cook',0,'no','company'),
                ('talk to me for ten minutes please',10,'no','company'),("I'm bored. Entertain me!",0,'no','company'),('just talk to me',0,'no','company'),('entertain me a bit',0,'no','company')):
            self.assertEqual(mine.parse(text),('start_practice',dict(minutes=minutes,viewers=viewers,way=way)),text)
    def test_not_starting(self):
        for text in ('talk to me about the pyramids','I have football practice tomorrow',"don't start practice",'how do I start practice','what is practice mode','remind me to practice guitar','tell me a story','entertain my mother for five minutes',
                'talk to me when it is done','make a video about practice','practice makes perfect','I was talking to me and you','','the game is on','viewers on','she has a seizure','entertain me with a video about cats'):
            self.assertIsNone(mine.parse(text),text)
    def test_while_it_runs(self):
        with patch.object(practice,'now',practice.Practice()),patch.object(stage,'showing',lambda:'practice'):
            for text,want in (('stop practice mode',('stop_practice',{})),('end your show',('stop_practice',{})),('viewers on',('practice_switch',dict(what='viewers',on='yes'))),('practice viewers off',('practice_switch',dict(what='viewers',on='no'))),
                    ('turn off the memory',('practice_switch',dict(what='memory',on='no'))),('bring in some viewers',('practice_switch',dict(what='viewers',on='yes'))),('send the viewers away',('practice_switch',dict(what='viewers',on='no'))),
                    ('turn on screen remarks',('practice_switch',dict(what='screen',on='yes'))),("let's play something",('practice_round',{})),('play a game with me',('practice_round',{})),('entertain me',None),('play something by Queen',None)):
                self.assertEqual(mine.parse(text),want,text)
    def test_obs_is_left_alone(self):
        with patch.object(practice,'now',practice.Practice()),patch.dict('sys.modules',obsws_python=Mock()) as mods:
            with self.assertRaises(RuntimeError): P('stream_suite')._obs_connect()
            mods['obsws_python'].ReqClient.assert_not_called()
    def test_videos(self):
        for text in ('make a video about space','write a script for a TikTok about cats','make a short about black holes','I need a video script about coffee','give me ideas for viral shorts','can you make a reel about my dog','create a clip of a dragon'):
            self.assertTrue(intent.video(text) and intent.makes(text),text)
        for text in ('entertain me for five minutes','write me a short story','tell me something about rain','keep me company'):
            self.assertFalse(intent.video(text),text)
        for text in ('I made a video yesterday','that clip was funny','the comments on my video were mean'):
            self.assertFalse(intent.makes(text),text)

class Runs(safe.Show):
    async def asyncSetUp(self):
        await super().asyncSetUp() if hasattr(super(),'asyncSetUp') else None
        self.page,self.steps = [],[]
        async def emit(kind,data=None): self.page.append(data)
        async def step(host):
            self.steps.append(host);await asyncio.sleep(.01)
        self.said = AsyncMock(return_value=('said','That was nice.'))
        sess = types.SimpleNamespace(emit=emit,free=lambda:True,task=None,recording=False,voice=types.SimpleNamespace(),typed_at=0.)
        def forbidden(*a,**k): raise AssertionError('Twitch or OBS was used')
        for p in (patch.object(engine,'_three',True),patch.object(director,'step',step),patch.object(director,'perform',self.said),patch.object(stage,'session',lambda:sess),patch.object(stage,'busy',lambda *a:''),
                patch.object(body.twitch_chat,'read',forbidden),patch.object(studio,'client',forbidden,create=True),patch.object(body,'_ensure_vts_and_obs',forbidden),patch.object(studio,'status',dict(on=False)),patch.object(body,'_CHAT_MUTED',False),patch.object(body,'_log',lambda *a:None),
                patch.object(sound_check,'measure',lambda *a,**k:None)):
            p.start();self.addCleanup(p.stop)
    async def asyncTearDown(self):
        await stage.drop_show()
        self.assertIsNone(practice.now)
    async def test_starts_and_stops(self):
        self.assertIn('two of us',await mine.start_practice())
        await asyncio.sleep(.6)
        self.assertEqual(stage.showing(),'practice');self.assertTrue(stage.live());self.assertTrue(self.steps[0].robin);self.assertIs(self.steps[0].titles,False)
        self.assertIn('one show at a time',await body.start_maya_vtuber())          # never two at once
        self.assertIn('do not go live',await studio.stream(True))
        t = time.monotonic();self.assertIn('is not kept',mine.stop_practice())
        while stage.showing(): await asyncio.sleep(.01)
        self.assertLess(time.monotonic()-t,1);self.assertIsNone(practice.now)
        self.assertIn('not practising',mine.stop_practice())
    async def test_refuses(self):
        for status,word in ((dict(live=True),'streaming'),(dict(recording=True),'recording')):
            with patch.object(studio,'status',status): self.assertIn(word,await mine.start_practice())
        with patch.object(engine,'_three',False): self.assertIn('Maya 3',await mine.start_practice())
        self.assertEqual(stage.showing(),'')
    async def test_a_stream_begins(self):
        await mine.start_practice();await asyncio.sleep(.4)
        with patch.object(studio,'status',dict(live=True)):
            epoch = speech_gate.epoch;await asyncio.sleep(.6)
            self.assertEqual(stage.showing(),'');self.assertGreater(speech_gate.epoch,epoch)
        self.assertTrue(any('OBS is live' in str(p) for p in self.page))
    async def test_time_and_goodbye(self):
        said = await mine.start_practice(minutes=5,way='company');self.assertIn('5 minutes',said.lower());self.assertNotIn('ractice',said)
        await asyncio.sleep(.4);self.said.assert_not_awaited()
        practice.now.until = time.monotonic()
        with patch.object(director.Host,'robin_now',lambda *a:True):                 # Robin is in the middle of a sentence
            await asyncio.sleep(.6);self.said.assert_not_awaited()
        await asyncio.sleep(.6)
        self.said.assert_awaited_once();self.assertIn('5 minutes that Robin asked for',self.said.await_args.args[0].text);self.assertIs(self.said.await_args.kwargs['titles'],False)
        self.assertEqual(stage.showing(),'')
    async def test_longer_and_alone(self):
        await mine.start_practice(minutes=5);await asyncio.sleep(.3)
        self.assertIn('10 minutes from now',await mine.start_practice(minutes=10));self.assertGreater(practice.now.until-time.monotonic(),590)
        with patch.object(mine,'_heard_at',lambda:time.monotonic()-mine.ALONE-1): await asyncio.sleep(.5)
        self.assertEqual(stage.showing(),'')
    async def test_viewers_come_and_go(self):
        with patch.object(practice,'FIRST',(0,0)),patch.object(practice,'GAP',(.1,.1)),patch.object(practice,'QUIET',(.1,.1)):
            await mine.start_practice(viewers='yes');await asyncio.sleep(2.3)
            rows = [r.user for r in body._CHAT_BUFFER.rows]
            self.assertTrue(any(str(p).startswith('Practice viewer ') for p in self.page))
            self.assertTrue(rows and all(r.endswith(practice.MARK) for r in rows if r),rows)
            await mine.practice_switch('viewers','no');n = len(self.page);await asyncio.sleep(1.3);self.assertEqual(len(self.page),n)
    async def test_nothing_is_kept(self):
        with tempfile.TemporaryDirectory() as d:
            file = Path(d)/'said.json';file.write_text(json.dumps(dict(said=[],rests={})),'utf-8');scores = Path(d)/'scores.json'
            query,people = Mock(return_value=[]),Mock()
            with patch.object(character,'FILE',file),patch.object(games,'SCORES_FILE',scores),patch.object(stream_memory.activity,'query',query),patch.object(body,'_save_viewers',people),patch.object(body,'_load_viewers',dict),patch.object(games,'_save_cross_lore',people):
                character.again();await mine.start_practice(viewers='yes');await asyncio.sleep(.4)
                before = file.read_bytes()
                director.keep(E('chat','Mossy_practice','my fern has a new leaf'),'A practice line that nobody keeps.','laughing')
                director.keep_own('Another practice line.')
                games._save_scores(dict(x=1));self.assertEqual(await stream_memory.write(),0)
                self.assertTrue(any('nobody keeps' in r[1] for r in character._load()))                     # she remembers it while it lasts
                mine.stop_practice()
                while stage.showing(): await asyncio.sleep(.01)
                self.assertEqual(file.read_bytes(),before);self.assertFalse(scores.exists());people.assert_not_called()
                self.assertFalse([c for c in query.call_args_list if 'stream_memory' in str(c) and 'INSERT' in str(c)])
                self.assertFalse(any('nobody keeps' in r[1] for r in character._load()));self.assertFalse(stream_memory.talked)
        character.again()
    async def test_no_titles_in_obs(self):
        await mine.start_practice()
        client = Mock();stage.show('x','y',client);self.assertFalse(client.mock_calls)

class Crowd(unittest.TestCase):
    def test_pace_and_silence(self):
        for seed in range(12):
            now = [0.];crowd,rows = practice.Crowd(random.Random(seed),lambda:now[0]),[]
            while now[0]<1800:
                now[0] += .5
                if row := crowd.next('do you like rain?' if 600<now[0]<700 else '',600.,'She said something.',False): rows.append((now[0],*row))
            gaps = [b[0]-a[0] for a,b in zip(rows,rows[1:])]
            self.assertTrue(25<len(rows)<75,len(rows));self.assertGreater(max(gaps),70);self.assertGreater(min(gaps),5)
            self.assertFalse(any(a[1]==b[1] for a,b in zip(rows,rows[1:])))
            self.assertTrue(4<=len({r[1] for r in rows})<=6)
    def test_their_lines_may_be_said(self):
        for who,(_,lines) in practice.PEOPLE.items():
            self.assertEqual(stage.name(who+practice.MARK),who)
            for line in (*lines,*practice.PASSING,*practice.AGAIN,*practice.ASIDE['yes_no'],*practice.ASIDE['other']): self.assertEqual(stage.bad(line),'',line)
        self.assertEqual(practice.tidy('Mossy: that is so nice'),'that is so nice');self.assertEqual(practice.tidy('#wow so good'),'')

class Heard(unittest.TestCase):
    def look(self,*row):
        n = [0]
        def going(): n[0] += 1;return n[0]<12
        with patch.object(time,'sleep',lambda s:None): return sound_check.measure(going,pids={1},read=lambda pids:row)
    def test_says_why(self):
        self.assertTrue(self.look(.2,1.,'Headset',.5,False)['heard']);self.assertEqual(sound_check.tell(self.look(.2,1.,'Headset',.5,False)),'')
        for row,word in (((0.,1.,'Headset',.5,False),'no sound arrives'),((.2,1.,'Headset',.5,True),'muted'),((.2,1.,'Headset',0.,False),'volume is at zero'),((.2,0.,'Headset',.5,False),'volume mixer')):
            self.assertIn(word,sound_check.tell(self.look(*row)));self.assertIn('Headset',sound_check.tell(self.look(*row)))
        self.assertEqual(sound_check.tell(None),'')
if __name__=='__main__':
    unittest.main()
