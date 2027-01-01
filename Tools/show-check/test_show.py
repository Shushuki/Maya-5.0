import io
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
import check_show as show

bad = Path(__file__).with_name("examples-bad.jsonl")
good = bad.with_name("examples-good.jsonl")


class Tests(unittest.TestCase):
    def test_flags(self):
        result = show.report(show.read(bad))
        for expected in ("53.000 s", "23.000 s of 89.000", "Repeated lines (1)",
                         "jokes or endings (1)", "penguin (3 lines)", "questions (1)",
                         "reason (1)", "charge (1)", "descriptions (1)", "rankings (2)",
                         "Story 00:01:05", "Ranking 00:01:24", "Simulated 00:00:11"):
            self.assertIn(expected, result)

    def test_clean(self):
        self.assertEqual(show.report(show.read(good)).count("(0)"), 8)

    def test_overlaps(self):
        rows = show.read(good)[2:4]
        rows[0].update(start=0, end=8)
        self.assertIn("9.000 s of 9.000", show.report(rows))

    def test_bad_input(self):
        for line in ("oops", "{}", '{"start":0,"end":-1}', '{"start":NaN}'):
            with patch.object(Path, "open", return_value=io.StringIO("\n"+line)):
                with self.assertRaisesRegex(ValueError, "row 2"):
                    show.read(bad)
        self.assertIn("No entries", show.report([]))

    def test_refuse_overwrite(self):
        before = bad.read_bytes()
        with patch.object(sys, "argv", ["check_show", str(bad), "-o", str(bad)]), patch("sys.stderr", io.StringIO()):
            with self.assertRaises(SystemExit):
                show.main()
        self.assertEqual(before, bad.read_bytes())


if __name__ == "__main__":
    unittest.main()
