"""Calm start of the day, one clarify question, and one tool-fail sentence. No network."""
import asyncio
import unittest
from datetime import datetime
import conftest
import briefing
import calm_day
import clarify
import routing
import tool_fail


class Day(unittest.TestCase):
    def tearDown(self):
        calm_day.ON = True

    def test_good_morning_is_the_calm_start(self):
        self.assertEqual(calm_day.parse('good morning'), ('briefing', dict(day='today')))
        self.assertEqual(routing.route('good morning')[0], 'briefing')

    def test_at_most_five_sentences_and_no_mail(self):
        now = datetime(2026, 12, 31, 8, 0)
        text = asyncio.run(calm_day.text(
            now=now,
            weather='In the town it is 2 degrees and cloudy. Today between 1 and 4 degrees.',
            calendar='1 appointment today: 10:00, walk.',
            reminders='1 reminder left today: 09:00, tea.',
        ))
        self.assertLessEqual(len(calm_day.sentences(text)), 5)
        self.assertIn('31', text)
        self.assertIn('cloudy', text)
        self.assertIn('walk', text)
        self.assertIn('tea', text)
        self.assertNotIn('mail', text.lower())

    def test_switched_off_does_not_take_the_sentence(self):
        calm_day.ON = False
        self.assertIsNone(calm_day.parse('start of the day'))


class Clarify(unittest.TestCase):
    def tearDown(self):
        clarify.ON = True

    def test_unclear_gets_one_short_question(self):
        self.assertTrue(clarify.unclear('asdf'))
        self.assertTrue(clarify.unclear('???'))
        self.assertEqual(clarify.question('asdf'), 'What did you mean?')
        self.assertEqual(clarify.question('asdf').count('?'), 1)

    def test_a_real_sentence_is_not_unclear(self):
        self.assertFalse(clarify.unclear('why do owls turn their heads?'))
        self.assertEqual(clarify.note('why do owls turn their heads?'), '')


class Fail(unittest.TestCase):
    def tearDown(self):
        tool_fail.ON = True

    def test_one_sentence_what_failed_and_what_to_do(self):
        line = tool_fail.say('weather')
        self.assertEqual(line.count('.'), 2)
        self.assertIn('did not work', line)
        self.assertIn('ask again', line.lower())

    def test_weather_failure_uses_the_short_line(self):
        line = tool_fail.say('weather')
        self.assertIn('did not work', line)
        line = tool_fail.say('calendar')
        self.assertIn('calendar', line.lower())
        self.assertIn('yourself', line.lower())


if __name__ == '__main__':
    unittest.main()
