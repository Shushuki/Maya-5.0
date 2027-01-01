"""Short, quiet sounds for what Jarvis does. Made in memory, or read from sounds/<name>.wav when that file exists.

play() returns at once and never fails. sounding() tells the microphone that a sound is in the room, so that Jarvis does
not take his own beep for the start of a sentence.
"""
import queue
import threading
import time
import wave
from config import env,SOUNDS

RATE = 24000
FOLDER = SOUNDS
# (pitch at the start, pitch at the end, seconds, loudness). Pitch 0 is a pause.
CUES = dict(
    wake=((740,780,.075,1),(1110,1180,.105,1)),
    ack=((920,860,.07,.7),),
    scan=((560,900,.11,.55),(900,620,.11,.4)),
    done=((784,784,.095,.9),(0,0,.015,0),(1175,1175,.135,.9)),
    error=((233,220,.085,.8),(0,0,.05,0),(233,208,.1,.7)))

quiet = False            # while a learned task runs, he looks many times
_waiting = queue.Queue(maxsize=2)
_worker = None
_lock = threading.Lock()
_until = 0
_last = {}
_made = {}

MIC = ('wake','ack')          # when he starts and stops listening

def on(name=''):
    return env('HUD_SFX','1').strip()=='1' and (name not in MIC or env('HUD_SFX_MIC','0').strip()=='1')

def loudness():
    try:
        return min(1,max(0,float(env('HUD_SFX_VOLUME','.25'))))
    except ValueError:
        return .25

def make(name):
    """Samples between -1 and 1."""
    import numpy as np
    parts = []
    for low,high,seconds,loud in CUES[name]:
        n = round(seconds*RATE)
        t = np.arange(n)/RATE
        turn = 2*np.pi*(low*t+(high-low)*t*t/(2*seconds))
        fade = np.minimum(1,np.minimum(np.arange(n)/(.006*RATE),(n-np.arange(n))/(.6*n)))      # quick start, soft end, no clicks
        parts.append(loud*fade*(np.sin(turn)+.22*np.sin(2*turn))/1.22)
    return np.concatenate(parts).astype('float32')

def own(path):
    """The user's own sound: a normal 16-bit WAV of at most one second."""
    import numpy as np
    with wave.open(str(path),'rb') as w:
        if w.getsampwidth()!=2:
            raise ValueError('16-bit WAV expected')
        rate = w.getframerate()
        raw = np.frombuffer(w.readframes(rate),'<i2').reshape(-1,w.getnchannels())
    return raw.mean(axis=1).astype('float32')/32768,rate

def samples(name):
    path = FOLDER/(name+'.wav')
    stamp = path.stat().st_mtime if path.is_file() else 0
    if _made.get(name,(None,))[0]!=stamp:
        try:
            _made[name] = stamp,*(own(path) if stamp else (make(name),RATE))
        except (OSError,ValueError,EOFError,wave.Error):
            _made[name] = stamp,make(name),RATE
    return _made[name][1:]

def _work():
    global _until
    while True:
        name = _waiting.get()
        try:
            import sounddevice as sd
            data,rate = samples(name)
            _until = time.monotonic()+len(data)/rate+.25        # the speakers are a little behind
            with sd.OutputStream(samplerate=rate,channels=1,dtype='float32') as out:
                out.write((data*loudness()).reshape(-1,1))
        except Exception:
            pass              # a missing sound is never a reason to stop
        finally:
            _until = min(_until,time.monotonic()+.25)

def play(name):
    global _worker
    if name not in CUES or not on(name) or not loudness():
        return False
    import registry
    now = time.monotonic()
    if quiet and name=='scan' or registry.away() or now-_last.get(name,-9)<.6:
        return False          # the phone has its own signs, and one beep is enough
    _last[name] = now
    with _lock:
        if _worker is None:
            _worker = threading.Thread(target=_work,daemon=True)
            _worker.start()
    try:
        _waiting.put_nowait(name)
        return True
    except queue.Full:
        return False

def sounding():
    return time.monotonic()<_until
