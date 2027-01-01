"""The parts that came from outside: subjects, cards, the transcript of a practice, the talks and the Twitch reader. All offline."""
import conftest,asyncio,json,pathlib,random,subprocess,sys,tempfile,unittest
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock,patch
import banter,conversation,guard,lookup,media_cards,practice,recollect,show_plan,stage,tool_policy,window,twitch_reader
from catalogue5 import candidates
HERE = pathlib.Path(__file__).parent
TOOL = HERE.parents[1]/'Tools/show-check/check_show.py'
if not TOOL.exists(): TOOL = HERE.parents[2]/'show-check/check_show.py'

class Subjects(unittest.IsolatedAsyncioTestCase):
    def test_the_list_itself(self):
        import check_subjects
        check_subjects.check(json.loads((HERE.parent/'Source/python/subjects.json').read_text('utf-8')))
    async def test_half_of_a_show_comes_from_the_list(self):
        listed = {t for n in show_plan.SEGMENTS for t,_ in candidates(n,random.Random(1))}
        fits = {show_plan.fit(t) for t in listed}
        ok = AsyncMock(return_value=True)
        got = await show_plan.write(AsyncMock(return_value='{}'),ok,rng=random.Random(4))
        for name in ('chatting','ranking','story','vote','convince'):
            n = sum(s in fits for s in got[name]); self.assertTrue(1<=n<=3,(name,n,got[name])); self.assertGreater(len(got[name]),n)
        past = [s for v in got.values() for s in v if s in fits]
        again = await show_plan.write(AsyncMock(return_value='{}'),ok,past,rng=random.Random(4))
        self.assertFalse(set(past)&{s for v in again.values() for s in v})
    async def test_every_check_still_counts(self):
        got = await show_plan.write(AsyncMock(return_value='{}'),AsyncMock(return_value=False),rng=random.Random(4))
        built = {s for v in show_plan.BUILT_IN.values() for s in v}
        self.assertLessEqual({s for v in got.values() for s in v},built)

REAL = [('i feel bad for harry','i feel bad for my sister'),('that scene made me cry','my mom made me cry'),('i hate that villain','i hate myself'),('the ending of that film was so sad','i am so sad today'),('that referee robbed our team in the match and i was so angry','i got fired'),
    ('she lost her dad in the film','my dad died and i cant even watch a movie'),('the character is so lonely','i feel so lonely'),('this song makes me sad','this song reminds me of my dad who died'),('i feel so sorry for jack in titanic','i feel bad for what i said to him')]
class StoryOrLife(unittest.IsolatedAsyncioTestCase):
    """Whose feeling is it? Pity for somebody in a book is talk, and Robin's own life always counts."""
    def setUp(self): recollect.clear(); recollect._light.clear()
    tearDown = setUp
    def test_pairs(self):
        for tale,life in REAL:
            self.assertFalse(recollect.grave(tale),tale); self.assertTrue(recollect.grave(life),life); self.assertFalse(recollect.open_talk(life),life); self.assertTrue(recollect.open_talk(tale),tale)
        self.assertFalse(recollect.open_talk('that scene made me cry but dont tell anyone'))
    def test_it_ends_with_another_subject(self):
        for new in ('what do you think about the die hard movies?','i love spaghetti and meatballs','what is your favourite season?'):
            recollect.clear(); self.assertTrue(recollect.heard('Robin','my boss yelled at me in front of everyone',False)); self.assertTrue(recollect.heard('Robin','i just stood there',False)); self.assertFalse(recollect.heard('Robin',new,False),new)
        recollect.clear(); recollect.heard('Robin','my dad died last week',False)
        for more in ('i really miss him','what do you think about it?','i love him so much'): self.assertTrue(recollect.heard('Robin',more,False),more)
    async def test_the_brain_looks_only_when_it_is_not_clear(self):
        for said,want,asked in (('a story',False,1),('not clear',True,1),('own life',True,1)):
            recollect.clear(); recollect._light.clear(); recollect.heard('Robin','tell me about harry potter',False)
            with patch.object(stage,'ask',AsyncMock(return_value=json.dumps(dict(who=said)))) as ask:
                await recollect.look('i was so sad when dobby died','He is a wizard.'); self.assertEqual(ask.await_count,asked); self.assertEqual(recollect.grave('i was so sad when dobby died'),want,said)
                await recollect.look('my sister is in the hospital','He is a wizard.'); await recollect.look('nice weather','Yes.'); self.assertEqual(ask.await_count,asked)
    def test_no_assistant_and_no_therapist(self):
        alone = lambda s:bool(banter.ALONE_WITH_IT.search(s) and not banter.BESIDE.search(s))
        for s,bad in (("You're just sitting here, waiting for someone to care.",True),("It's quiet now. You're alone with your thoughts.",True),("You're scared to say the wrong thing.",False),("You deserve better than that.",False),("I'm glad you told me.",False)): self.assertEqual(alone(s),bad,s)
        for s in ("I don't have personal opinions, but they are popular.",'As an AI, I can not say.',"I don't really have a favourite."): self.assertTrue(banter.ASSISTANT.search(s),s)
        for s in ('Does it make you feel heavier to see him struggle?','I hear you. It is heavy to witness that.',"That's a start.",'How does that feel?'): self.assertTrue(banter.THERAPY.search(s),s)
        for s in ("I don't have a good answer to that.",'That was unfair of them.','What did they say to you?'): self.assertFalse(banter.ASSISTANT.search(s) or banter.THERAPY.search(s),s)

class RoundThree(unittest.IsolatedAsyncioTestCase):
    """Cards about films and books as source text, and two small tie-breakers. She must run without all of it."""
    def test_a_title_counts_only_when_it_is_meant(self):
        for t,want in (('what do you think about toy story?','Toy Story'),('i watched shrek again','Shrek'),('what is finding nemo about?','Finding Nemo'),('i love the office series','The Office'),('have you read the hobbit book?','The Hobbit'),('what is the matrix about?','The Matrix')): self.assertEqual((media_cards.about(t) or {}).get('title'),want,t)
        for t in ('the office is cold today','i feel bad today','my friends came over','toy story is very loud','frozen pizza is great','i feel up today','what is the paper lighthouse about?'): self.assertIsNone(media_cards.about(t),t)
    def test_no_ending_unless_it_was_asked(self):
        a,b = media_cards.about('what is toy story about?'),media_cards.about('how does toy story end?'); self.assertNotIn('spoiler',a); self.assertIn('Do not tell how it ends',media_cards.note(a)); self.assertTrue(b['spoiler']); self.assertIn(b['spoiler'],media_cards.note(b))
    async def test_at_home_a_card_saves_the_search(self):
        lookup._full[:] = ['',0.,'']
        with patch.object(stage,'ask',AsyncMock()) as ask,patch.object(tool_policy,'run',AsyncMock()) as web:
            self.assertIn('Finding Nemo',await lookup.home('i forgot what finding nemo is about')); self.assertIn('How it ends',await lookup.home('how does it end?'))
            self.assertIn('Shrek',await lookup.home('i watched shrek again')); self.assertEqual(await lookup.home('the office is cold today'),'')
            ask.assert_not_awaited(); web.assert_not_awaited()
    def test_tie_breakers_only_count_and_never_stop_anything(self):
        import director
        with patch.object(director,'_repeats',None): self.assertEqual(director._weak('Anything at all.'),0); director._heard('x')
        with patch.object(director,'_repeats',SimpleNamespaceBroken()): self.assertEqual(director._weak('Anything at all.'),0); director._heard('x')
        with patch.object(director,'_repeats',director.RepeatGuard()): director._heard('The lamp wants to be a moon tonight.'); self.assertGreater(director._weak('The lamp wants to be a moon tonight.'),director._weak('I like quiet mornings.'))
    def test_the_judge_of_round_three(self):
        r = subprocess.run([sys.executable,'-B','test_private.py'],cwd=HERE/'talks40r3',capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=50); self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-500:])
class SimpleNamespaceBroken:
    def __getattr__(self,name): raise RuntimeError(name)

class Quotes(unittest.TestCase):
    def test_a_show_never_hears_a_line_from_home(self):
        import truth
        conversation.clear(); banter.SAID.append('Your secret cake is in the blue box.'); conversation._put(conversation.Line('Maya','Hello chat.',1.))
        with patch.object(stage,'live',return_value=True): self.assertEqual(truth.hers(),['Hello chat.'])
        with patch.object(stage,'live',return_value=False): self.assertIn('Your secret cake is in the blue box.',truth.hers())
        banter.SAID.clear(); conversation.clear()

class Lookup(unittest.IsolatedAsyncioTestCase):
    def setUp(self): lookup._seen.clear(); lookup._last[0] = ''; lookup._full[:] = ['',0.,'']
    async def ask(self,text,name,kind='film',asked='',rows=(dict(title='Die Hard 2',site='a.org',text='John McClane fights at Dulles airport on Christmas Eve.'),),**k):
        self.web = AsyncMock(return_value=list(rows),**k)
        with patch.object(stage,'ask',AsyncMock(return_value=json.dumps(dict(name=name,kind=kind,asked=asked)))),patch.object(tool_policy,'run',self.web): return await lookup.home(text)
    async def test_what_it_looks_up(self):
        self.assertIn('Dulles',await self.ask('second one, but i cant remember it','Die Hard 2')); self.assertEqual(self.web.await_args.args,('web_search','Die Hard 2 film plot summary')); self.assertTrue(self.web.await_args.kwargs['home'])
        await self.ask('who was the bad guy in it?','Die Hard',asked='villain'); self.assertEqual(self.web.await_args.args[1],'Die Hard 2 film villain')
        for text,name,kind in (('i love spaghetti','x','film'),('i cant remember what my sister told me','x','film'),('who was that?','Anna','private')): self.assertEqual(await self.ask(text,name,kind),''); self.web.assert_not_awaited()
    async def test_nothing_found_is_said_honestly(self):
        self.assertEqual(await self.ask('what was the paper lighthouse about?','The Paper Lighthouse',rows=()),lookup.UNSURE); self.setUp()
        self.assertEqual(await self.ask('what was the paper lighthouse about?','The Paper Lighthouse',side_effect=tool_policy.Refused('too often')),lookup.UNSURE)
    def test_a_name_from_nowhere(self):
        note = 'You just looked up "Die Hard 2". John McClane fights Colonel Stuart.'
        self.assertEqual(lookup.strange('The bad guy was Hans Gruber.',note,[]),'Hans'); self.assertEqual(lookup.strange('It was Colonel Stuart, and Robin forgot it.',note,[]),'')
    def test_the_limit_at_home_is_its_own(self):
        with patch.object(tool_policy,'on',return_value=True),patch.object(stage,'live',return_value=False):
            tool_policy._home.clear(); self.assertTrue(tool_policy.left_home(100.)); tool_policy._home.extend([100.]*30); self.assertFalse(tool_policy.left_home(200.)); self.assertTrue(tool_policy.left_home(4000.)); tool_policy._home.clear()
        with patch.object(stage,'live',return_value=True): self.assertFalse(tool_policy.left_home(100.))

class Cards(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.sent = []
        async def out(kind,data): self.sent.append((kind,data))
        for p in (patch.object(window,'_to_viewers',out),patch.object(window,'watchers',{1}),patch.object(window,'_loop',asyncio.get_running_loop()),patch.object(stage,'private',False),patch.object(stage,'_silent',0.),patch.dict(window.overlay,cards=True),patch.object(stage,'bad',lambda t:'')):
            p.start(); self.addCleanup(p.stop)
    async def settle(self): await asyncio.sleep(.03); got,self.sent[:] = list(self.sent),[]; return got
    async def test_only_checked_things_get_there(self):
        self.assertTrue(window.public_card('follow','VioletComet')); self.assertTrue(window.public_card('follower_goal',current=5,target=10,label='Art night'))
        for bad in (dict(kind='chat',name='x'),dict(kind='follower_goal',current=1,target=0),dict(kind='follower_goal',current=True,target=5),dict(kind='follower_goal',current=-1,target=5),dict(kind='follow',name='')): self.assertFalse(window.public_card(**bad),bad)
        got = await self.settle(); self.assertEqual([k for k,_ in got],['publicCard']*2); self.assertEqual(set(got[0][1]),{'kind','name','test'})
    async def test_nothing_in_private_practice_or_when_off(self):
        with patch.object(stage,'private',True): self.assertFalse(window.public_card('follow','VioletComet'))
        with patch.object(practice,'now',NS()): self.assertFalse(window.public_card('follow','VioletComet'))
        with patch.dict(window.overlay,cards=False): self.assertFalse(window.public_card('follow','VioletComet'))
        self.assertEqual(await self.settle(),[])
    async def test_a_stop_and_privacy_clear_them(self):
        stage.hush(5); self.assertIn(('publicCard',dict(hide=True)),await self.settle())
        guard._no_cards(); self.assertIn(('publicCard',dict(hide=True)),await self.settle())
        with patch.object(window,'clear_cards',side_effect=RuntimeError): stage.hush(5); guard._no_cards()

class Paper(unittest.TestCase):
    def tearDown(self): practice.end(); conversation.clear()
    def test_only_on_request_and_the_tool_can_read_it(self):
        with tempfile.TemporaryDirectory() as d:
            p = practice.begin(viewers=True); f = pathlib.Path(d)/'a.jsonl'
            say = lambda who,text: conversation._put(conversation.Line(who,text,p.began+len(conversation.lines)*4))
            say('Robin','not written'); self.assertFalse(f.exists())
            p.paper = f; say('Robin','Pick a subject.'); say('Mossy','which kite wins'); say('Maya','The red kite wins.')
            rows = [json.loads(x) for x in f.read_text('utf-8').splitlines()]
            self.assertEqual([(r['speaker'],r['simulated']) for r in rows],[('robin',False),('viewer',True),('maya',False)])
            r = subprocess.run([sys.executable,'-I',str(TOOL),str(f)],capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=30); self.assertEqual(r.returncode,0,r.stderr[-300:])
            practice.end(); say('Maya','after it'); self.assertEqual(len(f.read_text('utf-8').splitlines()),3)

class Talks(unittest.TestCase):
    def test_the_judge_knows_good_from_bad(self):
        r = subprocess.run([sys.executable,'-B',str(HERE/'talks40/test_talks.py')],cwd=HERE/'talks40',capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=50); self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-600:])

class Reader(unittest.TestCase):
    def test_against_a_server_of_its_own(self):
        r = subprocess.run([sys.executable,'-B','twitch_local.py'],cwd=HERE,env={**__import__('os').environ,'PYTHONPATH':str(HERE.parent/'Source/python')},capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=55); self.assertEqual(r.returncode,0,(r.stdout+r.stderr)[-900:])
    def test_a_full_queue_drops_the_oldest(self):
        r,q = twitch_reader.Reader('abc','1'),asyncio.Queue(2)
        for i in range(4): r._notification(dict(metadata=dict(message_id=str(i)),payload=dict(subscription=dict(type='channel.follow'),event=dict(broadcaster_user_id='1',user_name=f'v{i}'))),q)
        self.assertEqual([q.get_nowait().name for _ in range(2)],['v2','v3'])
    def test_nothing_of_maya_starts_it(self):
        for f in [*(HERE.parent/'Source').rglob('*.py'),*(HERE.parent/'Brain').rglob('*.py')]:
            if f.name!='twitch_reader.py' and 'gods-eye' not in str(f): self.assertNotIn('twitch_reader',f.read_text('utf-8',errors='ignore'),f)
if __name__=='__main__': unittest.main()
