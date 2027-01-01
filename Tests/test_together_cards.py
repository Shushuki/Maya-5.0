"""Job 13 step 3: the new cards sit next to the old ones. No ending unless it was asked."""
import unittest
import conftest
import card_lookup
import media_cards


class Cards(unittest.TestCase):
    def test_both_files_are_loaded(self):
        self.assertGreaterEqual(len(card_lookup.CARDS), 450)
        titles = {(c['title'], c['type']) for c in card_lookup.CARDS}
        self.assertIn(('Toy Story', 'film'), titles)
        self.assertIn(('The Matrix', 'film'), titles)
        self.assertIn(('Die Hard 2', 'film'), titles)
        self.assertIn(('Breaking Bad', 'series'), titles)
        self.assertTrue(any(c['type'] == 'song' for c in card_lookup.CARDS))

    def test_office_cold_is_not_the_series(self):
        self.assertIsNone(media_cards.about('the office is cold today'))
        self.assertIsNone(card_lookup.lookup('the office is cold today'))

    def test_unsure_gives_nothing(self):
        self.assertIsNone(media_cards.about("second one, i can't remember it"))
        self.assertIsNone(card_lookup.lookup("second one, i can't remember it"))

    def test_no_ending_unless_asked(self):
        plain = media_cards.about('what is toy story about?')
        ending = media_cards.about('how does toy story end?')
        self.assertIsNotNone(plain)
        self.assertNotIn('spoiler', plain)
        self.assertIn('Do not tell how it ends', media_cards.note(plain))
        self.assertTrue(ending and ending.get('spoiler'))
        self.assertIn(ending['spoiler'], media_cards.note(ending))

    def test_a_new_title_can_be_found(self):
        card = media_cards.about('have you seen die hard 2?')
        self.assertEqual((card or {}).get('title'), 'Die Hard 2')
        self.assertNotIn('spoiler', card)


if __name__ == '__main__':
    unittest.main()
