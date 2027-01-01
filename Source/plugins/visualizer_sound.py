"""The sound of the visualizer: sounds/visualizer.wav plays when a card opens, and nowhere else.

One card makes one sound: not when it is filled in, changed or closed. The small "scan" beep that a card made before is left out then; looking at
the screen still has it, and so has the window of a live stream. It listens to HUD_SFX and HUD_SFX_VOLUME, as the other sounds do. Another sound:
put a 16-bit WAV with that name in the folder sounds. Without the file everything beeps as before.
It has a player of its own, so a warning or a timer never waits until it is over."""
import sys
import threading
import time
import wave
from contextvars import ContextVar
import registry
import sfx
import visual

FILE = sfx.FOLDER/'visualizer.wav'
LONGEST = 3                     # seconds
_made = (None,None,0)           # when the file was changed, the sound, samples a second
_until = 0
_last = None                    # the number of the card that made the last sound
live = ContextVar('live',default=False)

def samples():
    """(sound, samples a second), or None without a file that can be played."""
    global _made
    try:
        stamp = FILE.stat().st_mtime
        if _made[0]!=stamp:
            import numpy as np
            with wave.open(str(FILE),'rb') as w:
                if w.getsampwidth()!=2:
                    raise ValueError('16-bit WAV expected')
                rate = w.getframerate()
                raw = np.frombuffer(w.readframes(rate*LONGEST),'<i2').reshape(-1,w.getnchannels())
            _made = stamp,raw.astype('float32')/32768,rate
    except (OSError,ValueError,EOFError,wave.Error):
        return None
    return _made[1:]

def loud(data,rate):
    """Seconds until only the soft end is left. While a sound is in the room she does not hear "Hey Maya", so that must be short."""
    step = rate//20
    level = [float((data[n:n+step]**2).mean()) for n in range(0,len(data),step)]
    return min(1,(max((n for n,v in enumerate(level) if v>max(level)*.06),default=0)+1)/20)

def on():
    return sfx.on('visualizer') and sfx.loudness()>0 and not registry.away() and samples() is not None

def sound():
    global _until
    try:
        import sounddevice as sd
        data,rate = samples()
        _until = time.monotonic()+loud(data,rate)+.2                  # the speakers are a little behind
        with sd.OutputStream(samplerate=rate,channels=data.shape[1],dtype='float32') as out:
            out.write(data*sfx.loudness())
    except Exception:
        pass                    # a missing sound is never a reason to stop

def opened(data):
    """A message for the visualizer on its way to the page."""
    global _last
    if not isinstance(data,dict) or data.get('mode')=='stream' or data.get('id') is None or not data.get('open',True) or data['id']==_last:
        return
    _last = data['id']
    if on() and not sfx.quiet:
        threading.Thread(target=sound,daemon=True).start()

_sounding = sfx.sounding
sfx.sounding = lambda:_sounding() or time.monotonic()<_until        # so she does not take it for the start of a sentence

# ---- no second beep with it ----

class Cards:
    """sfx, as the files that open cards see it."""
    def __getattr__(self,name):
        return getattr(sfx,name)
    def play(self,name):
        return False if name=='scan' and not live.get() and on() else sfx.play(name)
cards = Cards()

def dress():
    for name in ('visual','jarvis_plugin_video_factory','jarvis_plugin_weather_visualizer'):
        module = sys.modules.get(name)
        if module and getattr(module,'sfx',None) is sfx:
            module.sfx = cards

_play = visual.play
async def play(stream):
    token = live.set(True)
    try:
        return await _play(stream)
    finally:
        live.reset(token)
visual.play = play

# ---- everything for the page goes through Session.emit ----

def join(Session):
    if getattr(Session,'_card_sound',False):
        return
    Session._card_sound = True
    _emit = Session.emit
    async def emit(self,kind,data):
        if kind=='visualizer':
            dress()             # here, because the weather is loaded later than this file
            opened(data)
        return await _emit(self,kind,data)
    Session.emit = emit

dress()
for _name in ('__main__','main'):
    _found = sys.modules.get(_name)
    if getattr(_found,'Session',None) and getattr(_found,'Gate',None):
        join(_found.Session)

def parse(text: str):
    return None
