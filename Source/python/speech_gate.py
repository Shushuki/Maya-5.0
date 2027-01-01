"""The one place where the anime voice makes sound: one sentence at a time, silent at once, and nothing is written to disk.

stop() is called from Voice.interrupt_speech, so by Stop, by a new command, when the microphone opens, when the sound goes
off and by the seizure log. It only counts up and wakes the player, so nobody has to wait for it.
"""
import contextvars
import ctypes
import io
import threading
import time
import wave

MEMORY,ASYNC,NODEFAULT,PURGE = 4,1,2,0x40
epoch = 0                       # a sentence belongs to the epoch in which it was said
now = None                      # what is heard at this moment: (samples, rate, since)
muted = lambda:False            # voice.py puts the sound button in here
_changed = threading.Condition()
_mouth = threading.Lock()
ear = None                      # the window: told when a sentence begins and ends, see window.py
line = contextvars.ContextVar('line',default={})      # about the sentence that is said next: text, secret (only for Robin), public (viewers hear it)
def about(**what):
    line.set({**line.get(),**what})

def _tell(*what):
    try:
        if ear:
            ear(*what)
    except Exception:
        pass                    # her voice goes on

class Dropped(Exception):
    """This sentence is not wanted any more."""

def stop():
    global epoch
    with _changed:
        epoch += 1
        _changed.notify_all()

def _sound(data,flags):
    call = ctypes.windll.winmm.PlaySoundW
    call.argtypes = [ctypes.c_void_p,ctypes.c_void_p,ctypes.c_uint]
    return call(ctypes.addressof(data) if data else None,None,flags)

def play(samples,rate,born=None,voice=None):
    """Play one sentence. True when all of it was heard, False when it was stopped or the sound is off.
    voice: only the voice, when there is music in samples too. The mouth of the avatar follows this one."""
    global now
    import numpy as np
    born = epoch if born is None else born
    out = io.BytesIO()
    with wave.open(out,'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(rate))
        w.writeframes((np.clip(samples,-1,1)*32767).astype('<i2').tobytes())
    data = ctypes.create_string_buffer(out.getvalue())      # Windows reads from it until the sound is over
    with _mouth:
        if born!=epoch or muted():
            return False
        if not _sound(data,MEMORY|ASYNC|NODEFAULT):
            raise OSError('Windows could not play the sound.')
        now = samples if voice is None else voice,rate,time.monotonic()
        whole = False
        about_it = line.get()
        _tell(True,about_it.get('text',''),about_it.get('secret',False),about_it.get('public',False),False)
        try:
            with _changed:
                # Windows was measured to finish up to 0.1 s after the length of the sound, and a headset without a cable adds more.
                # A sentence ends with 0.2 s of silence and a part of one with 0.15 s, so together the last word has 0.3 s of room.
                whole = not _changed.wait_for(lambda:born!=epoch,len(samples)/rate+.15)
                return whole
        finally:
            now = None
            _tell(False,'',False,False,whole)
            _sound(None,PURGE)
