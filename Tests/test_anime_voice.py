"""The anime voice: Stop and the sound button silence it at once, and nothing she says is written to disk. Makes no sound."""
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'Source'/'plugins'))
import kokoro_voice as kv
import speech_gate as gate
from voice import Voice

class Anime(unittest.TestCase):
    def setUp(self):
        kv._MADE.clear()
        self.calls,self.made = [],[]
        def make(text,sfx):
            self.made.append(text)
            return np.zeros(24000,'float32'),24000            # one second
        for p in (patch.object(gate,'_sound',lambda data,flags:self.calls.append(flags) or 1),
                  patch.object(gate,'muted',lambda:False),patch.object(kv,'_make',make)):
            p.start()
            self.addCleanup(p.stop)

    def test_whole_sentence(self):
        begun = time.perf_counter()
        self.assertEqual(kv._synth_and_play('Hello.'),'Maya Anime spoke.')
        self.assertGreaterEqual(time.perf_counter()-begun,1)

    def test_stop(self):
        voice = Voice(lambda *a:None)
        voice.output = True
        try:
            for silence in (voice.interrupt_speech,voice.stop):
                threading.Timer(.2,silence).start()
                begun = time.perf_counter()
                kv._synth_and_play('Hello again.')
                self.assertLess(time.perf_counter()-begun,.5)
        finally:
            voice.close()

    def test_a_very_long_sentence_is_said_in_breaths(self):
        k = kv
        long = ' and '.join(f'the {w} boat came back with silver fish' for w in ('first','second','third','fourth','fifth','sixth','seventh','eighth','ninth'))
        parts = k._pieces(long); self.assertEqual(' '.join(parts),long); self.assertLessEqual(len(parts[0]),110); self.assertLessEqual(max(map(len,parts)),240)
        for s in ('Short.','x'*400,'A sentence of the usual length that one can say in one breath, as people do.'): self.assertEqual(k._pieces(s),[s])
        self.assertEqual(k._pieces(''),[])
    def test_said_before_the_stop(self):
        born = gate.epoch
        gate.stop()
        kv._synth_and_play('Too late.',born=born)
        self.assertEqual(self.calls,[])

    def test_sound_button(self):
        with patch.object(gate,'muted'):
            voice = Voice(lambda *a:None)
            voice.output = False
            self.assertTrue(gate.muted())
            kv._synth_and_play('Nobody hears this.')
            self.assertEqual(self.calls,[])
            voice.output = True
            self.assertFalse(gate.muted())
            voice.close()

    def test_no_file(self):
        with patch.object(kv,'OUT_DIR',Path('must-not-exist')):
            kv._synth_and_play('Private.')
            self.assertIsNotNone(kv.sound('Private for the phone.'))
            self.assertFalse(Path('must-not-exist').exists())

    def test_shared_and_never_behind_the_queue(self):
        slow = threading.Event()
        with patch.object(kv,'_make',lambda t,s:(slow.wait(3) if t=='slow' else None,(t,1))[1]):
            for t in ('slow','a','b'):
                kv.prepare(t)
            begun = time.perf_counter()
            self.assertEqual(kv.sound('b'),('b',1))
            self.assertLess(time.perf_counter()-begun,.5)
            slow.set()
        kv.sound('once')
        kv.sound('once')
        self.assertEqual(self.made.count('once'),1)

if __name__=='__main__':
    unittest.main()
