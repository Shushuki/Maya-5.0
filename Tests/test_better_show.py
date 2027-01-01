"""Show segments, running jokes, chat memory, and 200 new subjects. All offline."""
import json
import unittest
from pathlib import Path
import conftest
import conversation
import running_jokes
import show_bits
import show_memory
import show_plan

MORE = json.loads((Path(__file__).resolve().parents[1] / 'Source' / 'python' / 'subjects_more.json').read_text(encoding='utf-8'))


class Bits(unittest.TestCase):
    def tearDown(self):
        show_bits.ON = True
        running_jokes.ON = True
        show_memory.ON = True
        conversation.clear(); show_memory.clear(); running_jokes.clear()

    def test_eight_segments_have_rules_and_no_finished_jokes(self):
        self.assertEqual(len(show_bits.BITS), 8)
        for name, bit in show_bits.BITS.items():
            for key in ('start', 'steps', 'chat', 'end', 'nobody', 'subjects'):
                self.assertTrue(bit[key], name)
            self.assertGreaterEqual(len(bit['steps']), 3)
            self.assertLessEqual(len(bit['steps']), 5)
            blob = json.dumps(bit).lower()
            self.assertNotIn('maya says', blob)

    def test_segments_can_be_switched_off(self):
        show_bits.ON = False
        plan = show_plan.Plan(rng=__import__('random').Random(1))
        self.assertNotIn('silly_court', plan.segments)
        show_bits.ON = True
        plan = show_plan.Plan(rng=__import__('random').Random(1))
        self.assertIn('silly_court', plan.segments)
        self.assertTrue(plan.left['silly_court'])
        self.assertIn('court', plan.segments)
        self.assertGreaterEqual(len(plan.left['chatting']), 200)

    def test_running_joke_comes_back_at_most_three_times(self):
        running_jokes.clear()
        self.assertTrue(running_jokes.note('the goose owned the path again'))
        row = running_jokes.due()
        self.assertIsNotNone(row)
        for _ in range(3):
            running_jokes.told(row)
        self.assertIsNone(running_jokes.due())

    def test_running_joke_refuses_private_life(self):
        running_jokes.clear()
        self.assertFalse(running_jokes.note('your sister looked tired at the hospital'))
        self.assertFalse(running_jokes.note('tell us your home address'))

    def test_chat_memory_keeps_a_question_and_clears_after_the_show(self):
        show_memory.clear()
        self.assertTrue(show_memory.note('Mossy', 'why do owls turn their heads?'))
        self.assertIn('owls', show_memory.recall('Mossy'))
        conversation.clear(); show_memory.clear(); running_jokes.clear()
        self.assertEqual(show_memory.asked('Mossy'), [])

    def test_chat_memory_keeps_nothing_personal(self):
        show_memory.clear()
        self.assertFalse(show_memory.note('Mossy', 'what is your home address?'))

    def test_a_real_show_plan_gets_the_new_segments(self):
        plan = show_plan.Plan({'chatting': ['umbrellas that live in trains now']}, segments=show_plan.SEGMENTS_3, rng=__import__('random').Random(1))
        self.assertIn('mystery', plan.segments)
        self.assertTrue(plan.left['mystery'])

    def test_a_callback_comes_back_after_eight_items(self):
        running_jokes.clear()
        running_jokes.note('the goose owned the path again')
        plan = show_plan.Plan(dict(ranking=['forks']), rng=__import__('random').Random(3))
        plan.count = 8
        item = plan.next([], 10.)
        self.assertEqual(item.segment, 'callback')
        self.assertIn('goose', item.task)

    def test_two_hundred_subjects_have_a_real_question(self):
        self.assertEqual(len(MORE), 200)
        kinds = {r['kind'] for r in MORE}
        for need in ('daily', 'food', 'films', 'music', 'animals', 'space', 'history', 'inventions'):
            self.assertIn(need, kinds)
        banned = ('toaster', 'fridge', 'sock', 'politic', 'religion', 'illness')
        for row in MORE:
            self.assertTrue(row['question'].endswith('?'))
            blob = json.dumps(row).lower()
            for word in banned:
                self.assertIsNone(__import__('re').search(rf'\b{word}', blob), row['id'])


if __name__ == '__main__':
    unittest.main()
