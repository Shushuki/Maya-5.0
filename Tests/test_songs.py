"""The practice with Gemma 4 at 18:11: "these fake viewers", no song without Robin, and no quiz."""
import unittest
from unittest.mock import patch
import conftest, test_tiktok_show
import banter, director, maya_dialogue as d, practice, stage
class Show(unittest.IsolatedAsyncioTestCase):
    def test_nobody_is_fake(self):
        for line in ("I'm trying to keep the pace with these fake viewers, Robin, but I keep forgetting who is angry.", "It's just a practice.", 'This is not a real stream.'): self.assertTrue(stage.wrong(line), line)
        for line in ('I need more practice at being kind.', 'Your skepticism is cute.', 'A real chat would pick a side.', 'Nice, the test went well.'): self.assertFalse(stage.backstage(line), line)
        practice.begin(viewers=True); self.addCleanup(practice.end); self.assertNotRegex(practice.now.note() + practice.HOSTING, 'practice|invented|rehears')
    def test_who_wants_a_song(self):
        for text in ('sing a song about gifts', 'sing for me', 'can you sing?', 'kan du synge en sang', 'maya please sing'): self.assertTrue(d.WANTS_SONG.search(text), text)
        for text in ('I sing in a choir', 'what song is this', 'my sister can sing', 'this song is great'): self.assertFalse(d.WANTS_SONG.search(text), text)
    def test_songs_may_be_sung(self):
        for line in [*(s for _, s in banter.HER_SONGS), *banter.ANY_SONG]: self.assertFalse(stage.bad(line) or stage.wrong(line), line)
        banter.SAID.clear(); self.assertIn('gift', banter.song('sing a song about gifts')); self.assertIn('spoons', banter.song('sing about spoons').lower())
        for word in ('trump', 'cancer', 'war'): self.assertNotIn(word, banter.song('sing about ' + word).lower())
        got = [banter.song('sing for me') for _ in range(8)]; self.assertGreaterEqual(len(set(got)), 5); self.assertTrue(all(a != b for a, b in zip(got, got[1:])))
    async def test_a_viewer_gets_it(self):
        with patch.object(director, 'audience_show', lambda: True), patch.object(director.engine, 'three', lambda: True):
            out = await director._asked_for(director.Event('chat', 'Oldlamp', 'sing a song about gifts')); self.assertIn('gift', out['line'])
            self.assertIsNone(await director._asked_for(director.Event('chat', 'Oldlamp', 'what color do you like')))
    def test_games(self):
        for text in ('can you start a quiz', "let's play a game", 'start quiz'): self.assertEqual(d.intent(text), 'game', text)
        self.assertNotEqual(d.intent('I have 200 games and play the same one'), 'game'); self.assertTrue(d.problem("I can't start a quiz, but I can answer one.", 'game')); self.assertTrue(d.problem('I can do that. But Robin has to start the melody.', 'sing'))
        self.assertIn('quiz', d.focus('game', [], 'Ann', 'start a quiz', 1., lambda t: True))
class Quirks(unittest.IsolatedAsyncioTestCase):
    def setUp(self): stage._quirks.clear()
    def test_kinds(self):
        import random
        self.assertRegex(stage.quirk('I did not touch the soup.', 'shocked', random.Random(1), 'stutter'), r"^I, I, (?:I, )?I did not"); self.assertRegex(stage.quirk('That is my chair.', 'smug', random.Random(1), 'stutter'), r'^That, that, (?:that, )?that is my chair')
        self.assertEqual(stage.quirk('Sorry. I missed that.', 'blush', random.Random(1), 'again'), 'Sorry, sorry, sorry. I missed that.'); self.assertRegex(stage.quirk('You did it!', 'shocked', random.Random(1), 'scream'), r'^Aa+h! ')
    def test_rare_and_never_when_sad(self):
        import random
        rng, done = random.Random(3), 0
        for _ in range(100):
            stage._quirks.clear(); self.assertEqual(stage.quirk('I am sorry to hear that.', 'sad', rng), 'I am sorry to hear that.'); self.assertEqual(stage.quirk('Thank you for the rose, Ann!', 'shocked', rng), 'Thank you for the rose, Ann!')
        stage._quirks.clear(); done = sum(stage.quirk('I knew it.', 'shocked', rng) != 'I knew it.' for _ in range(50)); self.assertEqual(done, 1)
    async def test_on_wish(self):
        for text in ('scream', 'maya do a glitch', 'can you stutter?'): self.assertTrue(banter.GLITCH.match(text), text)
        for text in ('my pc has a glitch', 'I scream when I see spiders', 'why do people scream'): self.assertFalse(banter.GLITCH.match(text), text)
        for line in banter.GLITCHES: self.assertFalse(stage.bad(line) or stage.wrong(line), line)
        with patch.object(director, 'audience_show', lambda: True), patch.object(director.engine, 'three', lambda: True): self.assertIsNone(await director._asked_for(director.Event('chat', 'Ann', 'maya scream')))
    def test_coughs_where_it_fits(self):
        import random, lumi_voice as v
        class Yes(random.Random):
            def random(self): return 0.
        class One(random.Random):
            n = 0
            def random(self): self.n += 1; return 0. if self.n == 1 else .9
        def act(line, rng, mood='smug'): v._sounds.clear(); return v.dress(line, mood, rng)
        self.assertEqual(act('I definitely did not eat the cake.', One()), 'I <cough> definitely did not eat the cake.'); self.assertEqual(act('I definitely did not eat the cake.', Yes()), 'I <cough> <cough> definitely did not eat the cake.')
        self.assertEqual(act('You burned the garlic. Again, really, again.', Yes()), 'You burned the garlic. <cough> <cough> Again, <cough> really, again.'); self.assertEqual(act('This is a tragedy.', One()), 'This is a <cough> tragedy.')
        self.assertEqual(act('The verdict is in. Spring loses.', One()), '<throat> The verdict is in. Spring loses.'); self.assertEqual(v.tagged('<throat> Hello.')[0], '[clear throat] Hello.')
        for line, mood in (('It is a tragedy, I know.', 'sad'), ('Thank you for the rose, it is a disaster.', 'happy')): self.assertNotRegex(act(line, Yes(), mood), 'cough')
        self.assertRegex(act('The smoke alarm is honest. I respect that.', One(), 'laughing'), 'cough.*<laugh>$')
        self.assertEqual(act('I like this. Here is the verdict.', One()), 'I like this. <throat> Here is the verdict.')
        v._sounds.clear(); rng = Yes(); out = [v.dress('I definitely did not eat the cake.', 'smug', rng) for _ in range(6)]; self.assertEqual(sum('cough' in o for o in out), 1)
        for line in ('I definitely did not eat it.', 'You burned the garlic. Again, really, again.', 'Goodbye, little sock. I miss you.'):
            got = act(line, Yes()); self.assertEqual(' '.join(__import__('re').sub(r'<\w+>', ' ', got).split()), line); self.assertTrue(all(__import__('re').search('[a-z]', __import__('re').sub(r'<\w+>', '', p)) for p in v.pieces(got)), v.pieces(got))
if __name__ == '__main__': unittest.main()
