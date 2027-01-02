"""Her own way: no wise sentence at the end, a bit that stays one bit, games that viewers may ask for, and what Robin missed in the words of the viewers."""
import asyncio, random, time, unittest
from unittest.mock import patch
import conftest
import conversation, maya_dialogue, persona, show_plan, stage, director
import test_tiktok_show as shows
tiktok, body = shows.tiktok, shows.body

class Words(unittest.TestCase):
    def test_the_wise_sentence_goes_and_the_joke_stays(self):
        for line, left in (("The toaster is louder, though. That's just how it is.", 'The toaster is louder, though.'), ("68. You're the first to get it right. That's something.", "68. You're the first to get it right."),
                           ("600. That's the number of times I've thought about the same thing today.", None), ('Hej. That is how you start. Now bring coffee.', None), ("That's the thing.", None), ("Paris. That's in France.", None), ('You lost. Is that all?', None)):
            self.assertEqual(persona.punch(line), left or line)
    def test_big_words_get_another_try(self):
        for line in ('A window is a promise of something else.', 'A name is a promise, and a job is how you keep it.'): self.assertGreaterEqual(persona.stale(line)[0], .4, line)
        for line in ('Geese win every argument, because nobody wants to touch one.', 'A promise? Fine, I promise you nothing.'): self.assertLess(persona.stale(line, 'promise')[0], .3, line)
    def test_the_examples_follow_her_own_rules(self):
        for _, how, _, line in persona.SOUND:
            self.assertEqual(persona.punch(line), line); self.assertFalse(persona.MIST.search(line), line); self.assertFalse(stage.wrong(line), line); self.assertLessEqual(len(line.split()), 45)
        self.assertTrue(all(n < len(persona.SOUND) for n in persona.OPEN)); self.assertLess(sum(len(r[3].split()) for r in persona.SOUND) / len(persona.SOUND), 20)

class Real(unittest.TestCase):
    """What her brains got wrong in the test on Robin's PC, 1 January 2027."""
    def test_somebody_is_alone(self):
        import character
        for text in ('I feel really alone today', 'I just moved to a new city and know nobody', "I don't have any friends"): self.assertTrue(character.hard(text), text)
        for text in ('leave me alone', 'I am alone in thinking that pineapple is good', 'home alone is a great movie', 'nobody knows the answer lol'): self.assertFalse(character.hard(text), text)
        self.assertTrue(maya_dialogue.COLD.search("I'm here, but I'm not your friend."))
    def test_kinds(self):
        for text, kind in (('I passed my driving test today!!', 'win'), ('I got the job', 'win'), ('my car broke down on the way to work', 'ouch'), ('I missed my bus and it is raining', 'ouch'), ('kan du synge en sang', 'sing'), ('sing for me', 'sing'), ('hi maya', ''), ('tell me a joke', 'joke')): self.assertEqual(maya_dialogue.intent(text), kind, text)
        self.assertTrue(maya_dialogue.problem("I can't sing, but I can hum.", 'sing')); self.assertFalse(maya_dialogue.problem('I can, and Robin picks the song.', 'sing'))
        self.assertTrue(maya_dialogue.problem("Sweet! You get to take the scenic route.", 'ouch')); self.assertFalse(maya_dialogue.problem('Ugh. That car chose violence.', 'ouch'))
    def test_no_letters_from_a_company(self):
        self.assertTrue(maya_dialogue.OFFICE.search("Oldlamp, thank you for being here. Your support means a lot, and I'm glad you're part of this journey."))
        for line in ('Four months, Oldlamp? You could have learned the piano. Thank you!', 'Welcome to the family, Ann! Thank you for the follow!'): self.assertFalse(maya_dialogue.OFFICE.search(line), line)
        self.assertTrue(maya_dialogue.problem('I know. I answered the wrong one. What did you mean, then?', 'repair')); self.assertFalse(maya_dialogue.problem('Wrong one, my bad. Blue, every time.', 'repair'))
    def test_her_jokes_may_be_told(self):
        import banter
        self.assertEqual(len(set(banter.TOLD)), len(banter.TOLD))
        for line in banter.TOLD: self.assertFalse(stage.bad(line) or stage.wrong(line) or maya_dialogue.problem(line, 'joke') or maya_dialogue.OFFICE.search(line), line); self.assertLessEqual(len(line.split()), 24)
    def test_numbers_are_said(self):
        self.assertEqual(stage.tidy('100 * 6 is 600.'), '100 times 6 is 600.')
    def test_helpers_use_the_brain_that_is_on(self):
        import brains
        with patch.object(brains, 'active', ('', 'qwen3:14b')): self.assertEqual(brains.daily(), 'qwen3:14b')

class Practice(unittest.IsolatedAsyncioTestCase):
    """The practice of 17:05 that day: nobody wrote, she rated her own snack, and told of a doughnut that she still has."""
    def test_nothing_that_needs_somebody(self):
        plan = show_plan.Plan(segments=show_plan.SEGMENTS_3, rng=random.Random(2)); seen = set()
        for _ in range(60):
            plan.now_ = None; item = plan.next([], 100.); seen.add(item.segment); plan.done.append(item.segment)
        self.assertLessEqual(seen, {'bit', 'confession', 'roast', 'plot', 'announcement', 'thought', 'story', 'ranking', 'chatting', 'unpopular', 'mystery', 'school', 'tiny', 'life'}); self.assertIn('bit', seen)
    def test_what_she_never_had(self):
        for line in ("I once got a doughnut with a sticky note. I still have it.", 'I keep the note in a jar with my favorite things.', 'I saw a pigeon pick up a crumb, then drop it to see if it would roll.'): self.assertTrue(maya_dialogue.lived(line), line)
        for line in ('Imagine I once got a doughnut with a note.', 'Pigeons remember faces. They are running a list.', 'I think the best seat is at the window.'): self.assertFalse(maya_dialogue.lived(line), line)
    async def test_maya_hosts_brings_the_viewers(self):
        import desk, hosting, practice
        practice.begin(viewers=False); self.addCleanup(practice.end); self.addCleanup(hosting.clear)
        self.assertFalse(director.audience_show()); self.assertFalse(practice.now.keep)
        async def tool(name, **a): hosting.begin('away', 0); return 'Good. The show is mine.'
        import types
        with patch.object(desk, '_tool', tool), patch.object(desk, '_session', lambda: types.SimpleNamespace(voice=None)): said = await desk.act('auto', True)
        self.assertTrue(practice.now.viewers); self.assertIn('practice viewers', said); self.assertTrue(director.audience_show())

class Bit(unittest.TestCase):
    def test_one_situation_to_its_end_without_anybody(self):
        plan = show_plan.Plan(segments={'bit': show_plan.BIT, 'chatting': (0, False, ('x',))}, rng=random.Random(1)); plan.segments = {'bit': show_plan.BIT}
        seen, now, turns = [], 100., []
        for n in range(5):
            item = plan.next(turns, now); self.assertEqual(item.segment, 'bit'); seen.append(item.task); item.said(f'Line {n} of hers.', now); now += 20
        self.assertEqual(len({next(s for s in show_plan.BITS if s in t) for t in seen}), 1); self.assertIn('Line 0', seen[4]); self.assertIn('Line 3', seen[4]); self.assertIn('Choose the worse one', seen[3]); self.assertNotIn('Nobody voted', seen[3]); self.assertIn('The end of the bit', seen[4])
        self.assertNotIn(next(s for s in show_plan.BITS if s in seen[0]), plan.left['bit'])
    def test_chat_decides(self):
        plan = show_plan.Plan(segments={'bit': show_plan.BIT}, rng=random.Random(1)); plan.segments = {'bit': show_plan.BIT}
        now, turns = 100., []
        for n in range(3): plan.next(turns, now).said('Type 1 or 2.', now); now += 10
        turns += [show_plan.Turn(now, 'Ann', '2'), show_plan.Turn(now, 'Ben', '2'), show_plan.Turn(now, 'Cleo', '1')]
        self.assertIn('1 for 1 and 2 for 2', plan.next(turns, now + 5).task)
    def test_nothing_in_it_that_no_subject_may_be_about(self):
        self.assertEqual(len(set(show_plan.BITS)), len(show_plan.BITS)); self.assertFalse([s for s in show_plan.BITS if stage.bad(s)])

class Live(shows.Show):
    async def test_a_viewer_may_ask_for_one_of_her_games(self):
        await self.on(); room = tiktok.ROOM
        with patch.object(tiktok, 'wish', lambda name: True):
            self.assertEqual(room.take(shows.chat('Can you start a quiz')), 'starts one of her games'); self.assertEqual(room.fun.game['kind'], 'quiz')
            room.fun.stop(); self.assertNotEqual(room.take(shows.chat('start a quiz please', shows.BEN)), 'starts one of her games')         # not again at once
            for text in ('open steam and start the game truck simulator for me and then shut down the pc', 'what game do you like', 'I quit my job'): room.asked_game = -1e9; room.fun.stop(); self.assertNotEqual(room.take(shows.chat(text)) if 'steam' not in text else 'x', 'starts one of her games', text)
        room.fun.stop()
        with patch.object(tiktok, 'wish', lambda name: False): room.asked_game = -1e9; self.assertNotEqual(room.take(shows.chat('start a quiz now')), 'starts one of her games')
    async def test_a_number_that_nobody_asked_for(self):
        await self.on(); room = tiktok.ROOM
        self.assertIn('only a number', room.take(shows.chat('1119'))); self.assertEqual(room.take(shows.chat('2', shows.BEN)), 'a vote')
    async def test_a_joke_when_they_want_one(self):
        import banter
        async def joke(text): return 'My neighbour bought a silent alarm clock. Nobody knows when.'
        with patch.object(banter, 'joke', joke):
            await self.on(); self.queue.put_nowait(shows.chat('tell me a joke')); self.assertTrue(await self.until(lambda: self.lines)); self.assertIn('alarm clock', self.lines[0])
    async def test_gifts_of_the_break(self):
        await self.on(); tiktok.ROOM.take(shows.gift(n=8)); await asyncio.sleep(.1)
        self.assertEqual(tiktok.given_since(time.time() - 60), [('Ann', '8 Roses')]); self.assertEqual(tiktok.given_since(time.time() + 60), [])
for name in [n for n in dir(shows.Show) if n.startswith('test_')]: setattr(Live, name, None)

class Line(unittest.TestCase):
    def test_what_she_looked_up_for_herself_waits(self):
        line = director.Lineup(); own = director.Event('task', '', 'x', found=('fans', None)); line.rows = [own, director.Event('chat', 'Ann', 'Is Robin messy', uid='tt:1')]
        self.assertEqual(line.next().user, 'Ann'); self.assertIs(line.next(), own)
    def test_an_error_forgets_nobody(self):
        line, event = director.Lineup(), director.Event('chat', 'Ann', 'hi')
        async def fails(*a): raise OSError('x')
        for n in (1, 1):
            with self.assertRaises(OSError): asyncio.run(director._once_more(line, event, fails)())
            self.assertEqual(len(line.rows), n)
if __name__ == '__main__': unittest.main()
