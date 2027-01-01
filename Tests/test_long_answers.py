"""Maya 5.0: long answers are whole, and a question about a word is no question about the sky."""
import asyncio
import json
import unittest
from unittest.mock import patch
import conftest
import banter
import stage
import weather_truth

class Whole(unittest.TestCase):
    def test_a_line_that_filled_its_space_ends_at_a_sentence(self):
        text = 'The engine mixes fuel and air in a cylinder. '*4+'If it gets too hot, the car can seize up and become'
        self.assertTrue(banter._clean(text).endswith('cylinder.')); self.assertEqual(banter._clean('no full stop here'),'No full stop here.')
        self.assertTrue(banter._clean('One very long thought without any end '*5).endswith('.'))
    def test_a_guide_is_no_row_of_jokes(self):
        good = [f'Step {n} takes about ten minutes, and you knead five hundred grams of flour with water.' for n in 'abcde']
        answers = iter([json.dumps(dict(opener='',points=[f'Wait {n} more minutes.' for n in 'abcde'],closer='')),json.dumps(dict(opener='',points=good,closer=''))])
        async def ask(rows,*a,**k): return next(answers)
        with patch.object(stage,'ask',ask),patch.object(stage,'live',lambda:False):
            line = asyncio.run(banter._full('give me a five step guide for baking bread',[],5,5,False))
        self.assertIn('five hundred grams',line); self.assertIn('Fifth',line)
class Weather(unittest.TestCase):
    def test_the_word_and_the_sky(self):
        for s in ('what is the difference between weather and climate','how do meteorologists make a weather forecast work','what does weather mean','why does the weather change so much in spring'): self.assertFalse(weather_truth.asks(s),s)
        for s in ("what's the weather",'what is the weather in Oslo','will it rain tomorrow','how is the weather today','weather forecast for Bergen'): self.assertTrue(weather_truth.asks(s),s)
if __name__=='__main__': unittest.main()
