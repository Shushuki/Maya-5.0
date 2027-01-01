"""18:51: after she coughed, the sound went low."""
import unittest
from unittest.mock import patch
import numpy as np
import conftest
import lumi_voice as v
R = v.RATE
def talk(seconds, size, seed):
    """Something like speech: a voice that swells for each syllable, with short gaps."""
    r = np.random.default_rng(seed); t = np.arange(int(R * seconds)) / R
    return size * np.maximum(0, np.sin(2 * np.pi * 4 * t + seed)) ** .7 * sum(np.sin(2 * np.pi * 210 * k * t) / k for k in range(1, 7)) * .5 + r.normal(0, size * .01, len(t))
def cough(size): r = np.random.default_rng(3); n = int(R * .25); return size * r.normal(0, .4, n) * np.exp(-np.arange(n) / (R * .07))
def loud(x): return 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9)
class Level(unittest.TestCase):
    def made(self, after, sounds=True):
        gap = np.zeros(int(R * .15)); parts = [talk(1.6, .25, 1), gap, cough(1.6), gap, cough(1.6), gap, talk(2., after, 2)]
        with patch.object(v, 'spark', lambda x, style: x.copy()): y = v.finish(np.concatenate(parts), '', sounds)
        a = len(parts[0]); b = sum(map(len, parts[:6])); return y[int(.2 * R):a - int(.3 * R)], y[b + int(.4 * R):b + len(parts[6]) - int(.1 * R)], y
    def test_the_words_stay_loud(self):
        with patch.object(v, 'spark', lambda x, style: x.copy()): plain = loud(v.finish(talk(3., .25, 1))[:3 * R])
        for after in (.25, .12, .07):
            one, two, y = self.made(after); self.assertLess(abs(loud(one) - loud(two)), 3., after); self.assertGreater(loud(two), plain - 7); self.assertLess(loud(two), plain + 3.5); self.assertLessEqual(np.abs(y).max(), .86); self.assertFalse(y[-int(R * .19):].any())
        one, two, _ = self.made(.12, False); self.assertLess(loud(two), plain - 20)          # how it was
    def test_strange_input(self):
        for x in (np.zeros(3000), np.zeros(R), np.r_[np.zeros(R), cough(1.)]):
            with patch.object(v, 'spark', lambda x, style: x.copy()): self.assertTrue(np.isfinite(v.finish(x, '', True)).all())
if __name__ == '__main__': unittest.main()
