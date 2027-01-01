"""Lumi Spark, a second voice that the user can switch on. It runs on the graphics card, in a program of its own (chatterbox-server.exe).

It is only the maker of the sound. What is said, when, and whether viewers may hear it is decided where it always was, and speech_gate plays it.
The program starts when the user asks for this voice and ends when he switches back, or when Maya ends in any way, so its 3 GB are free again.
Whatever goes wrong here raises Failed, and then kokoro_voice.py says that line with her normal voice. After three in a row this voice switches itself off.
"""
import contextlib
import ctypes
import http.client
import io
import json
import os
import re
import secrets
import shutil
import subprocess
import threading
import time
import wave
from pathlib import Path
import places
import activity
import speech_gate

HOME = places.VOICE_LAB
FILES = dict(exe='bin/chatterbox-server.exe',t3='models/t3-q8.gguf',s3='models/s3gen-f16.gguf',voice='models/lumi-spark.cbv')
RATE = 24000
NEED = 3.5                       # GB of graphics memory that must be free before it is loaded. It takes about 3.1
MOST = 3                         # so many failures in a row, and she goes back to her normal voice
LOAD = 60                        # seconds for the start and the first line
HIDDEN = 0x08000000              # no window
WARM = 'Hello, this is my other voice.'

class Failed(Exception):
    """This voice could not make the line, so the normal one says it."""

state = 'off'                    # off, loading or ready
engine = None                    # the program that runs now
misses = 0                       # failures in a row
hello = True                     # does she say that the voice is ready? Not when it comes back by itself after a start
tell = lambda text:None          # plugins/lumi_switch.py puts in here how she says something by herself
_lock = threading.RLock()        # for the four above
_one = threading.Lock()          # the program makes one line at a time
_flight = threading.Lock()
_born = None                     # the moment of speech_gate in which the line that is being made was asked for
_here = threading.local()

@contextlib.contextmanager
def plain():
    """In this thread everything is said with her normal voice: for the phone, where the health log speaks too."""
    was = getattr(_here,'plain',False)
    _here.plain = True
    try:
        yield
    finally:
        _here.plain = was

def on():
    return state=='ready' and not getattr(_here,'plain',False)

# ---- the program ----

def _job():
    """A Windows job that ends everything in it when its last handle closes. Windows closes that handle too when Maya crashes."""
    class Basic(ctypes.Structure):
        _fields_ = [('a',ctypes.c_int64),('b',ctypes.c_int64),('flags',ctypes.c_uint32),('c',ctypes.c_size_t),('d',ctypes.c_size_t),
                    ('e',ctypes.c_uint32),('f',ctypes.c_size_t),('g',ctypes.c_uint32),('h',ctypes.c_uint32)]
    class Limits(ctypes.Structure):
        _fields_ = [('basic',Basic),('io',ctypes.c_uint64*6),('more',ctypes.c_size_t*4)]
    k = ctypes.WinDLL('kernel32',use_last_error=True)
    k.CreateJobObjectW.restype = ctypes.c_void_p
    k.CreateJobObjectW.argtypes = [ctypes.c_void_p,ctypes.c_wchar_p]
    k.SetInformationJobObject.argtypes = [ctypes.c_void_p,ctypes.c_int,ctypes.c_void_p,ctypes.c_uint32]
    k.AssignProcessToJobObject.argtypes = [ctypes.c_void_p,ctypes.c_void_p]
    k.CloseHandle.argtypes = [ctypes.c_void_p]
    limits = Limits()
    limits.basic.flags = 0x2000                  # KILL_ON_JOB_CLOSE
    job = k.CreateJobObjectW(None,None)
    if not job or not k.SetInformationJobObject(job,9,ctypes.byref(limits),ctypes.sizeof(limits)):
        raise OSError('Windows made no job')
    return k,job

class Engine:
    def __init__(self):
        self.token,self.proc,self.port,self.job = secrets.token_hex(24),None,0,None

    def launch(self):
        """Start the program, hidden and only reachable from this PC. Sets port."""
        path = {k:str(HOME/v) for k,v in FILES.items()}
        # Not the whole environment: there are keys in it that this program has no use for.
        env = {k:v for k,v in os.environ.items() if k.upper() in ('SYSTEMROOT','WINDIR','PATH','TEMP','TMP','USERPROFILE','LOCALAPPDATA','APPDATA','PROGRAMDATA','SYSTEMDRIVE','COMSPEC','NUMBER_OF_PROCESSORS')}
        k,job = _job()
        self.job = k,job
        self.proc = subprocess.Popen([path['exe'],'--model',path['t3'],'--s3gen-gguf',path['s3'],'--gpu','--host','127.0.0.1','--port','0'],
            cwd=str(HOME/'bin'),env=dict(env,CHATTERBOX_ACCESS_TOKEN=self.token),stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
            text=True,errors='replace',creationflags=HIDDEN)
        if not k.AssignProcessToJobObject(job,int(self.proc._handle)):
            raise OSError('the program is not in the job')
        late = threading.Timer(LOAD,self.end)
        late.daemon = True
        late.start()
        try:
            for line in self.proc.stdout:
                if m := re.search(r'listening on http://127\.0\.0\.1:(\d+)',line):
                    self.port = int(m[1])
                    break
        finally:
            late.cancel()
        if not self.port:
            raise OSError('the program did not start')
        threading.Thread(target=self._drain,daemon=True).start()

    def _drain(self):
        with contextlib.suppress(OSError,ValueError):
            for _ in self.proc.stdout:
                pass

    def post(self,path,body,limit):
        """(status, data)"""
        line = http.client.HTTPConnection('127.0.0.1',self.port,timeout=limit)
        try:
            line.request('POST',path,json.dumps(body),{'Content-Type':'application/json','Authorization':'Bearer '+self.token})
            answer = line.getresponse()
            return answer.status,answer.read()
        finally:
            line.close()

    def make(self,words,limit):
        return self.post('/v1/generate',dict(text=words,voice_file=str(HOME/FILES['voice']),seed=114,temperature=.86),limit)

    def cancel(self):
        with contextlib.suppress(OSError,http.client.HTTPException):
            self.post('/v1/cancel',{},1)

    def end(self):
        if self.proc:
            with contextlib.suppress(OSError):
                self.proc.kill()
        if self.job:
            (k,job),self.job = self.job,None
            k.CloseHandle(job)

def free():
    """GB of graphics memory that nobody uses, or None when it can't be read."""
    import gpu
    size,used = gpu.total(),gpu.used()
    return None if size is None or used is None else max(0,size-used)/2**30

def begin():
    """Load it in the background. Returns '' when that began, 'on' when it is on or being loaded already, else why not, as she says it."""
    global state,engine,misses
    if state!='off':
        return 'on'
    if any(not (HOME/f).is_file() for f in FILES.values()):
        return 'I can not find the files of Lumi Spark, so I stay on my normal voice.'
    room = free()
    if room is not None and room<NEED:
        return f'Only {room:.1f} GB of graphics memory is free and Lumi Spark needs {NEED}, so I stay on my normal voice.'
    with _lock:
        if state!='off':
            return 'on'
        state,engine,misses = 'loading',Engine(),0
        threading.Thread(target=_load,args=(engine,),daemon=True).start()
    return ''

def _load(mine):
    global state
    try:
        import scipy.ndimage,scipy.signal        # slow the first time, so not during her first line
        mine.launch()
        status,data = mine.make(WARM,LOAD)
        if status!=200:
            raise OSError(f'answer {status}')
        finish(_wav(data))
    except Exception as exc:
        activity.event('voice','Lumi Spark did not start / '+type(exc).__name__)
        if end(mine):
            tell('Lumi Spark did not start, so I stay on my normal voice.')
        return
    with _lock:
        if engine is not mine:                   # switched back in the meantime
            mine.end()
            return
        state = 'ready'
    activity.event('voice','Lumi Spark')
    threading.Thread(target=_watch,args=(mine,),daemon=True).start()
    if hello:
        tell('This is Lumi Spark. If you want the other one back, say: switch to your normal voice.')

def end(only=None):
    """Back to the normal voice. True when there was something to end. only: just this program, not one that was started after it."""
    global state,engine,misses
    with _lock:
        if engine is None or only is not None and engine is not only:
            return False
        old,engine,state,misses = engine,None,'off',0
    old.end()
    return True

def _watch(mine):
    """Stop, a new command, the microphone and the sound button all end in speech_gate.stop. Then the line that is being made is not wanted either."""
    seen = speech_gate.epoch
    while engine is mine:
        with speech_gate._changed:
            speech_gate._changed.wait_for(lambda:speech_gate.epoch!=seen,5)
            seen = speech_gate.epoch
        while engine is mine:
            with _flight:                        # held while cancelling, so it never hits the line after it
                if _born is None or _born==speech_gate.epoch:
                    break
                mine.cancel()
            time.sleep(.03)

# ---- one line ----

def patience(words):
    """Seconds for a line. On the card it takes about a quarter of the time in which it is spoken; this is some four times that."""
    return 2.5+len(words)/30

def _missed(mine,why):
    """Another one in a row that did not work."""
    global misses
    activity.event('voice','Lumi Spark missed a line / '+why)
    with _lock:
        if engine is not mine:
            return
        misses += 1
        out = misses>=MOST
    if out and end(mine):
        tell('Lumi Spark stopped working, so I am back on my normal voice.')

def _wav(data):
    import numpy as np
    with wave.open(io.BytesIO(data)) as w:
        if (w.getframerate(),w.getnchannels(),w.getsampwidth())!=(RATE,1,2):
            raise ValueError('another kind of sound')
        return np.frombuffer(w.readframes(w.getnframes()),'<i2')/32768

def make(words):
    """The sound of these words as the program made it. Failed: say it with the normal voice. speech_gate.Dropped: nobody wants it any more."""
    global _born,misses
    mine,born = engine,speech_gate.epoch
    if state!='ready' or mine is None:
        raise Failed('not ready')
    limit = patience(words)
    if not _one.acquire(timeout=limit):
        raise Failed('busy')
    try:
        with _flight:
            _born = born
        if born!=speech_gate.epoch:
            raise speech_gate.Dropped()
        status,data = mine.make(words,limit)
        if born!=speech_gate.epoch:
            raise speech_gate.Dropped()
        if status!=200:
            raise OSError(f'answer {status}')
        x = _wav(data)
        if not len(x) or abs(x).max()<.01:
            raise ValueError('silence')
        if len(x)/RATE>4+len(words)*.16:
            raise ValueError('it went on and on')
    except (OSError,ValueError,EOFError,wave.Error,http.client.HTTPException) as exc:
        if isinstance(exc,TimeoutError):
            mine.cancel()
        if born!=speech_gate.epoch:
            raise speech_gate.Dropped() from None
        _missed(mine,type(exc).__name__)
        raise Failed(type(exc).__name__) from exc
    finally:
        with _flight:
            _born = None
        _one.release()
    with _lock:
        if engine is mine:
            misses = 0
    return x

def _level(y):
    """Her words as loud after a cough or a laugh as before it. The sound itself is turned down to a little above the words."""
    import numpy as np
    from scipy.ndimage import gaussian_filter1d as smooth
    hop = RATE//100
    n = len(y)//hop
    if n<30:
        return y
    rms = np.sqrt(np.mean(y[:n*hop].reshape(n,hop)**2,axis=1))
    there = (rms>.05*np.percentile(rms,95)).astype(float)
    if there.sum()<20:
        return y
    weight = smooth(there,22)+1e-6
    local = np.sqrt(smooth(rms**2*there,22)/weight)+1e-9            # how loud it is around each moment, without the pauses
    goal = np.median(local[there>0])
    gain = smooth(np.clip((goal/local)**.85,.3,3.5),8)
    return y*np.interp(np.arange(len(y)),np.arange(n)*hop+hop/2,gain)

def finish(x,style='',sounds=False):
    """The tone of Lumi Spark, with the same peak as her normal voice (it still sounds about 3 dB softer), and with the silence at the end that speech_gate counts on.
    sounds: there is a cough or a laugh in it. Then the loudest moment says nothing about the words."""
    import numpy as np
    y = spark(x,style)
    if sounds:
        y = _level(y)
        size = np.abs(y)
        peak = float(np.percentile(size[size>.02*size.max()],99.2)) if size.max()>0 else 1.
        y = y/(peak or 1.)*.72
        over = np.abs(y)>.7                      # the few highest tops are bent and not cut
        y[over] = np.sign(y[over])*(.7+.15*np.tanh((np.abs(y[over])-.7)/.15))
        return np.concatenate([y,np.zeros(int(RATE*.2))]).astype('float32')
    peak = float(np.max(np.abs(y))) or 1.
    return np.concatenate([y/peak*.85,np.zeros(int(RATE*.2))]).astype('float32')

def _tempo(y,tempo):
    import numpy as np
    exe = shutil.which('ffmpeg')
    if exe:
        with contextlib.suppress(OSError,subprocess.SubprocessError):
            out = subprocess.run([exe,'-loglevel','error','-f','f32le','-ar',str(RATE),'-ac','1','-i','pipe:0','-af',f'atempo={tempo}','-f','f32le','pipe:1'],
                input=y.astype('<f4').tobytes(),stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,check=True,timeout=10,creationflags=HIDDEN).stdout
            if len(out)>len(y)*2:
                return np.frombuffer(out,dtype='<f4').astype(float)
    return y                         # a little faster than meant, but she speaks

def spark(x,style='',strength=None):
    """The finishing step of the Lumi Spark Lab, copied from its tone.py: a melodic lift of the syllables, breaths and sharp consonants stay close to the source."""
    import numpy as np
    from scipy.ndimage import gaussian_filter1d as smooth
    from scipy.signal import butter,find_peaks,resample_poly,sosfilt
    x=np.asarray(x,dtype=float)
    if len(x)<1440 or not np.max(abs(x)):return x
    peak=np.max(abs(x))
    soft=style in ('Soft','Whisper','Sad','Sigh','Disappointed')
    lively=style in ('Excited','Teasing','Happy','Giggle','Surprised','Laughing','Laugh mid-line')
    if strength is None:
        strength=1.0 if soft or style in ('Laughing','Giggle','Hysterical','Laugh mid-line','Teasing') else 1.105
    # 40 ms frames, 10 ms steps. Estimate voicing and relative pitch by autocorrelation.
    low=sosfilt(butter(3,1450,fs=24000,output='sos'),x)
    a=np.lib.stride_tricks.sliding_window_view(np.pad(low,(480,480)),960)[::240]
    spec=np.fft.rfft(a*np.hanning(960),2048)
    ac=np.fft.irfft(abs(spec)**2,2048)[:,:200]
    k=ac[:,46:185].argmax(axis=1)+46
    rms=np.sqrt(np.mean(a*a,axis=1))
    conf=ac[np.arange(len(k)),k]/(ac[:,0]+1e-10)
    v=np.clip((conf-.27)*2.7,0,1)*np.clip(rms/(.045*rms.max()+1e-9),0,1)
    voice=smooth(v,2.6)
    # Follow the original pitch contour and emphasize only confident accents.
    note=-12*np.log2(k)
    delta=note-(np.median(note[v>.65]) if (v>.65).any() else np.median(note))
    contour=smooth(np.clip(delta,-4,4)*v,3)
    energy=smooth(rms,3)
    peaks=find_peaks(energy,distance=18,prominence=.105*energy.max())[0]
    accents=np.zeros(len(k))
    frames=np.arange(len(k))
    for i in peaks:
        u=(frames-i)/7
        accents+=np.exp(-.5*u*u)-.57*np.exp(-.5*((u-1.45)/1.1)**2)
    lift=1.45 if soft else 2.15
    shape=(.25 if soft else .58 if lively else .45)*accents+.10*contour
    pitch=np.clip((lift+shape)*strength,.5,3.15)*(.28+.72*voice)
    rate=2**(np.interp(np.arange(len(x)),frames*240,pitch)/12)
    clock=np.cumsum(1/rate)
    up=resample_poly(x,3,1)
    y=np.interp(np.interp(np.arange(1,clock[-1]),clock,np.arange(len(x)))*3,np.arange(len(up)),up)
    y=_tempo(y,(1.004 if soft else 1.051 if lively else 1.036)*len(y)/len(x))
    # Tame sibilance without darkening the whole voice.
    top=sosfilt(butter(2,6100,fs=24000,btype='highpass',output='sos'),y)
    def level(z):
        e=np.sqrt(np.add.reduceat(z*z,np.arange(0,len(z),120))/120)
        return smooth(e,2.2)
    ratio=level(top)/(level(y)+.001*peak)
    y-=top*np.interp(np.arange(len(y)),np.arange(len(ratio))*120,np.clip(.55*ratio,0,.4))
    return y*peak/(np.max(abs(y))+1e-10)

# ---- the words ----

TAGS = dict(laugh='laugh',giggle='chuckle',chuckle='chuckle',sigh='sigh',gasp='gasp',cough='cough',throat='clear throat',groan='groan',sniff='sniff',shush='shush',whisper='whispering',whispering='whispering',
            sarcastic='sarcastic',happy='happy',angry='angry',surprised='surprised',crying='crying')
STYLE = dict(laugh='Laughing',chuckle='Giggle',sigh='Sigh',gasp='Surprised',whispering='Whisper',happy='Happy',surprised='Surprised',crying='Sad')
MOOD = dict(happy='Happy',laughing='Laughing',smug='Teasing',shocked='Surprised',angry='',blush='Soft',thinking='',sad='Sad')
def tagged(text):
    """'<sigh> Fine.' as this voice wants it: ('[sigh] Fine.', 'Sigh'). Square brackets that were in the text are gone before this."""
    style = ''
    def put(m):
        nonlocal style
        tag = TAGS.get(m[1].strip().lower())
        if not tag:
            return ' '
        style = style or STYLE.get(tag,'')
        return f' [{tag}] '
    text = re.sub(r'<([^<>]*)>',put,re.sub(r'[\[\]]',' ',text))
    return ' '.join(re.sub(r'[<>]',' ',text).split()),style

# What she does with her voice besides the words: mood -> ((sign, how often, where), ...). The first that gets its turn is used, at most one sound and one colour in a line
DRESS = dict(laughing=(('laugh',.75,'end'),('chuckle',1.,'start')),smug=(('chuckle',.35,'end'),('sigh',.12,'start')),shocked=(('gasp',.85,'start'),),angry=(('sigh',.6,'start'),),
    blush=(('chuckle',.4,'start'),),sad=(('sigh',.6,'start'),),thinking=(('sigh',.15,'start'),),happy=(('chuckle',.14,'start'),))
COLOUR = dict(smug=('sarcastic',.6),shocked=('surprised',1.),angry=('angry',.8),happy=('happy',.5))
_sounds = []                     # (when, which) of the last ones, so that it never becomes a habit
# What she says decides the sound: (words in her line, sign, how often, where). before: in the middle of the sentence, right before the word. after: behind its part of the sentence. start: before she begins.
ACTS = (
    (r"definitely|technically|totally|obviously|of course|i swear|trust me|i promise|i (?:would )?never|not my fault|was(?:n't| not) me|hypothetically|allegedly|for a friend|innocent",'cough',.75,'before'),
    (r"burn(?:ed|t|ing|s)?|smoke\w*|smoking|dust\w*|garlic|ash(?:es)?|spicy|chil+i|coal|carbon|fumes",'cough',.85,'after'),
    (r"traged\w*|tragic|disaster\w*|crimes?|betray\w*|doom\w*|curse[ds]?|catastroph\w*|scandal\w*|ruined|nightmare|villain|destiny|unforgivable|outrage\w*|dramatic|horrif\w*",'cough',.7,'after'),
    (r"verdict|ladies and gentlemen|announce\w*|attention|officially|i declare|judge|court|rule number|important|speech|for the record",'throat',.65,'start'),
    (r"secret|between us|don't tell|do not tell|nobody knows|nobody must know|whisper\w*|quiet",'shush',.5,'start'),
    (r"mondays?|homework|alarm clock|taxes|meetings?|waiting|paperwork|laundry|dishes|vacuum\w*",'groan',.35,'start'),
    (r"goodbye|farewell|onions?|so beautiful|touching|emotional|last slice|i miss",'sniff',.45,'after'),
)
_ACTS = tuple((re.compile(rf'\b(?:{words})(?!\w)',re.I),*rest) for words,*rest in ACTS)
GAP = dict(cough=40,throat=90,shush=120,groan=120,sniff=120)
# What somebody said to her can be the reason too: smoke in the kitchen, or a question that she would rather not answer
_CAUGHT = re.compile(r"\b(?:be honest|was it you|were you|who (?:ate|took|broke|stole|did)|your fault|you (?:lied?|cheat\w*|forgot|ate|stole|broke)|(?:did|have|do) you (?:\w+ )?(?:eat|eaten|take|taken|steal|stolen|lie|lied|hide|hidden|break|broken|delete|deleted|forget|forgotten|cheat|like robin))\b|"+ACTS[1][0]+'|'+ACTS[2][0],re.I)
def _middle(text,many):
    """The sound at the first small pause, or after the first words."""
    cut = re.search(r'[,;:.!?]+(?= \S)',text)
    at = cut.end() if cut else next((m.start() for n,m in enumerate(re.finditer(' ',text)) if n==1),0)
    return f'{text[:at]} {many}{text[at:]}' if at else f'{many} {text}'
def act(text,mood,rng,about=''):
    """A cough, a cleared throat, a sniff: where the words ask for it, and by herself. Nobody can order one."""
    if mood in ('','sad') or re.match(r'\W*(?:thank|welcome|happy birthday)',text,re.I):
        return text
    now = time.monotonic()
    if any(now-at<9 for at,_ in _sounds):
        return text
    for words,sign,often,place in _ACTS:
        m = words.search(text)
        if not m or any(which==sign and now-at<GAP[sign] for at,which in _sounds) or rng.random()>=often:
            continue
        _sounds.append((now,sign))
        if place=='start':
            at = max((e.end() for e in re.finditer(r'[.!?]+ +',text[:m.start()])),default=0)          # the sentence with the word in it
            return f'{text[:at]}<{sign}> {text[at:]}'
        many = f'<{sign}> <{sign}>' if sign=='cough' and rng.random()<.45 else f'<{sign}>'
        if place=='before' and m.start():
            return f'{text[:m.start()].rstrip()} {many} {text[m.start():]}'
        cut = re.search(r'[,;:.!?]+(?= )',text[m.end():])           # the next small pause
        if cut:
            at = m.end()+cut.end()
            text = f'{text[:at]} {many}{text[at:]}'
            if sign=='cough' and rng.random()<.35 and (later := re.search(r', (?=\w)',text[at+len(many)+2:])):         # and it does not stop
                at += len(many)+2+later.end()
                text = f'{text[:at]}<cough> {text[at:]}'
            return text
        space = text.rfind(' ',0,m.start())
        return f'{text[:space]} {many}{text[space:]}' if space>0 else f'{many} {text}'
    if about and len(text.split())>3 and _CAUGHT.search(about) and not any(which=='cough' and now-at<GAP['cough'] for at,which in _sounds) and rng.random()<.7:
        _sounds.append((now,'cough'))
        return _middle(text,'<cough> <cough>' if rng.random()<.45 else '<cough>')
    return text

def dress(text,mood='',rng=None,about=''):
    """The line with the sounds and the colour of its mood, as signs for this voice only. Nobody sees them. What the brain put in itself stays."""
    import random
    rng = rng or random
    text = ' '.join(str(text).split())
    if re.search(r'<\w+>',text):
        return text
    now = time.monotonic()
    del _sounds[:-12]
    acted = act(text,mood,rng,about)
    if acted!=text:
        return f'{acted} <laugh>' if mood=='laughing' and not any(now-at<22 and which=='laugh' for at,which in _sounds) and not _sounds.append((now,'laugh')) else acted          # a joke keeps its laugh
    one = len(re.split(r'(?<=[.!?]) +',text))==1
    for sign,often,place in DRESS.get(mood,()):
        if rng.random()>=often or any(now-at<(22 if which==sign else 7) for at,which in _sounds):
            continue
        _sounds.append((now,sign))
        if place=='end' and not one:
            text = f'{text} <{sign}>'
        elif sign=='laugh' and one:
            text = f'<{sign}> {text}' if rng.random()<.4 else f'{text} <{sign}>'
        else:
            text = f'<{sign}> {text}'
        break
    colour = COLOUR.get(mood)
    if colour and '<' not in text and rng.random()<colour[1]:
        text = f'<{colour[0]}> {text}'
    return text

END = re.compile(r'(?<=[.!?\u2026])["\')]*\s+(?=[<"\'(]?[A-Z0-9<])')
SHORT = re.compile(r'\b(?:mr|mrs|ms|dr|st|vs|no|etc|e\.g|i\.e)\.$',re.I)
def pieces(text,first=25,size=180,most=300):
    """A long text in parts, cut at the ends of sentences. The first one is short, so she begins soon; the others are made while she speaks."""
    out,now = [],''
    for part in END.split(' '.join(str(text or '').split())):
        while len(part)>most:                    # a sentence without an end
            at = max(part.rfind(', ',40,most),part.rfind('; ',40,most))
            at = at+1 if at>0 else part.rfind(' ',40,most) if part.rfind(' ',40,most)>0 else most
            out,now,part = out+[now] if now else out,part[:at],part[at:].strip()
        full = len(now)>=(size if out else first) or len(now)+len(part)>=most
        if now and full and not SHORT.search(now):
            out,now = out+[now],part
        else:
            now = f'{now} {part}'.strip()
    out = out+[now] if now else out
    for n in range(len(out)-1,0,-1):             # a laugh behind the last word belongs to it
        if re.fullmatch(r'(?:\s*<\w+>\s*)+',out[n]):
            out[n-1] = f'{out[n-1]} {out.pop(n)}'
    return out
