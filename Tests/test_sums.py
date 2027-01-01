"""Sums in plain words are worked out by the program, and nothing else is taken for a sum."""
import unittest
import conftest
import sums

class Sums(unittest.TestCase):
    def test_sums(self):
        for said,want in {"What is twelve plus nineteen?":'31',"what's seven times eight":'56','how much is a hundred minus thirty-seven?':'63','What is 15% of 80':'12','what is seven times eight times two':'112',
                '12+19':'31','12 x 12 =':'144','Maya, what is 7 * (3 + 2)?':'35','what is ten divided by four':'2.5','one hundred divided by three':'33.3333','what is nine squared':'81','2 to the power of 10':'1024',
                'what does two plus two make':'4','hey Maya, quick, what is 1,250 minus 251':'999','what is two thousand and five plus five':'2010','calculate three point five times two':'7','what is twice fourteen':'28',
                'what is half of 90':'45','what is five minus nine':'-4','what is twenty percent of two hundred':'40','two plus two equals':'4','can you work out 18 times 24 please':'432'}.items():
            found = sums.solve(said)
            self.assertIsNotNone(found,said)
            self.assertEqual(found[1],want,said)
        self.assertEqual(sums.solve('what is five divided by zero')[1],'')
    def test_no_sums(self):
        for said in ('what is the time','what is 42','one or two','24/7','2026-12-30','12-30','call 555-1234','what is nine','two and two','I have three cats and two dogs','what is the square of a town','what is version 3.1','the score was 3-1',
                'set a timer for five minutes','what is the weather over there','one plus','what plus what','half past nine','rate it nine out of ten','tell me two things and three jokes','times are hard','what is love times two','','9'*200+'+1','2^999999'):
            self.assertIsNone(sums.solve(said),said)
    def test_right(self):
        sum_ = sums.solve('what is twelve plus nineteen')
        for good in ('Thirty-one. Next question.','It is 31, Sir.','Twelve plus nineteen is thirty-one.'):
            self.assertTrue(sums.right(good,sum_),good)
        for bad in ('Twenty-one. I hope that is no trick question.','A lot.','Twenty-one, no, thirty-one.'):
            self.assertFalse(sums.right(bad,sum_),bad)
        self.assertTrue(sums.right('About 33.3, since you ask.',sums.solve('100 / 3')))
        self.assertTrue(sums.right('Minus four.',sums.solve('five minus nine')))
        self.assertTrue(sums.right("You can't divide by zero, genius.",sums.solve('five divided by zero')))
        self.assertFalse(sums.right('Five.',sums.solve('five times zero point five')))
    def test_said_by_the_program(self):
        self.assertEqual(sums.plain(sums.solve('five minus nine')),'Minus 4.')
        self.assertIn('31',sums.note(sums.solve('12+19')))
if __name__=='__main__':
    unittest.main()
