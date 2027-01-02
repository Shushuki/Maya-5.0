import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'Source/python'))
import perf_history as h


class Trace(unittest.TestCase):
    def test_numeric_export(self):
        history=h.History()
        h.generation(dict(eval_count=4,eval_duration=500000000,load_duration=250000000))
        history.add(dict(vram_total=16,vram=12,cpu='private',game='private',tokens=17),2)
        history.add({},3)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'check.json'
            history.export(path)
            self.assertNotIn('private',path.read_text())
            self.assertEqual(json.loads(path.read_text())['samples'],[
                dict(seconds=0,headroom=4,vram=12,speed=8,load=.25),dict(seconds=1)])
