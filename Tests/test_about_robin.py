"""Robin passes on a question: "Maria is asking if I am messy" is about Robin, and never about Maya."""
import unittest
import conftest
import character
import conversation as c
class Who(unittest.TestCase):
    def setUp(self): c.clear(); c.over.clear()
    def test_it_is_about_robin(self):
        for text, who in (('Maria is asking if I am messy.', 'Maria'), ('Maya, Jonas asked what my favorite game is', 'Jonas'), ('somebody in chat says I look tired', None), ('someone wants to know how old I am', 'someone'), ('Kari thinks I am bad at driving', 'Kari'), ('She is asking if I can cook', 'She')):
            got = c.about_robin(text)
            if who: self.assertEqual(got and got[0], who, text)
        for text in ('Maria is asking if you are messy', 'I asked if you are messy', 'What did Maria say?', 'You said I am messy', 'I think I am messy', 'I told Maria that I am tired', 'do you think I am messy'): self.assertIsNone(c.about_robin(text), text)
    def test_she_is_told(self):
        plan = c.Plan('Robin', 'Maria is asking if I am messy.')
        self.assertTrue(any('mean Robin and not you' in n and 'Maria' in n for n in plan.notes))
        private = c.Plan('Robin', 'Maria is asking if I am depressed')
        self.assertTrue(any('only Robin answers' in n for n in private.notes)); self.assertFalse(any('opinion' in n for n in private.notes if 'mean Robin' in n))
        self.assertFalse(any('mean Robin' in n for n in c.Plan('Maria', 'somebody asks if I am messy').notes), 'a viewer is not Robin')
    def test_the_wrong_answer_is_refused(self):
        plan = c.Plan('Robin', 'Maria is asking if I am messy.')
        self.assertIn('about Robin', plan.fix("Messy? That's a word for people who leave socks on the floor. I'm not messy, I'm just helping the sock find its way back.")[1])
        self.assertEqual(c.mixed_up('Maria, Robin is messy in a very organised way.', 'Maria is asking if I am messy.'), '')
        self.assertEqual(c.mixed_up("I'm not messy.", 'Maria is asking if you are messy.'), '')
class TheSock(unittest.TestCase):
    """1 January 2027: one sock, in nine lines of five minutes."""
    def setUp(self): c.clear(); c.over.clear()
    old = ['A single sock on the floor. Just one.','A sock there again. Strange.','The sock is gone now.','Soup is a proud drink.','Pasta is a noodle.']
    def test_she_does_not_come_back_to_it(self):
        self.assertEqual(character.clings('Socks are boring, toasters are loud.','',self.old),'sock')
        self.assertEqual(character.clings('Your sock is under the bed.','where is my sock?',self.old),'')
        self.assertEqual(character.clings('And pasta is still wet.','',self.old),'')
    def test_stop_means_stop_in_answers_too(self):
        c._left('Robin','Maya, stop talking about the socks.')
        self.assertIn('stop talking',c.Plan('Maria','hi maya').fix('Hi Maria, did you take the sock?')[1])
        self.assertFalse(c.Plan('Maria','hi maya').fix('Hi Maria, soup is ready.')[1])
        self.assertFalse(c.Plan('Maria','what about the sock').fix('Maria, the sock is a closed case.')[1])
if __name__ == '__main__': unittest.main()
