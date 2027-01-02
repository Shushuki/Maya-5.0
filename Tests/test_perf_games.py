from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'Source/python'))
from perf_games import Profiles


class Games(unittest.TestCase):
    def test_game_policy(self):
        with tempfile.TemporaryDirectory() as temp:
            file=Path(temp)/'titles.json'
            p=Profiles(file,['fast'])
            self.assertFalse(p.update('brain','foreign',None,['fast']))
            for k,v in [('edit','Minecraft Java'),('brain','fast'),('fps','15'),('manual','Minecraft Java')]:
                self.assertTrue(p.update(k,v,None,['fast']))
            self.assertEqual(p.policy(None)['brain'],'fast')
            again=Profiles(file,['fast'])
            self.assertEqual(again.policy(None),{})
            self.assertEqual(again.policy(('Minecraft Java',1)),{'fps':'15','brain':'fast'})
