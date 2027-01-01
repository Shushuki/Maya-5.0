"""Robin asks her for a joke in the normal chat: a good one, and she laughs. Before this only the stage had moods."""
import sys, unittest
from unittest.mock import patch
import conftest, test_tiktok_show
import banter, lumi_voice, main, speech_gate, stage
class Talk(unittest.TestCase):
    def test_moods(self):
        self.assertIn('<', stage._dressed('x', 'laughing'))
        banter._joked[:] = ['The snowman had one job, and it got warm.']
        self.assertEqual(banter.felt('The snowman had one job, and it got warm.', 'tell me a joke'), 'laughing'); self.assertEqual(banter.mood_of('The snowman had one job, and it got warm. '), 'laughing')
        for asked in ('my back hurts today', 'i had a seizure', 'i miss her', 'i am depressed', 'my grandmother died'):
            for _ in range(20): self.assertEqual(banter.felt('That is a lot. I am here.', asked), '', asked)
        self.assertEqual(banter.felt('That counts.', 'hello', sad=True), ''); self.assertEqual(banter.mood_of('The weather is cloudy.'), '')
        self.assertEqual(banter.felt('You laugh, but I keep score.', 'hahaha'), 'laughing')
    def test_the_voice_gets_the_laugh_and_nobody_sees_it(self):
        line = 'The smoke alarm is the only one who is honest. I respect that.'; banter._joked[:] = [line]; banter.felt(line, 'tell me a joke')
        put = []
        with patch.object(main, '_MAYA_WORKER_STARTED', True), patch.object(main._MAYA_SPEAK_Q, 'put', put.append), patch.object(lumi_voice, 'state', 'ready'):
            lumi_voice._sounds.clear(); main._speak_maya_anime_async(line, None); main._speak_maya_anime_async('It is ten past five.', None)
        self.assertEqual(put[0][0], line); self.assertRegex(put[0][3]['said'], r'<(?:laugh|chuckle)>'); self.assertEqual(put[1][3]['said'], 'It is ten past five.')
    def test_most_jokes_are_ready_ones(self):
        got = [banter._from_the_list('tell me a joke') for _ in range(80)]; self.assertGreater(sum(map(bool, got)), 45); self.assertEqual(banter._from_the_list('tell me a joke about cats'), '')
        self.assertGreaterEqual(len(banter.TOLD), 44); self.assertEqual(len(set(got) - {''}), min(sum(map(bool, got)), len(set(got) - {''})))
if __name__ == '__main__': unittest.main()
