"""Small, offline examples from practice mode with fictional names."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as Row

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'Source/python'))
import maya_dialogue as d


def message(who,text,to='',at=100):
    return Row(who=who,text=text,to=to,at=at,id='')


class Dialogue(unittest.TestCase):
    def setUp(self):
        self.rows = [
            message('Maya','The weekend is a great time for racing.','chat'),
            message('A','ok but why though'),
            message('B','brb, somebody is at the door'),
            message('Maya','Because the weekend is a thing that happens.','A'),
            message('A','that is not what I asked'),
            message('Maya','The door is still there.','B')]

    def test_correction(self):
        prompt=d.focus(d.intent(self.rows[4].text),self.rows,'A',self.rows[4].text,101,bool)
        self.assertIn('ok but why though',prompt)
        self.assertIn('racing',prompt)
        self.assertNotIn('door',prompt)
        self.assertNotIn('thing that happens',prompt)

    def test_why(self):
        prompt=d.focus(d.intent(self.rows[1].text),self.rows,'A',self.rows[1].text,101,bool)
        self.assertIn('racing',prompt)
        self.assertNotIn('door',prompt)
        self.assertTrue(d.problem(self.rows[3].text,'why'))
        self.assertFalse(d.problem('Because we can race until sunrise on Saturday.','why'))

    def test_missing_or_unsafe(self):
        for now,safe in [(999,bool),(101,lambda _:False)]:
            prompt=d.focus('repair',self.rows,'A',self.rows[4].text,now,safe)
            self.assertIn('ask',prompt)
            self.assertNotIn('racing',prompt)

    def test_choice(self):
        self.assertEqual(d.intent('I would say the second one'),'choice')
        self.assertTrue(d.problem("Alright, I'll go with that. It's a start.",'choice'))
        self.assertFalse(d.problem("The second one? I haven't even put the menu up yet.",'choice'))
        self.assertIn('options',d.focus('choice',[], 'A','the second one',100,bool))

    def test_break(self):
        self.assertEqual(d.intent(self.rows[2].text),'away')
        self.assertFalse(d.intent('I wonder what a door costs'))

    def test_norwegian(self):
        self.assertEqual(d.intent('Hvorfor da?'),'why')
        self.assertEqual(d.intent('Det var ikke det jeg spurte om'),'repair')

    def test_fiction(self):
        self.assertFalse(d.problem('I made breakfast today and the toast was too brown.'))          # a silly lie about herself is a joke since 1 January 2027, 19:12
        self.assertFalse(d.problem('Imagine I made breakfast for a dragon.'))
        self.assertFalse(d.problem('I would put bacon on that pizza.'))

    def test_joke(self):
        for text in ('Say something funny then, I will wait','fortell meg en vits'):
            self.assertEqual(d.intent(text),'joke')
        self.assertIn('punchline',d.focus('joke',[],'A','tell me a joke',101,bool))
        self.assertTrue(d.problem("Here's a joke for you.",'joke'))

    def test_viewer_context(self):
        rows=[message('Maya','Try growing carrots.','A'),message('Maya','Try puzzles.','B')]
        prompt=d.focus('follow',rows,'A','what happened then',101,bool)
        self.assertIn('carrots',prompt)
        self.assertNotIn('puzzles',prompt)

    def test_preferences(self):
        self.assertEqual(d.intent('what game should I start this weekend'),'pick')
        self.assertTrue(d.problem('I know you love puzzles.','pick'))
        self.assertFalse(d.problem('I like games with hidden clues.','pick'))

    def test_concise(self):
        self.assertEqual(d.reply_size('hi','','thought'),'reply')
        self.assertEqual(d.reply_size('brb','away','reply'),'reaction')
        self.assertEqual(d.reply_size('Tell me a story','','story'),'story')
        self.assertFalse(d.background('ok that actually makes sense, but why?'))
        self.assertFalse(d.background('@Maya what happened?'))

    def test_desktop_claims(self):
        for text in ("I mostly just reorganize the folders.", "I'm moving files into folders.", "I opened Robin's desktop."):
            self.assertTrue(d.problem(text),text)
        self.assertFalse(d.problem("If I moved files around, I'd sort by color."))
        self.assertTrue(d.problem('Logic is the only thing that stays consistent.'))

    def test_filler(self):
        for line in ('I’m getting tired of talking to ghosts.', 'Why do you think I said that?', 'I need something to talk about.'):
            self.assertTrue(d.problem(line),line)


if __name__=='__main__':
    unittest.main()
