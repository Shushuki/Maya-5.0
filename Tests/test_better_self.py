"""Mood length, evening opinions, and friendly disagreement. Offline."""
import random
import time
import unittest
import conftest
import disagree
import evening_mind
import mood
import mood_speech
import persona


class Moods(unittest.TestCase):
    def tearDown(self):
        mood_speech.ON = True
        mood_speech.clear()

    def test_annoyed_is_short_and_excited_is_long(self):
        class M:
            def __init__(self, name):
                self.name = name
        mood_speech.clear()
        self.assertEqual(mood_speech.length(M('competitive'), now=10), 'short')
        mood_speech.clear()
        self.assertEqual(mood_speech.length(M('excited'), now=10), 'long')
        self.assertEqual(mood_speech.size('reply', M('competitive'), 'thought'), 'brief')
        mood_speech.clear()
        mood_speech.length(M('excited'), now=10)
        self.assertEqual(mood_speech.size('reply', M('excited'), 'reply'), 'thought')

    def test_length_changes_slowly(self):
        class M:
            def __init__(self, name):
                self.name = name
        mood_speech.clear()
        self.assertEqual(mood_speech.length(M('excited'), now=0), 'long')
        self.assertEqual(mood_speech.length(M('competitive'), now=10), 'long')
        self.assertEqual(mood_speech.length(M('competitive'), now=100), 'short')

    def test_a_mood_note_is_never_mean(self):
        note = mood_speech.note().lower()
        self.assertIn('never mean', note.replace('makes you mean', 'mean'))
        for word in ('stupid', 'idiot', 'hate you', 'ugly'):
            self.assertNotIn(word, note)

    def test_usual_reply_sizes_stay_when_no_mood_leads(self):
        rng, m = random.Random(1), mood.Mood()
        seen = [persona.size('reply', m, 'my kitchen is green now', rng) for _ in range(400)]
        self.assertTrue(seen.count('reply') > seen.count('thought'))


class Evening(unittest.TestCase):
    def tearDown(self):
        evening_mind.ON = True
        evening_mind.clear()

    def test_an_opinion_from_the_start_is_kept(self):
        n = evening_mind.begin()
        self.assertGreater(n, 0)
        note = evening_mind.note('do you like pigeons?')
        self.assertIn('still', note.lower())
        self.assertIn('evening', note.lower())

    def test_switched_off_gives_no_note(self):
        evening_mind.begin()
        evening_mind.ON = False
        self.assertEqual(evening_mind.note('do you like pigeons?'), '')


class Disagree(unittest.TestCase):
    def tearDown(self):
        disagree.ON = True

    def test_owner_gets_a_friendly_disagree_note(self):
        note = disagree.note('what do you think about soup?', 'Robin')
        self.assertIn('differently', note.lower())
        self.assertIn('reason', note.lower())
        self.assertIn('friendly', note.lower())
        self.assertIn('do not agree', note.lower())

    def test_a_viewer_does_not_get_the_owner_note(self):
        self.assertEqual(disagree.note('what do you think about soup?', 'Mossy'), '')

    def test_the_fast_agree_places_are_listed(self):
        self.assertGreaterEqual(len(disagree.TOO_FAST), 3)
        self.assertTrue(any('Agree, and take it two steps too far' in row[2] for row in disagree.TOO_FAST))


if __name__ == '__main__':
    unittest.main()
