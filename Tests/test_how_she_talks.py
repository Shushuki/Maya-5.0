"""Final job, part 4: facts, repeats, stop-subject, short answers, rankings, 60 talks.

The real brain is not here. These tests check the rules in the code, not a spoken answer.
"""
import json
import unittest
from pathlib import Path
import conftest
import banter
import lookup
import ranking
import media_cards

TALKS = json.loads((Path(__file__).resolve().parent / 'talks60.json').read_text(encoding='utf-8'))


class TalkRules(unittest.TestCase):
    def test_unsure_facts_have_a_rule(self):
        self.assertIn('do not know', banter.TALK.lower() + banter.WHO.lower())
        self.assertIn('do not invent', lookup.UNSURE.lower() + banter.TALK.lower())

    def test_stop_talking_about_leaves_no_extra_remark_in_the_note(self):
        note = None
        text = 'stop talking about the radio'
        left = banter.STOPS.match(text)
        self.assertTrue(left)
        # The live note is built in reply(); the source text must not ask for a goodbye to the subject.
        src = Path(banter.__file__).read_text(encoding='utf-8')
        self.assertNotIn('Say in at most six words', src)
        self.assertIn('not one remark that you drop it', src)
        self.assertEqual(banter.ban('stop talking about the radio'), 'the radio')

    def test_small_remark_rule_is_in_the_talk_text(self):
        self.assertIn('small remark gets a short answer', banter.TALK)
        self.assertIn('One to four connected sentences', banter.TALK)

    def test_ranking_needs_every_place_and_a_reason(self):
        asked = 'rank chips, nuts, fruit, popcorn and pretzels'
        good = (
            'Fifth place: pretzels, because they are loud. '
            'Fourth place: nuts, because they vanish. '
            'Third place: fruit, because it is honest. '
            'Second place: popcorn, because it fills the bowl. '
            'First place: chips, because they crunch.'
        )
        self.assertTrue(ranking.good(good, asked))
        self.assertFalse(ranking.good('Chips win.', asked))
        self.assertFalse(ranking.good(good.replace(' because they crunch', ''), asked))

    def test_a_known_card_is_found_and_a_cold_office_is_not(self):
        self.assertIsNotNone(media_cards.about('what is toy story about?'))
        self.assertIsNone(media_cards.about('the office is cold today'))

    def test_sixty_talks_are_there_and_sound_like_a_person(self):
        rows = TALKS['talks']
        self.assertEqual(len(rows), 60)
        owners = [r['owner'] for r in rows]
        self.assertTrue(any('?' not in o and len(o.split()) <= 3 for o in owners))
        self.assertTrue(any('stop talking about' in o for o in owners))
        self.assertTrue(any('rank ' in o for o in owners))
        self.assertTrue(any(o != o.capitalize() or ' i ' in o for o in owners))
        for row in rows:
            self.assertTrue(row['owner'].strip())
            self.assertTrue(row['want'].strip())
            self.assertNotIn('Maya says', row['want'])


if __name__ == '__main__':
    unittest.main()
