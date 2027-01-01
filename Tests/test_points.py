"""She decides what she wants to say before she says it."""
import asyncio,json,unittest
from unittest.mock import AsyncMock,patch
import conftest
import registry; registry.discover()
import points,director,character,flow,persona

class Points(unittest.TestCase):
    def test_vague_lines_are_seen(self):
        for s in ("Maybe I should just yell. Or maybe the shelf is already yelling.","I'm not sure if I like it. Maybe I should turn it off.","It is like a clock, and it sounds like a train."): self.assertGreater(points.vague(s)[0],.5,s)
        for s in ("People save the last slice because taking it looks greedy.","Maybe umbrellas are too cheap to be missed. People buy a new one instead of asking for the old one."): self.assertEqual(points.vague(s)[0],0,s)
    def test_alone_is_no_subject(self):
        for s in ("I'm still waiting for someone to agree with me.","Seriously, the silence is starting to feel intentional."): self.assertGreater(points.vague(s,True)[0],.6,s)
        self.assertEqual(points.vague("I waited for a tick, but the silence was so heavy that I could lean on it.",True)[0],0)
        s = "No chat, no Robin. Just me and the fan."
        self.assertGreater(points.vague(s,True)[0],.6); self.assertEqual(points.vague(s,False)[0],0)
    def test_the_pieces_come_first(self):
        keys = list(points.shape(director.FORM_3,'thought')['properties'])
        self.assertLess(keys.index('because'),keys.index('line')); self.assertIn('worth',keys)
        self.assertNotIn('claim',director.FORM_3['properties'])          # the shared form stays as it was
    def test_only_whole_pieces(self):
        raw = json.dumps(dict(claim='x',because='y',case='At a party the last slice stays in the box until morning.',line='z'))
        self.assertEqual(points.pieces(raw,'thought'),['At a party the last slice stays in the box until morning.'])
        self.assertEqual(points.pieces(raw,'thought',lambda s:False),[])
        self.assertEqual(points.pieces('{"broken','thought'),[]); self.assertEqual(points.pieces('[1]','thought'),[])
        self.assertEqual(points.pieces(json.dumps(dict(second='a tap that drips all night',first='')),'ranking'),[])
    def test_a_ranking_stays_one(self):
        left = ['a tap that drips all night','the fridge that starts to hum']
        a = points.place('The ranking about x goes on. Now the second place, and why.',left); b = points.place('The first place in the ranking about x.',left)
        self.assertIn('drips',a); self.assertNotIn('hum',a); self.assertIn('hum',b)
        self.assertEqual(points.place('Now the second place, and why.',[]),'Now the second place, and why.')
    def test_cards_for_an_empty_room(self):
        self.assertGreater(len(character.ALONE),6)
        self.assertFalse([c for c in character.ALONE if 'vote' in c or 'nobody writes' in c])
    def test_what_is_left_makes_her_go_on(self):
        f = flow.Flow(); f.alone = True; f.held = True
        n = 0
        for _ in range(300):
            f.beats = 0; n += f.after('start','People save the last slice because taking it looks greedy.',flow.Look())
        self.assertGreater(n,240)

class Early(unittest.IsolatedAsyncioTestCase):
    """While she hosts alone, the next idea is made during the pause."""
    async def asyncSetUp(self):
        self.host = director.Host(director.Lineup(),solo=True); self.addCleanup(self.host.drop); self.asked = []
        async def fresh(what,due=False): self.asked.append(what); return dict(line='A plain thought.',mood='happy',gesture=''),None
        self.host.fresh_idea = fresh; self.host.may = lambda:True; self.host.flow.pick = lambda look:'change'
    async def test_once_per_pause(self):
        look = flow.Look(silent=1.)
        for _ in range(4): self.host.think_early(look); await asyncio.sleep(0)
        self.assertEqual(self.asked,['change']); self.assertEqual(self.host.early[0],'change')
        self.host.drop(); self.assertIsNone(self.host.early)
        self.host.think_early(look); await asyncio.sleep(0); self.assertEqual(len(self.asked),1)        # the same pause
        self.host.ended += 5; self.host.think_early(look); await asyncio.sleep(0); self.assertEqual(len(self.asked),2)
    async def test_not_when_somebody_writes(self):
        for look in (flow.Look(silent=1.,waiting=1),flow.Look(silent=1.,event=True),flow.Look(silent=1.,due=True)): self.host.think_early(look)
        self.host.flow.pick = lambda look:'back'; self.host.think_early(flow.Look(silent=1.))
        await asyncio.sleep(0); self.assertEqual(self.asked,[]); self.assertIsNone(self.host.early)
class Searches(unittest.IsolatedAsyncioTestCase):
    async def test_nothing_personal_goes_out(self):
        import research,tool_policy
        for q in ('grandpa funeral','divorce rate history','why girlfriend leaves'):
            with self.assertRaises(tool_policy.Refused,msg=q): tool_policy.query(q)
        for q in ('blue whale length','heart size of a giraffe','how sleep works','old money coins'): self.assertTrue(tool_policy.query(q))
        with patch.object(research.stage,'ask',AsyncMock(side_effect=AssertionError('the brain was asked'))),patch.object(research,'note'):
            self.assertIsNone(await research.plan('my girlfriend and i broke up last week, why do people break up'))
    async def test_no_search_for_a_made_up_thing(self):
        host = director.Host(director.Lineup(),solo=True)
        with patch.object(director.conversation,'thread',lambda:True),patch.object(host,'may_look',lambda:True):
            self.assertTrue(host.look().look); host.tale = True; self.assertFalse(host.look().look)
class NobodyThere(unittest.TestCase):
    """She has the show alone, and no viewer writes."""
    def test_a_ranking_gets_its_first_place(self):
        import show_plan,random,time
        plan = show_plan.Plan(rng=random.Random(3)); steps = plan.segments['ranking'][2]; now = time.monotonic(); told = []
        item = plan._item('ranking',plan.left['ranking'][0],0,'',(),now)
        for n in range(len(steps)):
            told.append(item.task); now += 20; item.said('A line.',now); item = plan.next([],now)
        self.assertEqual(len(told),len(steps)); self.assertIn('first place',told[-1])
    def test_she_does_not_wait_for_an_answer(self):
        import flow,random
        for nobody,low,high in ((True,0,12),(False,15,30)):
            f = flow.Flow(rng=random.Random(1)); f.alone = True
            for n in range(40):
                f.after('ask','Who takes the top spot?',flow.Look(quiet=20,nobody=nobody)); self.assertTrue(low<=f.gap<=high,(nobody,f.gap))
class Summary(unittest.TestCase):
    def test_a_whole_sentence_gets_a_how(self):
        import hosting
        whole = lambda s:bool(hosting._WHOLE.match(s) or hosting._LATER.match(s))
        for s in ('a chair that only holds clothes is a total failure of design','umbrellas are too proud for the rain','people who clap on planes are the real heroes'): self.assertTrue(whole(s),s)
        for s in ('a dog that thinks it is a cat','the first Tuesday of every month as the Day of the Unfinished Task','ranking bread that wants to be a shoe','a town where nobody owns a clock','how a chair is a heap'): self.assertFalse(whole(s),s)
class KeepItShort(unittest.TestCase):
    def setUp(self): self.addCleanup(setattr,persona,'_short',0.); persona._short = 0.
    def test_the_wish_holds_until_robin_says_otherwise(self):
        for s in ('keep it short please. what do you think about umbrellas','shorter answers please','you talk too much','one sentence only please'):
            persona._short = 0.; persona.heard(s); self.assertTrue(persona.short('and what about boots'),s)
        self.assertEqual(persona.fits('thought','gemma'),'short'); self.assertEqual(persona.fits('story','gemma'),'story'); self.assertFalse(persona.short('explain it properly'))
        persona.heard('you can talk more again'); self.assertFalse(persona.short())
        for s in ('write a song and keep it short','the skirt was too short','he had a short temper'): persona.heard(s); self.assertFalse(persona.short(),s)
    def test_a_long_line_is_cut_at_a_sentence(self):
        self.assertEqual(persona.cut('They break in the wind. That is a design crime, and I would sue every single company that ever sold one of them.','short'),'They break in the wind.')
class Cold(unittest.IsolatedAsyncioTestCase):
    async def test_sad_news_get_an_answer(self):
        import banter,stage
        for s in ("That's what you said.","I see.","You already told me that.","Noted."): self.assertTrue(banter.COLD.match(s),s)
        for s in ("That's what you said, and it still sounds very lonely. Is somebody with her?","It is quiet there now.","I know that feeling of an empty room."): self.assertFalse(banter.COLD.match(s) and '?' in s,s)
        with patch.object(stage,'ask',AsyncMock(side_effect=[json.dumps(dict(line="That's what you said.")),json.dumps(dict(line='She misses it, and nobody can hurry that.'))])):
            self.assertEqual(await banter._true('she just sits in the kitchen and stares',[],None,None,True),'She misses it, and nobody can hurry that.')
class AnotherSubject(unittest.TestCase):
    def test_the_old_one_stays_closed(self):
        import conversation
        old = ['my sister lost her bakery last week','That is a heavy loss.','she just sits in the kitchen and stares']; now = "let's talk about something else, which pizza topping is the worst"
        for s in ("What is the real reason you don't want to talk about the bakery?","You are avoiding it, but fine, olives.","Olives. Your sister would agree."): self.assertTrue(conversation.reopens(s,now,old),s)
        self.assertEqual(conversation.reopens('Pineapple, and I will not discuss it.',now,old),'')
        self.assertEqual(conversation.reopens('Your sister is strong.','she likes tea',old),'')
class InTheStory(unittest.TestCase):
    def test_she_knows_who_is_in_it(self):
        import story,types
        tale = types.SimpleNamespace(told=['It was dark.'],plan=dict(title='The Lamp',people=[dict(name='Odd',what='the keeper')],place='a lighthouse',want='light the lamp.',twist='the lamp is a fish'))
        s = story.Tale.note(tale); self.assertIn('Odd, the keeper',s); self.assertNotIn('fish',s)
if __name__=='__main__': unittest.main()
