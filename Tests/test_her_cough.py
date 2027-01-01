"""18:45: three questions to Maya and no cough."""
import random, re, unittest
from unittest.mock import patch
import conftest, test_tiktok_show
import banter, lumi_voice as v, main, stage
class Yes(random.Random):
    def random(self): return 0.
class Cough(unittest.TestCase):
    def setUp(self): v._sounds.clear(); stage._quirks.clear()
    def test_what_he_said_is_a_reason(self):
        for asked in ('I burned the garlic again, what do you think?', 'Did you eat my cake? Be honest.', 'who stole my spoon'):
            v._sounds.clear(); out = v.dress('Well, you should try toast instead.', 'smug', Yes(), about=asked); self.assertEqual(out, 'Well, <cough> <cough> you should try toast instead.', asked)
        v._sounds.clear(); self.assertNotIn('cough', v.dress('Well, you should try toast instead.', 'smug', Yes(), about='what should I eat'))
        v._sounds.clear(); self.assertNotIn('cough', v.dress('Well, you should try toast instead.', 'sad', Yes(), about='I burned it')); self.assertEqual(v.act('Me? Never.', 'smug', Yes(), 'did you eat it'), 'Me? Never.')
    def test_how_often(self):
        r = random.Random(4); n = 0
        for _ in range(300): v._sounds.clear(); n += 'cough' in v.dress('Toast is safer, and it knows its limits.', 'smug', r, about='I burned the garlic')
        self.assertGreater(n, 180); self.assertLess(n, 250)
    def test_opinions_stay_with_her(self):
        for text in ('What is the biggest tragedy in a kitchen?', "what's the worst smell", 'so what is the most annoying sound'): self.assertTrue(banter.OPINION.search(text), text)
        for text in ('what is the biggest country', 'what is the weather', 'what is the best gpu', 'what is the biggest disaster in history', 'what is 5 plus 5', 'what is the best phone'): self.assertFalse(banter.OPINION.search(text), text)
    def test_the_way_to_the_voice(self):
        put = []; line = 'Toast is safer, and it knows its limits.'; banter.felt(line, 'I burned the garlic', False, True); self.assertEqual(banter.mood_of(line), 'plain')
        with patch.object(main, '_MAYA_WORKER_STARTED', True), patch.object(main._MAYA_SPEAK_Q, 'put', put.append), patch.object(v, 'state', 'ready'), patch('random.random', lambda: 0.): main._speak_maya_anime_async(line, None)
        self.assertIn('<cough>', put[0][3]['said']); self.assertEqual(banter.felt('I know, it hurts.', 'my back hurts', False, True), '')
if __name__ == '__main__': unittest.main()
