import json
from pathlib import Path
import subprocess
import sys
import unittest


class Rehearsal(unittest.TestCase):
    def test_isolated_recovery(self):
        runner=Path(__file__).resolve().parents[1]/'Source/python/perf_simulator.py'
        for _ in range(2):
            result=json.loads(subprocess.check_output([sys.executable,'-I',str(runner),'4','9876'],timeout=20))
            self.assertEqual(result['failures'],[])
            self.assertEqual(result['recoveries'],1)
            self.assertEqual(result['switches'],2)
