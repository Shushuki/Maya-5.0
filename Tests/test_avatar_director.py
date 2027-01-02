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


class Lips(unittest.TestCase):
    def test_post_effects_and_interruption(self):
        import avatar_lips as lips
        from unittest.mock import patch
        env=lips.Envelope()
        settings=lips.defaults()
        playback=([.2]*40+[0]*40,1000,0)
        with patch.object(lips.speech_gate,'now',playback):
            self.assertAlmostEqual(lips.level({'position':0},playback),.8)
            self.assertEqual(lips.level({'position':.04},playback),0)
        self.assertEqual(env.sample(1,.01,0,settings),0)
        peak=env.sample(1,.8,.04,settings)
        self.assertTrue(0<env.sample(1,0,.08,settings)<peak<.8)
        env.reset()
        self.assertEqual(env.value,0)
