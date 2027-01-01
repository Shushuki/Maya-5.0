"""Maya 5.0: a headset that goes away and comes back. Pretend devices, nothing is recorded and nothing is heard."""
import threading,time,types,unittest
from unittest.mock import patch
import conftest
import sound_device as d,sys,voice
class Gone(Exception): pass
class Sound(types.ModuleType):
    """A pretend sound library: there says whether the device can be opened."""
    def __init__(self):
        super().__init__('sounddevice'); self.PortAudioError = Gone; self.there = True; self.new = 0; self.opened = 0; me = self
        class Base:
            def __init__(self,**k):
                self.closed = True
                if not me.there: raise Gone('no device')
                self.closed = False; me.opened += 1
            def start(self): pass
            def stop(self): pass
            def abort(self): pass
            def close(self): self.closed = True
            def __enter__(self): return self
            def __exit__(self,*a): self.close()
            def write(self,b):
                if not me.there: raise Gone('unplugged')
        self._StreamBase = Base; self.RawInputStream = self.RawOutputStream = type('Stream',(Base,),{})
    def _terminate(self): self.new += 1
    def _initialize(self): pass
class Devices(unittest.TestCase):
    def setUp(self):
        self.sd = Sound(); self.enterContext(patch.dict(sys.modules,sounddevice=self.sd)); self.enterContext(patch.object(d,'_known',False)); self.enterContext(patch.object(d,'PAUSES',(.01,))); d._streams.clear(); d.watch()
    def mouth(self):
        v = voice.Voice.__new__(voice.Voice); v.closed,v.renew = threading.Event(),threading.Event(); v.lost,v.worked = set(),set(); v.enabled = True; v.told = []; v.post = lambda k,x=None:v.told.append((k,x)); return v
    def test_never_while_something_plays(self):
        s = self.sd.RawOutputStream(); self.assertFalse(d.refresh(.1)); self.assertEqual(self.sd.new,0); s.close(); self.assertTrue(d.refresh(.1)); self.assertEqual(self.sd.new,1)
    def test_microphone_comes_back(self):
        v = self.mouth(); v.found('microphone'); self.sd.there = False; done = []
        t = threading.Thread(target=lambda:done.append(v.back(Gone('unplugged'))),daemon=True); t.start(); time.sleep(.2); self.assertFalse(done); self.assertEqual(v.lost,{'microphone'})
        self.sd.there = True; t.join(3); self.assertEqual(done,[True]); v.found('microphone'); self.assertEqual([x for k,x in v.told if k=='log'],['The microphone device is gone. I keep trying to get it back.','The microphone device is back.'])
    def test_switched_off_stays_off(self):
        v = self.mouth(); v.found('microphone'); v.enabled = False; n = self.sd.opened
        t = threading.Thread(target=v.back,args=(Gone('x'),),daemon=True); t.start(); time.sleep(.4); self.assertEqual(self.sd.opened,n); self.assertTrue(t.is_alive()); v.closed.set(); t.join(2); self.assertFalse(t.is_alive()); self.assertEqual(self.sd.opened,n)
    def test_what_never_worked_gives_up(self):
        v = self.mouth(); self.assertFalse(v.back(Gone('no microphone'))); v.found('microphone'); self.assertFalse(v.back(ValueError('a fault of the program'))); self.assertFalse(v.lost)
if __name__=='__main__': unittest.main()
