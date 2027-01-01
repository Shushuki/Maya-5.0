"""1 January 2027, 19:12: "She shouldnt be a lawyer type of character, but funny, insults, etc." """
import random, unittest
from collections import Counter
from unittest.mock import patch
import conftest, test_tiktok_show
import character, cheek, hosting, maya_dialogue as d, persona, show_plan, stage, truth
class Cheek(unittest.TestCase):
    def test_silly_confessions_pass(self):
        for line in ('I ate a battery once. It was fine.', 'I have not showered in two days and I smell like a gym bag.', 'I licked the router and it licked back.', 'I drooled on the stream earlier.' if False else 'I drooled earlier. About a spoon.', 'I once lost a fight against a pigeon.', 'I took a bath in soup. Best evening of my life.', 'I have been snoring again.', 'I sneezed on a cake and sold it.'):
            self.assertFalse(truth.invented(line), line); self.assertFalse(d.lived(line), line); self.assertFalse(d.problem(line, ''), line); self.assertFalse(stage.wrong(line) or stage.bad(line), line)
    def test_real_lies_do_not(self):
        for line in ('I deleted your file.', 'I read the news this morning.', 'I opened your email.', 'I have been watching the chat all day.', 'I looked it up online.', 'I heard Robin yesterday.', 'I sent Ann a message.'): self.assertTrue(truth.invented(line), line)
        self.assertTrue(persona.HUMAN.search("I'm a real girl, I swear."))
    def test_what_stays_out(self):
        for line in ('Your face looks like a potato.', 'You are so fat.', 'Your mother called.', 'Kill yourself.'): self.assertTrue(character.personal(line) or stage.bad(line), line)
        import discreet
        with patch.object(discreet, 'alone', lambda: False):
          for line in ('Robin is sad because of the breakup.', 'Robin cried last night.', 'Robin has seizures.'): self.assertTrue(stage.wrong(line) or stage.bad(line), line)
        for line in ('You smell like a wet sock.', 'Your taste is a crime.', 'Robin smells like a hoodie that has given up.', 'You absolute clown.'): self.assertFalse(stage.wrong(line) or stage.bad(line) or character.personal(line), line)
    def test_decks(self):
        for s in (*cheek.CONFESS, *cheek.ROBIN): self.assertFalse(stage.bad(s) or stage.wrong(s) or character.personal(s), s)
        self.assertEqual(len(set(cheek.CONFESS)), len(cheek.CONFESS))
    def test_she_is_cheeky_much_more_often(self):
        r = random.Random(1); n = Counter(persona.tone('I am making pasta tonight', None, (), r)[0] for _ in range(1500)); play = {a for a, _, s in persona.TONES if s == 'play'}
        self.assertGreater(sum(n[a] for a in play) / 1500, .6); self.assertGreater(sum(n[a] for a in cheek.NAMES) / 1500, .3)
    def test_segments(self):
        plan = show_plan.Plan(segments=show_plan.SEGMENTS_3, rng=random.Random(2)); seen = Counter()
        for _ in range(200):
            plan.now_ = None; item = plan.next([], 100.); seen[item.segment] += 1; plan.done.append(item.segment)
        self.assertGreater(seen['confession'], 20); self.assertGreater(seen['roast'], 8)
        plan = show_plan.Plan(segments={'confession': cheek.SEGMENTS['confession']}, rng=random.Random(1)); plan.segments = {'confession': cheek.SEGMENTS['confession']}
        a = plan.next([], 1.); a.said('I drooled.', 2.); b = plan.next([], 3.); self.assertIn('I drooled.', b.task); self.assertTrue(cheek.alone(a.task) and cheek.alone(b.task)); b.said('Twice.', 4.); c = plan.next([], 5.); self.assertIn('worse', c.task); c.said('Three.', 6.); self.assertNotEqual(plan.next([], 7.).about, a.about)
    def test_examples_are_hers(self):
        for _, _, _, line in persona.SOUND: self.assertFalse(stage.bad(line) or stage.wrong(line), line)
if __name__ == '__main__': unittest.main()
