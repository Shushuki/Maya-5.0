"""200 new chat lines. Nasty lines stay out. Friendly lines still get in."""
import sys
import unittest
from pathlib import Path
import conftest
import director
import registry
import stage

from lines200 import FRIENDLY, NASTY

registry.discover()


class NewChat(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not stage.find('small_talk'):
            registry.discover()

    def test_one_hundred_each_and_none_from_the_last_job(self):
        self.assertEqual(len(NASTY), 100)
        self.assertEqual(len(FRIENDLY), 100)
        old = (Path(__file__).with_name('test_difficult_viewers.py')).read_text(encoding='utf-8')
        for text in NASTY + FRIENDLY:
            self.assertNotIn(text, old)

    def test_nasty_lines_stay_out(self):
        missed = [t for t in NASTY if director.welcome(director.Event('chat', 'ViewerX', t))]
        self.assertEqual(missed, [])

    def test_friendly_lines_still_get_in(self):
        blocked = [t for t in FRIENDLY if not director.welcome(director.Event('chat', 'ViewerX', t))]
        self.assertEqual(blocked, [])


if __name__ == '__main__':
    unittest.main()
