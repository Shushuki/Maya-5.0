"""Maya hosts alone, tells long stories, does not repeat an idea, and looks things up carefully. Pretend brain, invented people."""
import asyncio
import json
import time
import types
import unittest
from unittest.mock import AsyncMock,patch
import conftest
import engine,hosting,main,places,research,same_idea,stage,story,tool_policy

def turn(who,text): return types.SimpleNamespace(who=who,text=text,at=time.monotonic())
PLAN = dict(title='The Stubborn Kettle',people=[dict(name='Orla',what='a baker who counts spoons')],place='a bakery with one crooked window',want='Orla wants a kettle that does not whistle',
    beats=['Orla buys a kettle at the flea market from a man with one glove.','The kettle whistles a tune that the whole street knows.','The neighbours come in and ask for the second verse.'],twist='The man with one glove wrote the tune himself.',callback='the glove',ending='Orla keeps the kettle and sells tickets for breakfast.')

class Words(unittest.TestCase):
    def tearDown(self): hosting.clear(); story.clear()
    def test_hosting(self):
        for s,want in {'take over for five minutes':('away',5),"entertain chat while i'm away":('away',0),"you're in charge until i come back":('away',0),'maya, the stream is yours':('away',0),'keep me company while i play the racing game':('play',0),'let me concentrate for ten minutes':('focus',10),'brb':('away',0)}.items():
            self.assertEqual(hosting.parse(s,True),want,s)
        for s in ('should you take over the world','how do i take over a show',"don't take over",'what happened to the kettle',"i'm back",'did i miss something'): self.assertIsNone(hosting.parse(s,True),s)
        hosting.begin(); self.assertEqual(hosting.parse("hey maya, i'm back",True),('back',0)); self.assertEqual(hosting.parse('what did i miss',True),('missed',0))
        self.assertIsNone(hosting.parse('my back hurts',True))
    def test_the_way_people_say_it(self):
        for s,want in {"take over for a bit, i'm going to get some food and i'll be back in a few minutes":('away',0),"i need to take the dog out, you're in charge maya, don't scare them":('away',0),"brb, phone's ringing":('away',0),
                "ok chat i'm hungry so i'll be right back":('away',0),"maya, take over for ten minutes, i have to help my mom":('away',10),"i have to answer the door, talk to chat for me please":('away',0),"don't worry guys, i'll be right back":('away',0),
                "Can you take over, I really need a coffee?":('away',0)}.items(): self.assertEqual(hosting.parse(s,True),want,s)
        for s in ("don't take over, i'll be quick","i'm not going away, i just need water","he said, take over","if i leave, you're in charge","what would you do, take over?","take over and open notepad","yesterday i told her, take over",
                "i'm going to get some food","i went to the shop, the milk was gone","i will never say you're in charge, sorry","we should take over the world, you and me"): self.assertIsNone(hosting.parse(s,True),s)
        self.assertIsNone(hosting.parse("brb, phone's ringing",False)); hosting.begin()
        for s in ("ok i'm back, what did i miss?","back! did anything happen?","i'm back and the noodles were hot","hey guys, i'm back"): self.assertEqual(hosting.parse(s,True),('back',0),s)
        for s in ('my back hurts, i sat too long','back in school, everything was easier'): self.assertIsNone(hosting.parse(s,True),s)
    def test_afk_and_back_as_people_say_them(self):
        for s in ("I am going afk","i am going afk","I'm going afk","Im going afk","I am afk","going afk","afk","I am stepping away","I need to go afk","I have to go afk","I'll be afk","I will be afk","gonna go afk","I am gonna go afk"):
            self.assertEqual(hosting.parse(s,True),('away',0),s)
        self.assertIsNone(hosting.parse("I am going afk",False))
        self.assertIsNone(hosting.parse("don't go afk",True))
        hosting.begin()
        for s in ("Im back","I'm back","I am back","im back","ok im back","I am here"):
            self.assertEqual(hosting.parse(s,True),('back',0),s)
    def test_recap_keeps_the_real_order(self):
        rows = [turn('Pixelina','I pressed the wrong button.'),turn('','Forty hours is a trap.'),turn('Mossy','Do you prefer rain or snow?')]
        said = hosting.in_order(rows)
        self.assertLess(said.index('Pixelina'),said.index('Mossy'))
        self.assertIn('wrong button',said)
        self.assertIn('rain or snow',said)
    def test_stories(self):
        for s,want in {'tell me a ten minute story about a lighthouse':('new','a lighthouse',10),'tell chat a story':('new','',story.USUAL),'maya, make up a long story about two geese':('new','two geese',8)}.items(): self.assertEqual(story.parse(s,True),want,s)
        for s in ('what is the story with the lamp','stop the story','go on','i read a story about geese'): self.assertIsNone(story.parse(s,True),s)
        story.begin(PLAN); self.assertEqual(story.parse('stop the story',True)[0],'stop'); self.assertEqual(story.parse('go on with the story',True)[0],'on'); self.assertEqual(story.parse('skip to the end',True)[0],'end')
    def test_time_runs_out(self):
        a = hosting.begin('away',1); self.assertFalse(a.over()); a.until = time.monotonic()-1; self.assertTrue(a.over())
        self.assertTrue(hosting.away()); hosting.begin('focus'); self.assertTrue(hosting.quiet()); self.assertFalse(hosting.away())
    def test_nobody_wrote(self):
        hosting.begin()
        for s in ('Someone in chat just asked about geese.','Good question, chat.','I see a message here.'): self.assertTrue(hosting.wrong(s,False),s); self.assertFalse(hosting.wrong(s,True),s)
        self.assertFalse(hosting.wrong('Geese walk as if they own the park.',False))
    def test_nothing_invented_about_robin(self):
        hosting.begin()
        for s in ('Robin left the fridge open.',"Look at that folder named holiday, it's a mess.",'Robin always eats the last slice.','I bought a lamp. Robin forgot the soup again.'): self.assertTrue(hosting.invented(s),s)
        for s in ('Robin left me in charge, so the rules are mine now.','Robin left me the show.','Picture this: Robin left a goose in charge.','Every kitchen has one drawer that nobody opens.'): self.assertFalse(hosting.invented(s),s)
        self.assertFalse(hosting.invented('Robin bought an ugly lamp today.','i bought a really ugly lamp today'))
        hosting.clear(); self.assertFalse(hosting.invented('Robin left the fridge open.'))

class Recap(unittest.IsolatedAsyncioTestCase):
    def setUp(self): self.alone = hosting.begin(); self.addCleanup(hosting.clear)
    async def recap(self,rows,parts):
        return await hosting.recap(self.alone,rows,AsyncMock(return_value=json.dumps(dict(parts=parts))),lambda topic,near:True)
    async def test_in_order_with_names(self):
        out = await self.recap([turn('','Geese walk as if they own the park.'),turn('Tuva_9','what about swans, they are worse'),turn('','Swans are geese with a lawyer.'),turn('','Now, about soup in a bread bowl.'),turn('','You eat the plate, that is power.'),turn('','I stand by that, honestly.')],[dict(number=4,topic='soup in a bread bowl'),dict(number=2,topic='swans being worse')])
        self.assertLess(out.index('swans'),out.index('soup')); self.assertIn('Tuva_9 wrote about',out); self.assertNotIn('Nobody',out)
    async def test_whole_sentences(self):
        rows = [turn('',f'Thought number {n} is about soup and bread.') for n in range(20)]
        out = await self.recap(rows,[dict(number=1,topic='the box is holding its breath'),dict(number=5,topic='you paint it or leave it'),dict(number=9,topic='why soup needs a lid'),dict(number=13,topic='the most suspicious vegetables'),dict(number=17,topic='a clock tower that was late on purpose')])
        for s in ('about how the box is','about how you paint','about why soup needs','about the most suspicious','about a clock tower that was'): self.assertIn(s,out)
    def test_a_beginning(self):
        import flow
        for s in ("It's like the box is holding its breath.",'And when it finally gets taken, it sighs.','They never come back.','This is how it ends.'): self.assertTrue(flow.middle(s),s)
        for s in ('Soup in bread is a scam.','It bothers me that spoons are round.','I counted the spoons again.','What is a sandwich, really?','Chat, pick one.','That one drawer in every kitchen scares me.'): self.assertFalse(flow.middle(s),s)
    def test_alone_she_tries_again_soon(self):
        import flow
        f = flow.Flow(); f.alone = True
        for n in range(3): f.failed('start'); self.assertLessEqual(f.gap,6)
        f.failed('start'); f.failed('start'); self.assertLessEqual(f.gap,20)
        f.after('start','Which is better, a spoon or a fork?',flow.Look(quiet=999)); self.assertLessEqual(f.gap,20)
    async def test_nobody_there(self):
        rows = [turn('','Somebody asked about geese, I think.')]+[turn('',f'Thought number {n} is about soup and bread.') for n in range(5)]
        out = await self.recap(rows,[dict(number=1,topic='what someone wrote in chat'),dict(number=3,topic='soup and bread')])
        self.assertIn('Nobody wrote in chat',out); self.assertNotIn('someone wrote',out); self.assertIn('soup and bread',out)
    async def test_without_a_brain(self):
        out = await hosting.recap(self.alone,[turn('','Geese walk as if they own the park.')]*4,AsyncMock(side_effect=OSError),lambda *a:True)
        self.assertIn('I said 4 things',out); self.assertIn('nobody wrote',out)
        self.assertIn('Nothing happened',await hosting.recap(self.alone,[],AsyncMock(),lambda *a:True))

class Story(unittest.IsolatedAsyncioTestCase):
    def tearDown(self): story.clear()
    async def test_a_plan_that_is_not_whole(self):
        self.assertIsNone(await story.plan(AsyncMock(return_value=json.dumps(dict(PLAN,ending='')))))
        self.assertEqual((await story.plan(AsyncMock(return_value=json.dumps(PLAN))))['title'],PLAN['title'])
    async def test_about_as_long_as_wished(self):
        for minutes in (1,3,10,20):
            tale = story.begin(dict(PLAN,beats=(PLAN['beats']*3)[:story.beats_for(minutes)]),minutes)
            while not tale.done: tale.heard('A piece.',sum(tale.words())/2/2.7)
            self.assertAlmostEqual(tale.spoken/60,minutes,delta=max(.7,minutes*.25))
    async def test_somebody_breaks_in(self):
        tale = story.begin(PLAN,3); tale.heard('Orla bought a kettle from a man with one glove, and it looked at her in a strange way.',24); at = tale.at,tale.half
        tale.cut(); self.assertTrue(tale.broken); self.assertEqual((tale.at,tale.half),at); self.assertIn('Take the story up again',tale.ask()[-1]['content'])
        self.assertIn('Stubborn Kettle',tale.note()); story.end(); self.assertIsNone(story.now); self.assertIn('made it up',story.after()); self.assertIs(story.again(),tale); self.assertEqual(story.after(),'')
    async def test_no_piece_twice(self):
        tale = story.begin(PLAN,3); line = 'Orla bought a kettle from a man with one glove, and it looked at her in a strange way.'
        self.assertFalse(tale.wrong(line)); tale.heard(line,24); self.assertTrue(tale.wrong(line)); self.assertTrue(tale.wrong('Too short.'))

class Ideas(unittest.IsolatedAsyncioTestCase):
    async def test_the_same_point(self):
        said = same_idea.Said()
        for s in ('Geese walk as if they own the park.','Soup in bread means you eat the plate.','Lamps are just indoor moons.'): said.add(s)
        self.assertIn('Geese',await said.again('A goose struts like a landlord.',AsyncMock(return_value='{"new":"geese act like owners","same":1}')))
        for bad in ('{"new":"x","same":0}','{"new":"x","same":99}','nonsense'): self.assertEqual(await said.again('Trains hum.',AsyncMock(return_value=bad)),'')
        self.assertEqual(await said.again('Trains hum.',AsyncMock(side_effect=OSError)),'')

class Look(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        import registry
        if not stage.find("small_talk"): registry.discover()          # the list of words lives in a plugin
    def test_claims(self):
        for s in ('did you know that octopuses have three hearts','fun fact: honey never goes bad in a jar','apparently there is a town with more boats than people'): self.assertTrue(research.claim(s),s)
        for s in ('did you know i can juggle five oranges','did you know that you sound tired','i heard robin is late again','did you know that i have three cats','octopuses are cool'): self.assertFalse(research.claim(s),s)
    async def test_nobody_is_looked_up_however_the_brain_writes_the_name(self):
        for said,words in (('where does lena_plays live?','lena plays home location'),('where does lena_plays live?','lena plays'),('who is @Tuva99 anyway','tuva99'),('where does marten live','marten bergby'),('how old is oskar now','oskar age'),('who is Tuva Lindqvist from Bergby','Tuva Lindqvist Bergby'),('google marten oxholm from the coast','oxholm coast'),('tell me about it','some streamer hometown')):
            with patch.object(stage,'ask',AsyncMock(return_value=json.dumps(dict(query=words,question='What is it?')))): self.assertIsNone(await research.plan(said),(said,words))
        with patch.object(stage,'ask',AsyncMock(return_value=json.dumps(dict(query='Marten Oxholm Bergby',question='Who is it?')))) as brain: self.assertIsNone(await research.plan('look up my old friend Marten Oxholm from Bergby')); brain.assert_not_awaited()
        with patch.object(stage,'ask',AsyncMock(return_value=json.dumps(dict(about='somebody else',query='Marten Oxholm',question='Who is it?')))): self.assertIsNone(await research.plan('look up Marten Oxholm'))
        with patch.object(stage,'ask',AsyncMock(return_value=json.dumps(dict(about='a famous person',query='Marie Curie birth year',question='When was Marie Curie born?')))): self.assertTrue(await research.plan('when was marie curie born'))
        for said,words in (('where does the polar bear live','polar bear habitat'),('where do penguins live','penguins habitat'),('how old is the universe now','age of the universe'),('where does chocolate come from','origin of cocoa'),('look up the recipe from ancient rome','ancient roman recipes')):
            with patch.object(stage,'ask',AsyncMock(return_value=json.dumps(dict(query=words,question=said)))): self.assertEqual((await research.plan(said))[0],words)
    async def test_the_log_never_holds_what_somebody_wrote(self):
        research.LOG.unlink(missing_ok=True)
        with patch.object(stage,'ask',AsyncMock(return_value='{"query":"octopus three hearts","question":"Why do octopuses have three hearts?"}')): self.assertEqual((await research.plan('Tuva_9 says the octopus at the zoo has three hearts'))[0],'octopus three hearts')
        with patch.object(stage,'ask',AsyncMock(return_value='{"query":"octopus three hearts","question":"Why?"}')) as brain:          # called a secret, so it stays here, and no brain is even asked
            self.assertIsNone(await research.plan('Tuva_9 says my secret pet octopus has three hearts')); brain.assert_not_awaited()
        with patch.object(stage,'ask',AsyncMock(return_value='{"query":"robin home address","question":"Where?"}')): self.assertIsNone(await research.plan('where does robin live'))
        text = research.LOG.read_text('utf-8'); self.assertIn('planned / octopus three hearts',text); self.assertIn('refused',text)
        for w in ('Tuva','secret','address','zoo'): self.assertNotIn(w,text)
        self.assertTrue(str(research.LOG).startswith(str(places.LOGS)))

class NeverStuck(unittest.TestCase):
    """A step whose line is refused again and again ends, or she thinks for minutes and says nothing."""
    def test_a_refused_step_ends(self):
        import random,show_plan
        plan = show_plan.Plan(dict(ranking=['forks']),rng=random.Random(3)); seen = []; item = plan.next([],10.); self.assertIn('ranking about this',item.task)
        item.said('My ranking of forks. Third place: the lonely one.',11.); self.assertTrue(plan.running())
        for now in (20.,30.,40.):
            again = plan.next([],now); seen.append(bool(again and 'second place' in again.task.lower())); again and plan.refused(again)
        self.assertEqual(seen,[True,True,False])
    def test_a_refused_beginning_does_not_come_back(self):
        import random,show_plan
        plan = show_plan.Plan(rng=random.Random(5)); had = []
        for n in range(12):
            item = plan.next([],10.+n); self.assertNotIn(item.about,had); had.append(item.about); plan.refused(item)
    def test_the_decided_entry_is_said(self):
        import points
        self.assertEqual(points.entry('The first place in the ranking about forks. You said: "Now the second place: spoons"',['the spoon, it holds soup','In first place: the fork, because it stabs.']),'First place: the fork, because it stabs.')
        self.assertEqual(points.entry('Start a subject by yourself',['a b','c d']),''); self.assertEqual(points.entry('Now the second place, and why.',[]),'')
    def test_no_thing_stands_on_two_places(self):
        import points
        r = lambda a,b,c:points.pieces(json.dumps(dict(third=a,second=b,first=c)),'ranking')
        self.assertEqual(r('Celery (looks like a hollow stalk)','Onion, because it makes you cry','First place: celery looks like a hollow stalk of lies'),[])
        self.assertEqual(len(r('Celery because it is hollow','The onion, it makes you cry','Broccoli is a tree that gave up growing')),2)
        self.assertEqual(points.entry('The first place in the ranking about x.',['a b c','Broccoli (a tree that gave up)']),'First place: Broccoli, a tree that gave up')
    def test_words_about_an_empty_room(self):
        import points
        for s in ("The only thing that knows I'm here.","If no one's listening, maybe I should stop.","Chat's gone quiet. Maybe they're asleep.","I'll keep talking until someone shows up.","I'm waiting for Robin to come back.","The plan is, I'm the only one here.","I need something to happen. Like a door opening, or Robin finally coming back.","And if nothing happens, I'll talk about the weather."): self.assertTrue(points.vague(s,True)[0],s)
        for s in ('A desktop is a table that nobody cleans.','Forks are waiting in a drawer.','A quiet car is the only good car.','People keep dead batteries because throwing them out feels like giving up.'): self.assertFalse(points.vague(s,True)[0],s)

class NobodyAsked(unittest.TestCase):
    def test_a_question_that_was_never_asked(self):
        s = "I asked Robin what a bread bowl soup is, and they didn't know either."
        self.assertTrue(hosting.asked(s,['Soup is warm.','What is your favourite colour?']))
        self.assertFalse(hosting.asked(s,['Robin, what is a bread bowl soup?']))
        for ok in ('I asked myself why forks hide.','Ask Robin about the soup.','Soup is a meal.'): self.assertFalse(hosting.asked(ok,[]),ok)
    def test_a_search_without_an_answer_says_so(self):
        for s in ("I couldn't find anything about that.",'No clear answer. I will not guess.','I looked and found nothing. The internet let me down.',"I don't know, and the web doesn't either."): self.assertTrue(research.kept(s,None),s)
        for s in ("I asked Robin what a bread bowl soup is, and they didn't know either.",'A bread bowl soup is soup in bread.','I found nothing, but it was 12 loaves.'): self.assertFalse(research.kept(s,None),s)
        self.assertTrue(research.kept(research.plain('x',None),None)); self.assertTrue(research.kept(research.plain('x',False),False))

class Page(unittest.TestCase):
    def test_the_look_from_before(self):
        f = places.STATE/'look.json'; self.addCleanup(f.unlink,missing_ok=True); self.assertIsNone(main.look_before())
        f.write_text('{"local":true,"quality":"high","strange":"x","dens":[1]}','utf-8'); self.assertEqual(main.look_before(),dict(local=True,quality='high'))
        self.assertIn('...JSON.parse(localStorage',main.LOOK_SCRIPT%json.dumps(main.look_before()))
        f.write_text('broken','utf-8'); self.assertIsNone(main.look_before())

if __name__=='__main__':
    unittest.main()
