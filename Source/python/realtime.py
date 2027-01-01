"""RealtimeTTS and RealtimeSTT for JARVIS, both optional, both on this PC. They run in a Python of their own, see realtime_worker.py.

When something is missing or breaks here, voice.py goes on with the voices and ears it always had."""
import json
import os
import queue
import subprocess
import sys
import threading
import time
import places
from config import BASE,STT_ENGINE,TTS_ENGINE,VOICE,env,CODE
from ms_tts import plain
from realtime_worker import HEAD,Pipe

PLACE = places.ROOT/'.venv-realtime'
PATIENCE = 12          # seconds until the first sound
STALL = 8

class RealtimeError(Exception):
    """Nothing came. Another voice takes over."""

def python():
    return PLACE/('Scripts/python.exe' if os.name=='nt' else 'bin/python')

class Line:
    """The other process. told: called with each JSON message, in the reading thread."""
    def __init__(self,what,told=None,sound=None,online=False):
        self.ready,self.gone,self.about,self.trouble = threading.Event(),threading.Event(),{},''
        self.told,self.sound = told or (lambda data:None),sound or (lambda kind,ticket,data:None)
        names = ('REALTIME_ENGINE','REALTIME_VOICE','REALTIME_SPEED','PIPER_PATH')
        extra = {k:env(k,'') for k in names if env(k,'').strip()}
        if what=='stt':
            extra['REALTIME_STT_OPTIONS'] = json.dumps(dict(model=env('REALTIME_STT_MODEL','').strip() or 'small.en',wake_words=env('REALTIME_WAKE_WORD','').strip().lower() or 'jarvis',initial_prompt=__import__('hearing').PROMPT))
        # The models are already here after the setup, so nothing asks the internet while JARVIS runs.
        extra.update(REALTIME_PIPER_MODEL=str(VOICE),**({} if online else dict(HF_HUB_OFFLINE='1')))
        keep = {k:v for k,v in os.environ.items() if k.upper() in ('PATH','SYSTEMROOT','WINDIR','TEMP','TMP','USERPROFILE','HOME','APPDATA','LOCALAPPDATA','HOMEDRIVE','HOMEPATH','COMSPEC','PATHEXT','NUMBER_OF_PROCESSORS','PROGRAMDATA','PROGRAMFILES','PYTHONPATH','HF_HOME','HTTPS_PROXY','LANG')}
        self.process = subprocess.Popen([str(python()),'-B',str(CODE/'realtime_worker.py'),what],cwd=BASE,env=dict(keep,PYTHONIOENCODING='utf-8',**extra),
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=None if online else subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        self.pipe = Pipe(self.process.stdout,self.process.stdin)
        threading.Thread(target=self.read,daemon=True).start()

    def read(self):
        try:
            for kind,ticket,data in self.pipe.packets():
                if kind!=b'J':
                    self.sound(kind,ticket,data)
                    continue
                said = json.loads(data)
                if said.get('ready'):
                    self.about = said
                    self.ready.set()
                self.trouble = said.get('failed') or self.trouble
                self.told(said)
        except (OSError,ValueError):
            pass
        self.ready.clear()
        self.gone.set()
        self.told(dict(gone=True))

    def alive(self):
        return self.ready.is_set() and self.process.poll() is None

    def send(self,kind,ticket=0,data=b''):
        try:
            self.pipe.send(kind,ticket,data)
            return True
        except (OSError,ValueError):
            self.ready.clear()
            return False

    def close(self):
        self.ready.clear()
        try:
            self.process.stdin.close()
            self.process.wait(1)
        except (OSError,subprocess.TimeoutExpired):
            self.process.kill()

class Voice:
    """The same way to speak as qwen_tts and ms_tts: play(text, language, write, stopped)."""
    def __init__(self):
        self.line,self.tries,self.looked = None,0,-99
        self.rate,self.first,self.name = 24000,None,'Kokoro'
        self.ticket,self.inbox,self.lock = 0,queue.Queue(),threading.Lock()

    def wanted(self):
        return TTS_ENGINE=='realtime' and python().is_file()

    def ready(self,lang='en'):
        return lang=='en' and bool(self.line) and self.line.alive()

    def look_later(self):
        """Starts it in the background. Three failures in a row are enough."""
        with self.lock:
            if not self.wanted() or self.line and not self.line.gone.is_set() or self.tries>=3 or time.monotonic()-self.looked<5:
                return
            self.looked = time.monotonic()
            self.tries += 1
            try:
                self.line = Line('tts',self.told,lambda *packet:self.inbox.put(packet))
            except OSError:
                self.line = None

    def told(self,said):
        if said.get('ready'):
            self.rate = int(said.get('rate') or 24000)
            self.name = str(said.get('engine') or 'realtime').capitalize()
        elif said.get('gone'):
            self.inbox.put((b'G',0,b''))
        elif said.get('error'):
            self.inbox.put((b'E',said.get('id') or 0,str(said['error']).encode()))

    def stop(self):
        """The rest of the sentence is not needed any more."""
        if self.ready():
            self.line.send(b'X',self.ticket)

    def play(self,text,lang,write,stopped,more=None):
        """Hands over sound as it comes. more() gives the next sentence that is waiting, or None: it is made while this one is still heard,
        so there is no pause in between. Raises RealtimeError when nothing, or only a part, came."""
        text = plain(text).strip()
        if not text or stopped():
            return
        if not self.ready(lang):
            raise RealtimeError('The local voice is not running')
        self.ticket += 1
        ticket,begun,open_,heard = self.ticket,time.perf_counter(),1,False
        self.first = None
        if not self.line.send(b'T',ticket,text.encode()):
            raise RealtimeError('The local voice stopped')
        fed = time.perf_counter()
        try:
            while open_:
                if stopped():
                    self.stop()
                    return
                extra = more() if more and open_<4 else None
                if extra and plain(extra).strip() and self.line.send(b'T',ticket,plain(extra).strip().encode()):
                    open_ += 1
                try:
                    kind,of,data = self.inbox.get(timeout=.02)
                except queue.Empty:
                    if time.perf_counter()-fed>(STALL if heard else PATIENCE):
                        self.line.close()
                        raise RealtimeError('The local voice does not answer') from None
                    continue
                if kind==b'G':
                    raise RealtimeError('The local voice stopped')
                if of!=ticket:
                    continue
                if kind==b'P' and data:
                    if not heard:
                        heard,self.first = True,time.perf_counter()-begun
                        self.tries = 0
                    if not write(data):
                        self.stop()
                        return
                elif kind==b'E':
                    raise RealtimeError(data.decode('utf-8','replace')[:80])
                elif kind==b'D':
                    open_ -= 1
                fed = time.perf_counter()           # playing took time, which is not the voice's fault
            if not heard:
                raise RealtimeError('The local voice sent no sound')
        finally:
            if stopped():
                self.stop()

tts = Voice()

class Ears:
    """RealtimeSTT with the wake word. feed() gets every bit of the microphone, events() gives what it noticed."""
    def __init__(self,online=False):
        self.box = queue.Queue()
        self.waiting = bytearray()
        self.line = Line('stt',self.box.put,online=online)
    def alive(self):
        return self.line.alive()
    def feed(self,raw):
        self.waiting += raw
        if len(self.waiting)>=1024:                  # 32 ms, the piece that its own detector works with
            size = len(self.waiting)//1024*1024
            self.line.send(b'A',0,bytes(self.waiting[:size]))
            del self.waiting[:size]
    def wake(self):
        self.line.send(b'W')
    def abort(self):
        self.line.send(b'X')
        self.events()
    def events(self):
        rows = []
        while True:
            try:
                rows.append(self.box.get_nowait())
            except queue.Empty:
                return rows
    def close(self):
        self.line.close()

_ears,_tries = None,0
def ears():
    """The running ears, kept when the page is reloaded. None when they are not installed, not wanted, or keep failing."""
    global _ears,_tries
    if _ears and not _ears.line.gone.is_set():
        return _ears
    # Its wake words are a fixed list without Maya, so it only runs with a word of that list in REALTIME_WAKE_WORD
    if STT_ENGINE!='realtime' or not env('REALTIME_WAKE_WORD','').strip() or _tries>=3 or not python().is_file():
        return None
    _tries += 1
    try:
        _ears = Ears()
    except OSError:
        _ears = None
    return _ears

class Echo:
    """Tells the user's voice from JARVIS's own voice out of the loudspeakers.

    It knows how loud he speaks right now, and learns how much of that comes back into the microphone. Something clearly louder than
    that is the user. With a headset nearly nothing comes back, so then every word counts."""
    LEARN = 40                 # pieces of 20 ms of his voice before it dares to judge
    def __init__(self):
        self.said,self.seen,self.back = [],[],None
        self.lock = threading.Lock()
    def out(self,level,now):
        """How loud a piece of his speech is, and when it is heard."""
        with self.lock:
            self.said.append((now,level))
            if len(self.said)>200:
                del self.said[:100]
    def user(self,mic,now):
        """True when this piece of the microphone is louder than his own voice can be."""
        with self.lock:
            near = max((level for t,level in self.said if now-.35<=t<=now+.12),default=0)
        if near<200:
            return self.back is not None and mic>max(300,self.back*400)
        part = mic/near
        if self.back is None:
            self.seen.append(part)
            if len(self.seen)>=self.LEARN:
                self.back = max(.002,sorted(self.seen)[int(len(self.seen)*.9)])
            # While it learns, a microphone much louder than her own voice is already the user.
            return mic>300 and part>1.35
        if part<=self.back*2.2:                      # his own voice: follow slow changes, such as the volume knob
            self.back = max(.002,self.back*(1.04 if part>self.back else .995))
        else:
            self.back *= 1.01                        # if it stays this loud, it was the volume after all
        expected = near*self.back
        if self.back<0.05:                           # a headset: almost nothing comes back, so a real word counts
            return mic>max(300,expected*8,expected+200)
        # Loudspeakers: a TV or a guest near the echo must not count. Only a clear jump above the echo is the user.
        return mic>300 and mic>expected*2.8 and mic>expected+700
