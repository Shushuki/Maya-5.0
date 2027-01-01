"""The points of the review of 31 December that were right. Each one has its test here."""
import ast,asyncio,builtins,json,sys,tempfile,time,types,unittest
from pathlib import Path
from unittest.mock import AsyncMock,patch
import conftest
import test_stream_safety as safe
import director,emergency,guard,prepare_stream,speech_gate,stage,twitch_chat
P = safe.P
ROOT = Path(__file__).resolve().parent.parent

class Names(unittest.TestCase):
    def test_every_name_exists(self):
        """guard.py lost its "import os", and the safety keys never started. Nobody saw it."""
        gone = []
        for p in [*(ROOT/'Source/python').glob('*.py'),*(ROOT/'Source/plugins').glob('*.py'),*(ROOT/'Brain').glob('*.py')]:
            have = set(dir(builtins))|{'__file__','__path__'}
            tree = ast.parse(p.read_text('utf-8-sig'))
            for n in ast.walk(tree):
                if isinstance(n,(ast.Import,ast.ImportFrom)): have |= {(a.asname or a.name).split('.')[0] for a in n.names}
                elif isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef,ast.ExceptHandler,ast.MatchAs,ast.MatchStar)): have.add(n.name)
                elif isinstance(n,ast.arg): have.add(n.arg)
                elif isinstance(n,ast.Name) and not isinstance(n.ctx,ast.Load): have.add(n.id)
            gone += [(p.name,n.id,n.lineno) for n in ast.walk(tree) if isinstance(n,ast.Name) and n.id not in have]
        self.assertEqual(gone,[])

class Keys(unittest.IsolatedAsyncioTestCase):
    def begin(self,on=False,keys=True):
        did = []
        with patch.object(guard,'_began',False),patch.object(guard,'_listen',lambda:did.append('keys')),patch.object(guard,'wake',lambda:setattr(guard,'on',on)),\
             patch.object(guard,'privacy',lambda want=True:did.append('hidden')),patch.object(guard,'on',False),patch.object(stage,'private',False),patch.object(guard,'loop',None),patch.object(guard,'tell',None):
            guard.start(None,None,keys); guard.start(None,None,keys)
            end = time.monotonic()+3
            while len(did)<keys+on and time.monotonic()<end: time.sleep(.01)
            return sorted(did)
    def test_they_start_once(self):
        self.assertEqual(self.begin(),['keys']); self.assertEqual(self.begin(keys=False),[])
    def test_privacy_after_a_crash_hides_obs_again(self):
        self.assertEqual(self.begin(True),['hidden','keys'])
    async def test_prepare_shows_it(self):
        with patch.object(stage,'_silent',0.),patch.object(guard,'on',False),patch.object(guard,'taken',set()),patch.object(prepare_stream,'obs_keys',lambda *a:''):
            for works,color in ((False,'red'),(True,'green')):
                with patch.object(guard,'listening',works): self.assertIn(color,str(await prepare_stream.safety()))

class Stop(unittest.IsolatedAsyncioTestCase):
    async def test_nothing_begins_after_it(self):
        games,body = P('maya_games_and_highlights'),P('maya_vtuber')
        with patch.object(stage,'_silent',time.monotonic()+60),patch.object(games,'_obs_toggle_text_source',AsyncMock()) as a,patch.object(body,'_obs_set_poll_overlay_visible',AsyncMock()) as b,patch.object(body,'_speak_kokoro') as said:
            for go in (games.start_trivia_game(),games.recap_stream_lore(),games.show_chat_highlight('hello'),body.start_twitch_poll('red or blue')): self.assertIn('silent',await go)
            self.assertEqual((a.await_count,b.await_count,said.call_count,games._ACTIVE_GAME,body._ACTIVE_POLL),(0,0,0,None,None))
    async def test_the_clocks_end(self):
        games,body = P('maya_games_and_highlights'),P('maya_vtuber')
        jobs = [asyncio.ensure_future(asyncio.sleep(60)) for _ in range(2)]
        suite = types.SimpleNamespace(clear_overlays=lambda:True)
        find = lambda name:{'maya_vtuber':body,'maya_games_and_highlights':games,'stream_suite':suite}.get(name)
        with patch.object(body,'_POLL_TASK',jobs[0]),patch.object(games,'_GAME_TASK',jobs[1]),patch.object(stage,'find',find),patch.object(stage,'drop_show',AsyncMock(return_value='')),patch.object(stage,'session',lambda:None),patch.object(stage,'_silent',0.):
            await emergency.stop(); await asyncio.sleep(0)
        self.assertTrue(all(j.cancelled() for j in jobs))
    def test_a_line_that_is_being_checked(self):
        body,heard = P('maya_vtuber'),[]
        def may(line): speech_gate.stop(); return True                # Stop comes while the line is checked
        with patch.object(stage,'may',may),patch.object(stage,'_silent',0.),patch.object(stage,'private',False),patch.object(stage,'find',lambda n:types.SimpleNamespace(her_voice=lambda:types.SimpleNamespace(_synth_and_play=lambda *a,**k:heard.append(a)))):
            body._speak_kokoro('A line of a game.')
        self.assertEqual(heard,[])
    def test_the_line_knows_when_it_was_born(self):
        body,got = P('maya_vtuber'),[]
        def play(text,voice,speed,save,sfx='',born=None): got.append(born)
        with patch.object(stage,'may',lambda l:True),patch.object(stage,'_silent',0.),patch.object(stage,'private',False),patch.object(stage,'find',lambda n:types.SimpleNamespace(her_voice=lambda:types.SimpleNamespace(_synth_and_play=play))):
            body._speak_kokoro('A line of a game.')
        self.assertEqual(got,[speech_gate.epoch])

class Viewers(unittest.IsolatedAsyncioTestCase):
    async def test_only_the_streamer_starts_a_game(self):
        games = P('maya_games_and_highlights')
        with patch.object(games,'start_trivia_game',AsyncMock()) as trivia,patch.object(games,'recap_stream_lore',AsyncMock()) as lore,patch.object(games,'_ACTIVE_GAME',None):
            self.assertTrue(games.handle_incoming_game_chat('Kari','!guessme')); self.assertFalse(games.handle_incoming_game_chat('Kari','!lore')); await asyncio.sleep(0)
            self.assertEqual((trivia.call_count,lore.call_count),(0,0))
            director.game(twitch_chat.Event('chat','Streamer','!guessme',owner=True)); director.game(twitch_chat.Event('chat','Streamer','!lore',owner=True)); await asyncio.sleep(0)
            self.assertEqual((trivia.call_count,lore.call_count),(1,1))
    def test_letters_that_look_alike(self):
        for name in ('Robin','R\u043ebin','R\u03bfbin','M\u0430ya','\u039c\u0430y\u0430','\u041ewner','R0b\u0456n','Str\u0435am\u0435r'): self.assertTrue(twitch_chat.poses(name),ascii(name))
        for name in ('Robinson','Kari','Pixel_Moth','\u041c\u043e\u0441\u043a\u0432\u0430'): self.assertFalse(twitch_chat.poses(name),ascii(name))
    def test_who_gave_it(self):
        tags = '@badges=broadcaster/1;display-name=Kari;login=kari;user-id=77;id=a;msg-id=%s;msg-param-viewerCount=5;msg-param-mass-gift-count=5 :tmi.twitch.tv USERNOTICE #x'
        for what in ('sub','raid','submysterygift'):
            e = twitch_chat.parse(tags%what); self.assertEqual((e.owner,e.uid,e.login),(True,'77','kari'),what)
        twitch_chat._big['old'] = time.monotonic()-99; twitch_chat.parse(tags%'submysterygift'); self.assertNotIn('old',twitch_chat._big); twitch_chat._big.clear()
    def test_the_scores_stay_small(self):
        games = P('maya_games_and_highlights')
        with tempfile.TemporaryDirectory() as d,patch.object(games,'SCORES_FILE',Path(d)/'trivia_scores.json'),patch.object(games,'JARVIS_DIR',Path(d)),patch.object(games,'MOST_SCORES',4):
            games._save_scores({c:n for n,c in enumerate('abcde')})
            self.assertEqual(games._load_scores(),dict(e=4,d=3)); old = list(Path(d).glob('trivia_scores-*.json')); self.assertEqual(len(json.loads(old[0].read_text())),5)

class ObsHasTheSameKeys(unittest.TestCase):
    def test_a_shared_key_is_found(self):
        import prepare_stream as p, tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            f = Path(d)/'profiles'/'x'; f.mkdir(parents=True)
            line = 'OBSBasic.StartStreaming={"bindings":[{"control":true,"alt":true,"key":"OBS_KEY_F9"}]}'
            (f/'basic.ini').write_text('[Hotkeys]\n'+line+'\n')
            self.assertEqual('Ctrl+Alt+F9 is "start streaming"',p.obs_keys(d))
            for free in (line.replace('F9','F8'),line.replace('"alt":true,',''),line.replace('"alt"','"shift":true,"alt"'),'OBSBasic.StartStreaming={"bindings":[]}'):
                (f/'basic.ini').write_text(free); self.assertEqual('',p.obs_keys(d))
            (Path(d)/'scenes').mkdir(); (Path(d)/'scenes'/'s.json').write_text('{"hotkeys":{"a":[{"alt": true,"control": true,"key": "OBS_KEY_F12"}]}}')
            self.assertIn('Ctrl+Alt+F12',p.obs_keys(d))


class WhoIsMeant(unittest.TestCase):
    def test_he_is_the_one_of_the_last_lines(self):
        import banter
        talk = [dict(role='user',content='hagrid is the best one in harry potter'),dict(role='assistant',content='Sure, everybody loves Hagrid. Which scene do you like most?')]
        self.assertIn('means Hagrid',banter.meant('yeah he is a nice man',talk))
        self.assertIn('exactly that',banter.meant('true',talk))
        self.assertIn('means Hagrid',banter.meant('what would you ask him?',talk))
        for own in ('my boss says he is ill','i think Snape is worse, he is cold','hagrid again, he is so big','i made pizza and it was good','what is your favourite food?'):
            self.assertEqual('',banter.meant(own,talk),own)
        self.assertEqual('',banter.meant('he is nice',[]))

    def test_a_name_in_a_quote_and_who_brought_it_up(self):
        import banter
        talk = [dict(role='user',content='the new series, and especially bramwel, because he said "Tom, your a pilot"'),dict(role='assistant',content='Wait, did Bramwell really say that?')]
        self.assertIn('means Bramwell',banter.meant('yeah, but he is nice tho. A ncie man',talk))
        talk += [dict(role='user',content='he is nice'),dict(role='assistant',content='You mean Victor Crane? He is bitter.')]
        self.assertIn('You brought up Victor Crane',banter.meant('why did we bring up crane when we talk about bramwel?',talk))
        self.assertIn('You brought up Victor Crane',banter.meant('you did mention victor crane',talk))
        self.assertNotIn('You brought up',banter.meant('why did we talk about bramwell?',[dict(role='user',content='i like bramwell'),*talk]))

if __name__=='__main__': unittest.main()
