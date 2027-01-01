"""Offline audience and AFK tests. No stream, user data, or model required."""
import ast
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]/'Source'
sys.path.insert(0,str(ROOT/'python'))
import maya_dialogue as d


def row(who,text,at=100,to='',id=''):
    return NS(who=who,text=text,at=at,to=to,id=id)


class Moments(unittest.TestCase):
    def test_excited(self):
        for text in ('omg I finally beat that boss','I won the race!','Jeg slo bossen!'):
            self.assertEqual(d.intent(text),'win')
        for text in ("I won't play",'I lost the race','if I won the race','I beat my friend','I won but I feel awful'):
            self.assertNotEqual(d.intent(text),'win')
        self.assertTrue(d.problem('The important part is that final hit.','win'))
        self.assertFalse(d.problem('YES! That boss finally went down!','win'))

    def test_garlic(self):
        rows=[row('A','I burned the garlic. again'),row('Maya','Is the steak edible?',to='A'),
              row('B','I had steak.'),row('A','wait, tell us more about that'),row('A','ok but why though',id='3')]
        detail=d.thread_detail(rows,'A',rows[-1].text,110,bool,'3')
        self.assertEqual(detail,rows[0].text)
        self.assertTrue(d.drift('That steak looks like coal.',detail))
        self.assertFalse(d.drift('Garlic goes bitter fast.',detail))
        self.assertFalse(d.thread_detail(rows,'A',rows[-1].text,110,lambda t:False,'3'))
        self.assertFalse(d.thread_detail(rows,'A',rows[-1].text,300,bool,'3'))

    def test_correction(self):
        self.assertEqual(d.intent('is that true or did you just make it up'),'truth')
        self.assertTrue(d.problem('Doubt is a healthy reaction.','repair'))
        self.assertFalse(d.problem('My mistake. I made that up.','repair'))
        self.assertFalse(d.problem('That was fictional.','truth'))

    def test_callback(self):
        lines=[row('Maya','I prefer pizza with olives.'),row('A','I dislike pizza.'),
               row('Maya','Your pizza is fine.',to='A')]
        note=d.callback(lines,'Would you rather eat pizza or toast?',120,bool)
        self.assertIn('olives',note)
        self.assertNotIn('dislike',note)
        self.assertNotIn('fine',note)
        self.assertFalse(d.callback(lines,'pizza',120,lambda _:False))
        self.assertFalse(d.callback(lines,'pizza',500,bool))

    def test_recap(self):
        rows=[row('A','I burned the garlic. again'),row('','That steak is charcoal.'),
              row('B','omg I finally beat that boss'),row('Robin','coffee'),row('Z','private pizza')]
        recap=d.highlights(rows,str,lambda s:'private' not in s)
        self.assertEqual(recap,'A said “I burned the garlic. again”. B said “omg I finally beat that boss”.')
        self.assertNotIn('steak',recap)

    def test_unknown(self):
        self.assertEqual(d.highlights([row('A','made it up')],str,bool),'A said “made it up”.')        # their own words, and nothing about them
        self.assertIn('Gifts: 8 Roses from B.',d.highlights([row('B','hi')],str,bool,[('B','8 Roses')]))
        self.assertIn('B still waits',d.highlights([row('','x'),row('B','can you sing')],str,bool))
        self.assertIn('no viewer messages',d.highlights([row('','My solo topic')],str,bool))
        self.assertNotIn('beat a boss',d.highlights([row('A','I did not beat that boss')],str,bool))


class Command(unittest.IsolatedAsyncioTestCase):
    async def test_command_with_real_interval(self):
        env=dict(__name__='test_hosting')
        with patch.dict(sys.modules,clock=Mock(),stage=NS(bad=lambda _:False,name=str),
                        chronicle=NS(sensitive=lambda _:False),discreet=NS(personal=lambda _:False),
                        desk=NS(get=lambda _:True)):
            src=ROOT/'python/hosting.py'
            exec(compile(src.read_bytes(),str(src),'exec'),env)
            h=NS(**env)
            a=h.begin()
            rows=[row('Outside','coffee',a.since-10),row('A','I burned the garlic.',a.since),
                  row('','steak',a.since),row('Future','racing',a.since+600)]
            with patch.dict(sys.modules,conversation=NS(turns=rows)):
                h.end()
                h=NS(**env)
                self.assertEqual(h.parse('What did I miss?',True),('missed',0))
                src=ROOT/'plugins/maya_host.py'
                fn=next(n for n in ast.parse(src.read_bytes()).body if getattr(n,'name','')=='host_back')
                fn.decorator_list=[]
                scope=dict(_gifts=lambda a:(),hosting=h,stage=NS(showing=lambda:'practice',name=str),story=NS(now=None))
                exec(compile(ast.Module(body=[fn],type_ignores=[]),str(src),'exec'),scope)
                for _ in range(2):
                    self.assertEqual(await scope['host_back']('yes'),'A said “I burned the garlic.”')


if __name__=='__main__':
    unittest.main()
