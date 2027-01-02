import sys
from pathlib import Path
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'Source/python'))
from avatar_director import Director


class Reactions(unittest.TestCase):
    def test_precedence_and_recovery(self):
        d=Director()
        d.event('gift',{},1)
        d.event('viewer',{},1.2)
        self.assertEqual(d.frame(1.3,'','')['face'],'happy')
        self.assertEqual(d.frame(1.5,'sad','nod')['face'],'sad')
        self.assertEqual(d.frame(4,'','')['face'],'')
        d.event('game',{'result':'loss'},4)
        self.assertEqual(d.frame(4.1,'','')['face'],'sad')
        d.event('emergency',{},4.2)
        self.assertFalse(d.frame(4.3,'','')['move'])
