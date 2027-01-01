"""Job 13 step 6: the ten pretend shows are extra simulator shows, always marked simulated."""
import json
import sys
import unittest
from pathlib import Path
import conftest

SIM = Path(__file__).resolve().parent / "simulator"
sys.path.insert(0, str(SIM))
import shows


class Shows(unittest.TestCase):
    def test_there_are_ten_shows(self):
        self.assertEqual(len(shows.NAMES), 10)
        self.assertEqual(shows.NAMES[0], "01-nobody-there")
        self.assertEqual(shows.NAMES[-1], "10-follow-up")

    def test_every_event_is_marked_simulated(self):
        for name in shows.NAMES:
            events = shows.load(name)
            if name == "01-nobody-there":
                self.assertEqual(events, [])
                continue
            self.assertTrue(events, name)
            self.assertTrue(all(event["simulated"] is True for event in events), name)
            self.assertTrue(all(0 <= event["second"] <= 1800 for event in events), name)

    def test_a_line_that_is_not_simulated_is_refused(self):
        import tempfile
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "01-nobody-there.jsonl"
            path.write_text(json.dumps(dict(second=1, name="nia_pollen", kind="chat", text="hi", simulated=False)) + "\n", encoding="utf-8")
            with patch.object(shows, "HERE", Path(folder)):
                with self.assertRaises(ValueError):
                    shows.load("01-nobody-there")

    def test_the_simulator_can_choose_a_show(self):
        text = (SIM / "run.py").read_text(encoding="utf-8")
        self.assertIn("--show", text)
        self.assertIn("SIMULATED SHOW", text)
        self.assertIn("simulated=True", text)
