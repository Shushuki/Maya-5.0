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
        self.assertTrue(d.problem('I made breakfast today and the toast was too brown.'))
        self.assertFalse(d.problem('Imagine I made breakfast for a dragon.'))
        self.assertFalse(d.problem('I would put bacon on that pizza.'))

    def test_filler(self):
        for line in ('I’m getting tired of talking to ghosts.', 'Why do you think I said that?', 'I need something to talk about.'):
            self.assertTrue(d.problem(line),line)


if __name__=='__main__':
    unittest.main()
