"""A headset that is unplugged, goes to sleep or gets another number. The sound library reads the list of devices once, at its start, so a device that comes back stays unknown until the list is read again. That is only safe while nothing plays and nothing records, and this file knows whether that is so."""
import threading
import time
import weakref

PAUSES = (1,2,3,5,10,20,30)          # seconds between two tries to get the microphone back
_gate = threading.RLock()
_streams = weakref.WeakSet()
_known = False

def watch():
    """From now on every stream is known, whoever opens it."""
    global _known
    import sounddevice as sd
    with _gate:
        if _known or not isinstance(getattr(sd,'_StreamBase',None),type):
            return
        first = sd._StreamBase.__init__
        def begin(self,*a,**k):
            with _gate:
                first(self,*a,**k)
                _streams.add(self)
        sd._StreamBase.__init__ = begin
        _known = True

def busy():
    return any(not s.closed for s in list(_streams))

def gone(exc):
    """Is this the device, and not a fault of the program?"""
    import sounddevice as sd
    kind = getattr(sd,'PortAudioError',None)
    return isinstance(kind,type) and isinstance(exc,kind)

def piece(stream, frames=320, seconds=1.0):
    """One piece of the microphone. A hang raises TimeoutError instead of waiting forever."""
    end = time.monotonic()+seconds
    while True:
        ready = getattr(stream,'read_available',frames)
        if ready>=frames:
            return bytes(stream.read(frames)[0])
        if time.monotonic()>=end:
            raise TimeoutError('The microphone stopped giving sound.')
        time.sleep(.01)

def refresh(seconds=2.):
    """Read the list of devices again. False when somebody still plays or records after so many seconds: then nothing is touched."""
    import sounddevice as sd
    if not _known:
        return False
    end = time.monotonic()+seconds
    while True:
        with _gate:
            if not busy():
                sd._terminate()
                sd._initialize()
                return True
        if time.monotonic()>=end:
            return False
        time.sleep(.05)
