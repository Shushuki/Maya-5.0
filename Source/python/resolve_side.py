"""The side of Jarvis that talks to DaVinci Resolve Studio. It runs as its own small program for one job at a time:
JSON on stdin, JSON on stdout. Resolve's library can take a whole Python program down with it, and then only this one is gone.

Made for and tried with Resolve Studio 20.3.1. What its scripting cannot do is done here in another way:
- Remove Silence and Detect Music Beats have no script command. The pauses and beats are found here, in the sound itself.
- A speed ramp has no script command. A montage is imported as an FCPXML file, where every clip can have a real retime curve.
  In a timeline that exists already, Fusion's TimeStretcher does it inside the clip. The sound keeps its own speed.
- Magic Mask wants a click in the viewer. The click is put in through a grade file (resolve_mask.drx), and then Resolve tracks it.
- A Fusion composition that is changed while it is open does not reach the viewer. An imported .comp file does."""
import json
import math
import os
import re
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

RATE = 16000                 # samples per second of the sound that is listened to
HOP = 160                    # 10 ms
QUIET = getattr(subprocess,'CREATE_NO_WINDOW',0)|getattr(subprocess,'BELOW_NORMAL_PRIORITY_CLASS',0)
BACKUPS,MADE = 'Jarvis backups','Jarvis'                 # folders in the media pool
CAPTIONS = 'Captions'                                    # the name of the video track with the highlighted words
COMP = 'Jarvis'                                          # the name of a Fusion composition that Jarvis made
BEAT,EVENT = 'jarvis-beat','jarvis-event'                # in the custom data of a marker
FORMAT = 2
CLOSED = 'DaVinci Resolve is not open. Open it with your project, then ask me again.'

class Trouble(RuntimeError):
    """A sentence for the user."""

# ---- time ----

def timecode(frame,fps,drop=False):
    """Frame number -> 01:00:00:00, and with drop frame 01:00:00;00"""
    whole = round(fps)
    if drop and whole in (30,60):
        skip = whole//15
        ten,rest = divmod(frame,whole*600-skip*9)
        frame += skip*9*ten+(skip*((rest-skip)//(whole*60-skip)) if rest>=skip else 0)
    s = frame//whole
    return f'{s//3600:02d}:{s//60%60:02d}:{s%60:02d}{";" if drop else ":"}{frame%whole:02d}'

def frames(code,fps,drop=False):
    """01:00:00:00 -> frame number"""
    h,m,s,f = map(int,re.split('[:;]',code))
    whole = round(fps)
    out = (h*3600+m*60+s)*whole+f
    if drop and whole in (30,60):
        minutes = h*60+m
        out -= whole//15*(minutes-minutes//10)
    return out

# ---- sound ----

def sound(path,start=0,length=None,rate=RATE):
    """A part of a file as mono samples. Empty when there is no sound in it."""
    import numpy as np
    done = subprocess.run(['ffmpeg','-hide_banner','-nostdin','-loglevel','error','-ss',f'{max(0,start):.6f}',*(['-t',f'{length:.6f}'] if length else []),'-i',str(path),
                           '-map','0:a:0','-ac','1','-ar',str(rate),'-f','f32le','-'],capture_output=True,creationflags=QUIET,timeout=900)
    if done.returncode and not done.stdout:
        if b'matches no streams' in done.stderr:
            return np.zeros(0,np.float32)
        raise Trouble(f'I cannot hear the sound of {Path(path).name}.')
    return np.frombuffer(done.stdout,np.float32)

def loudness(y):
    """dB for every 10 ms, a little smoothed."""
    import numpy as np
    n = len(y)//HOP
    if not n:
        return np.zeros(0)
    power = (y[:n*HOP].reshape(n,HOP).astype(np.float64)**2).mean(1)
    power = np.convolve(power,np.ones(3)/3,'same')
    return 10*np.log10(power+1e-10)

def threshold(db):
    """Between the noise of the room and the voice, or None when there is no clear difference."""
    import numpy as np
    if len(db)<30:
        return None
    low,high = np.percentile(db,8),np.percentile(db,92)
    return float(max(low+.35*(high-low),high-38)) if high-low>=12 else None

def pauses(db,limit,least=.5,before=.12,after=.18):
    """[(start, end)] in seconds of what can go. Some room stays around the words: after the last one, and before the next one."""
    out,start = [],None
    n = len(db)
    for i in range(n+1):
        silent = i<n and db[i]<limit
        if silent and start is None:
            start = i
        elif not silent and start is not None:
            # A click or a breath shorter than 60 ms does not end a pause
            if i<n and i+6<n and all(db[i+k]<limit for k in range(4,7)) and i-start>10:
                continue
            a,b = start*HOP/RATE,i*HOP/RATE
            if b-a>=least:
                a,b = a+(after if start else 0),b-(before if i<n else 0)
                if b-a>=.08:
                    out.append((a,b))
            start = None
    return out

def beats(y,rate=22050):
    """(beats per minute, [seconds], number of the first beat of a bar). Listens for where the sound changes, then for the steady pulse in that."""
    import numpy as np
    from scipy.signal import stft
    hop = 256
    if len(y)<rate*3:
        raise Trouble('That music is too short to find a beat in.')
    f,_,z = stft(y,rate,nperseg=1024,noverlap=1024-hop,boundary=None,padded=False)
    mag = np.log1p(200*np.abs(z))
    change = np.maximum(0,np.diff(mag,axis=1,prepend=mag[:,:1]))
    onset,bass = change.mean(0),change[f<160].mean(0)
    onset = onset+.6*bass
    size = int(rate/hop*.8)
    onset = np.maximum(0,onset-np.convolve(onset,np.ones(size)/size,'same'))
    if onset.std()<1e-4:
        raise Trouble('I hear no beat in that.')
    onset = onset/onset.std()
    speed = rate/hop
    n = len(onset)
    size = 2**math.ceil(math.log2(2*n))
    auto = np.fft.irfft(np.abs(np.fft.rfft(onset,size))**2)[:n]/np.arange(n,0,-1)
    lags = np.arange(int(speed*60/200),min(n-1,int(speed*60/60))+1)
    multi = np.array([auto[l]+.5*auto[min(n-1,2*l)]+.25*auto[min(n-1,4*l)] for l in lags])
    prior = np.exp(-.5*(np.log2(60*speed/lags/125)/.7)**2)
    lag = int(lags[np.argmax(multi*prior)])
    # Finer than one step: far away beats show the exact length
    best,period = -1e9,float(lag)
    phase = np.arange(n)
    for p in np.arange(lag-1,lag+1.01,.02):
        value = abs((onset*np.exp(-2j*np.pi*phase/p)).sum())
        if value>best:
            best,period = value,p
    # The best chain of beats: on strong changes, and evenly spaced
    score,back = onset.copy(),np.full(n,-1)
    near,far = round(period*.6),round(period*1.6)
    steps = np.arange(near,far+1)
    cost = -120*np.log(steps/period)**2
    for i in range(near,n):
        k = steps[steps<=i]
        value = score[i-k]+cost[:len(k)]
        j = int(np.argmax(value))
        if value[j]>0:
            score[i] += value[j]
            back[i] = i-k[j]
    tail = max(0,n-far)
    i = tail+int(np.argmax(score[tail:]))
    found = []
    while i>=0:
        found.append(i)
        i = back[i]
    found = np.array(found[::-1])
    # Beats before the music starts or after it ends are only guesses
    strong = onset[np.clip(found[:,None]+np.arange(-2,3),0,n-1)].max(1)
    loud = np.flatnonzero(strong>.25*np.median(strong))
    found = found[loud[0]:loud[-1]+1] if len(loud) else found
    bar = max(range(4),key=lambda o:bass[found[o::4]].mean() if len(found[o::4]) else -1)
    # The middle of a window lies half a window after its start, and a change shows as soon as the window reaches it
    times = [max(0.,float(i*hop+512+128)/rate) for i in found]
    length = np.median(np.diff(times)) if len(times)>2 else period/speed
    steady = float(np.polyfit(np.arange(len(times)),times,1)[0]) if len(times)>8 else float(length)
    return round(60/(steady if abs(steady-length)<.02*length else length),1),times,bar

# ---- Fusion ----

def curve(n,hits,rise,hold,fall):
    """0..1 for every frame: up before a hit is over, and down again. Hits close together do not add up."""
    out = [0.]*n
    for h in hits:
        for f in range(max(0,h),min(n,h+rise+hold+fall+1)):
            d = f-h
            v = d/max(1,rise) if d<rise else 1. if d<=rise+hold else 1-(d-rise-hold)/max(1,fall)
            v = min(1.,max(0.,v))
            out[f] = max(out[f],v*v*(3-2*v))
    return out

def zoomed(size,x,y):
    """Where the middle of the picture goes, so that (x, y) comes to the middle of the screen and no edge shows. 0..1 from the top left; Fusion counts up."""
    room = (size-1)/2
    return .5-max(-room,min(room,size*(x-.5))),.5-max(-room,min(room,size*(.5-y)))

def move(a,b,rise,fall,size,path=()):
    """One zoom: it goes in from frame a, and is out again on frame b. rise or fall 0: it is in already, or it stays in.
    path: [(frame, x, y)] of what it stays on. Returns [[frame, size, x, y, smooth]], where smooth is about the way to the next one."""
    path = sorted(path) or [(a,.5,.5)]
    def spot(f):
        for (f0,x0,y0),(f1,x1,y1) in zip(path,path[1:]):
            if f0<=f<=f1:
                k = (f-f0)/max(1,f1-f0)
                return x0+(x1-x0)*k,y0+(y1-y0)*k
        return path[0][1:] if f<path[0][0] else path[-1][1:]
    long = max(2,b-a)
    if rise+fall>long:
        rise,fall = (max(1,round(v*long/(rise+fall))) if v else 0 for v in (rise,fall))
        fall = min(fall,long-rise)
    top,end = a+rise,a+long-fall
    keys = [[a,1,.5,.5,True]] if rise else []
    for f in sorted({top,end}|{p[0] for p in path if top<p[0]<end}):
        keys.append([f,size,*zoomed(size,*spot(f)),False])
    if fall:
        keys[-1][4] = True
        keys.append([a+long,1,.5,.5,False])
    return keys

def together(moves,new):
    """All zooms of a clip. A new one takes the place of what it touches."""
    return sorted([m for m in moves if m[-1][0]<=new[0][0] or m[0][0]>=new[-1][0]]+[new])

def keyed(name,moves,which):
    """A curve with only the keyframes that matter, so they can be moved by hand in Fusion."""
    keys = []
    for k in (k for m in moves for k in m):
        if keys and keys[-1][0]==k[0]:
            if k[1]>=keys[-1][1]:
                keys[-1] = k
        else:
            keys.append(k)
    rows = []
    for n,k in enumerate(keys):
        v,parts = k[which],[]
        for other,smooth,hand in ((keys[n-1] if n else None,n and keys[n-1][4],'LH'),(keys[n+1] if n+1<len(keys) else None,k[4],'RH')):
            if other:
                # A flat handle starts and stops softly. A handle that points at the next one makes a straight line
                parts.append(f'{hand} = {{ {k[0]+(other[0]-k[0])/3:.4f}, {v if smooth else v+(other[which]-v)/3:.6g} }}')
        rows.append(f'[{k[0]}] = {{ {v:.6g}, '+', '.join(parts+['Flags = { }'])+' }')
    return f' {name} = BezierSpline {{ KeyFrames = {{ '+', '.join(rows)+' } },\n'

def flash(n,windows,step):
    """1 is the picture and 0 is black, for every frame: iif(floor(time / 5) % 2 == 0, 1, 0), but only inside the windows."""
    out = [1.]*n
    for a,b in windows:
        for f in range(max(0,a),min(n,b)):
            out[f] = 1. if (f-a)//step%2 else 0.
    return out

def points(values):
    """Only the frames where a line bends."""
    keep = [(0,values[0])] if values else []
    for i in range(1,len(values)-1):
        if abs((values[i]-values[i-1])-(values[i+1]-values[i]))>1e-5:
            keep.append((i,values[i]))
    return keep+([(len(values)-1,values[-1])] if len(values)>1 else [])

def ramp(n,hits,slow,wide):
    """Which source frame every frame shows: slow around the hits, faster in between, and on the last frame in step again."""
    calm = [0.]*n
    for h in hits:
        for f in range(max(0,h-wide),min(n,h+wide+1)):
            d = abs(f-h)/max(1,wide)
            v = 1 if d<.6 else (1-d)/.4
            calm[f] = max(calm[f],v*v*(3-2*v))
    inside = sum(calm)
    # speed = fast*(1-calm)+slow*calm, and all of it together is as long as before
    fast = (n-slow*inside)/max(1.,n-inside)
    if inside>=.9*n or fast>4:
        slow = max(slow,(n-4*(n-inside))/max(1.,inside)) if inside<.9*n else 1.
        fast = (n-slow*inside)/max(1.,n-inside)
    out,at = [],0.
    for c in calm:
        out.append(at)
        at += fast*(1-c)+slow*c
    return [v*(n-1)/out[-1] if out[-1] else 0. for v in out]

def rush(n,low=.55,high=2.4):
    """A ramp for a clip in a montage: it starts slowly and races into the next cut. [(frame, source frames since the start)]"""
    return [(round(x*n),n*(low*x+(high-low)*x**4/4)) for x in (0,.25,.5,.75,.9,1)]

def punch(at,fps,size=1.25,until=None):
    """A short zoom on a beat or a marker. until: the next one, so they do not run into each other."""
    s = lambda v:max(1,round(v*fps))
    return move(at,min(at+s(.75),until or 1e9),s(.1),s(.3),size)

def spline(name,values):
    keys = ', '.join(f'[{f}] = {{ {v:.6g}, Flags = {{ Linear = true }} }}' for f,v in points(values))
    return f' {name} = BezierSpline {{ KeyFrames = {{ {keys} }} }},\n'

def composition(recipe):
    """The text of a .comp file. Frames in a recipe are frames of the source, counted from the start of the clip."""
    n = recipe['frames']
    rate = recipe['fps']
    s = lambda seconds:max(1,round(seconds*rate))
    tools,last = [],'MediaIn1'
    def add(name,kind,fields,extra=''):
        nonlocal last
        tools.append(f' {name} = {kind} {{ Inputs = {{ {fields} Input = Input {{ SourceOp = "{last}", Source = "Output", }}, }}, }},\n{extra}')
        last = name
    link = lambda field,name:f'{field} = Input {{ SourceOp = "{name}", Source = "Value", }},'
    if recipe.get('ramp'):
        # 1 blends two frames. 2 needs the OpticalFlow tool in front of it, and with that the viewer of Resolve 20.3 hangs again and again
        add('Ramp','TimeStretcher',link('SourceTime','RampTime')+' InterpolateBetweenFrames = Input { Value = 1, },',spline('RampTime',ramp(n,recipe['ramp'],recipe.get('slow',.35),s(.45))))
    if recipe.get('zoom'):
        moves = recipe['zoom']
        add('Zoom','Transform',link('Size','ZoomSize')+' '+link('Center','ZoomPath')+' Edges = Input { Value = 3, },',keyed('ZoomSize',moves,1)+
            f" ZoomPath = XYPath {{ ShowKeyPoints = false, DrawMode = \"ModifyOnly\", Inputs = {{ {link('X','ZoomX')} {link('Y','ZoomY')} }}, }},\n"+keyed('ZoomX',moves,2)+keyed('ZoomY',moves,3))
    if recipe.get('shake'):
        add('Shake','CameraShake','XDeviation = Input { Value = 0.22, }, YDeviation = Input { Value = 0.22, }, RotationDeviation = Input { Value = 0.12, }, Randomness = Input { Value = 0.6, }, '
            'Speed = Input { Value = 1, }, Edges = Input { Value = 3, }, '+link('OverallStrength','ShakeStrength'),spline('ShakeStrength',curve(n,recipe['shake'],1,s(.08),s(.35))))
    if recipe.get('blink'):
        step = max(1,round(5*recipe.get('per',1)))              # five frames of the timeline
        if recipe['blink']==[[0,n]]:
            add('Blink','BrightnessContrast',f'Gain = Input {{ Expression = "iif(floor(time / {step}) % 2 == 0, 1, 0)", }},')
        else:
            add('Blink','BrightnessContrast',link('Gain','BlinkGain'),spline('BlinkGain',flash(n,recipe['blink'],step)))
    note = json.dumps(dict(recipe,format=FORMAT),separators=(',',':')).encode().hex()
    return (f'Composition {{\n CurrentTime = 0,\n RenderRange = {{ 0, {n-1} }},\n GlobalRange = {{ 0, {n-1} }},\n Tools = {{\n'
            ' MediaIn1 = MediaIn { Inputs = { Layer = Input { Value = "0", }, }, },\n'+''.join(tools)+
            f' MediaOut1 = MediaOut {{ Inputs = {{ Comments = Input {{ Value = "jarvis:{note}", }}, Index = Input {{ Value = "0", }}, Input = Input {{ SourceOp = "{last}", Source = "Output", }}, }}, }},\n }}\n}}\n')

def empty(text):
    """Nothing in it but the picture that comes in and goes out."""
    return not re.search(r'^\t\t\w+ = (?!MediaIn |MediaOut |Saver |Loader )\w+ \{',text,re.M)

def recipe_in(text):
    """What Jarvis put in a composition before, or None when it is somebody else's."""
    m = re.search(r'"jarvis:([0-9a-f]+)"',text)
    try:
        found = json.loads(bytes.fromhex(m[1])) if m else None
        return found if found and found.pop('format',0)==FORMAT else None
    except ValueError:
        return None

# ---- the click of Magic Mask ----

# The grade of one node with one Magic Mask click and an alpha output, as Resolve saves it (protobuf, unpacked)
CLICK = bytes.fromhex('0ab802080110011a2208800f10b8081d0000803f20d00528800a350000803f38800f40b80848ffffffff0f3ad3010801100120be0128b4013801402c4a3d0a3408021801322e122c080122280a26083c122208b680c0c108121aba0117'
    '0a150880101210080210061a0a0d0080dd3b157114fd3d12050304050612527e0a0a08818080800c120210020a2d08b38180800c1225b201220a200880101213100618012a0d4f766572616c6c20547261636b12060802100618010a0b08b68180800c1203'
    '1080100a0b08b78180800c12031080100a0f08ca8180800c12075a050a0300ee010a0a08cc8180800c1202103c0a0a08e08180800c120210026086c0facf014a0e080110501a080801104018012001520e080210401a08080210401802200152100803101'
    '01a0a080310101803200128015801608c80f59f03208c80f59f03')
SPOT = [(1,0),(7,0),(9,0),(1,0),(6,0),(2,0),(4,0),(1,0)]
TRACKED,REFERENCE = 3221225674,3221225676

def number(b,i):
    shift = value = 0
    while True:
        c = b[i]
        i += 1
        value |= (c&127)<<shift
        shift += 7
        if c<128:
            return value,i

def fields(b):
    i,out = 0,[]
    while i<len(b):
        key,i = number(b,i)
        kind = key&7
        if kind==0:
            value,i = number(b,i)
        else:
            size = 8 if kind==1 else 4 if kind==5 else None
            if size is None:
                size,i = number(b,i)
            value,i = b[i:i+size],i+size
        out.append((key>>3,kind,value))
    return out

def varint(n):
    out = b''
    while n>127:
        out += bytes([n&127|128])
        n >>= 7
    return out+bytes([n])

def field(f,kind,value):
    return varint(f<<3|kind)+(varint(value) if kind==0 else value if kind in (1,5) else varint(len(value))+value)

def replace(b,path,fn):
    """Change one value. path: [(number of the field, which one of them)]"""
    (want,nth),rest = path[0],path[1:]
    out,seen = b'',0
    for f,kind,value in fields(b):
        if f==want:
            if seen==nth:
                value = replace(value,rest,fn) if rest else fn(value)
            seen += 1
        out += field(f,kind,value)
    if seen<=nth:
        raise ValueError(path)
    return out

def packed(b):
    """A zstd frame with the bytes as they are."""
    head = b'\x20'+bytes([len(b)]) if len(b)<256 else b'\x60'+struct.pack('<H',len(b)-256)
    return b'\x28\xb5\x2f\xfd'+head+struct.pack('<I',1|len(b)<<3)[:3]+b

def click(x,y,frame):
    """The grade with a click on (x, y), 0..1 from the top left of the picture, on this source frame after the start of the clip."""
    at = SPOT+[(2,0),(2,0),(23,0),(1,0),(2,0),(3,0)]
    b = replace(CLICK,at+[(1,0)],lambda v:struct.pack('<f',x-.5))
    b = replace(b,at+[(2,0)],lambda v:struct.pack('<f',.5-y))
    b = replace(b,SPOT+[(1,0)],lambda v:2*frame)
    def settings(v):
        out = b''
        for f,kind,value in fields(v):
            name = fields(value)[0][2]
            if name==TRACKED:                # what was tracked before belongs to another clip
                continue
            if name==REFERENCE:
                value = field(1,0,name)+field(2,2,field(2,0,2*frame))
            out += field(f,kind,value)
        return out
    b = replace(b,[(1,0),(7,0),(10,0)],settings)
    return Path(__file__).with_name('resolve_mask.drx').read_text(encoding='utf-8').replace('@CLICK@',(b'\x81'+packed(b)).hex())

# ---- Resolve ----

def win(path):
    return str(path).replace('/','\\') if os.name=='nt' else str(path)

def connect():
    if os.name=='nt':
        os.environ.setdefault('RESOLVE_SCRIPT_API',os.path.expandvars(r'%PROGRAMDATA%\Blackmagic Design\DaVinci Resolve\Support\Developer\Scripting'))
        os.environ.setdefault('RESOLVE_SCRIPT_LIB',os.path.expandvars(r'%PROGRAMFILES%\Blackmagic Design\DaVinci Resolve\fusionscript.dll'))
    # Without this the library looks for another Python, and takes this one down
    os.environ['FUSION_PYTHON3_HOME'] = sys.base_prefix
    sys.path.append(os.path.join(os.environ.get('RESOLVE_SCRIPT_API',''),'Modules'))
    try:
        import DaVinciResolveScript as script
    except ImportError:
        raise Trouble('I cannot find the scripting of DaVinci Resolve Studio on this PC.') from None
    resolve = script.scriptapp('Resolve')
    if not resolve:
        raise Trouble(CLOSED+' If it is open: Preferences, System, General, External scripting using must be Local.')
    return resolve

class Desk:
    """The open project and timeline."""
    def __init__(self,timeline=True):
        self.resolve = connect()
        self.project = self.resolve.GetProjectManager().GetCurrentProject()
        if not self.project:
            raise Trouble('There is no project open in Resolve.')
        if self.project.IsRenderingInProgress():
            raise Trouble('Resolve is rendering. Ask me again when that is done.')
        self.pool = self.project.GetMediaPool()
        self.line = None
        if timeline:
            line = self.project.GetCurrentTimeline()
            if not line:
                raise Trouble('There is no timeline open in Resolve.')
            self.use(line)

    def use(self,line):
        self.line = line
        self.fps = float(line.GetSetting('timelineFrameRate'))
        self.drop = str(line.GetSetting('timelineDropFrameTimecode')) in ('1','True')
        self.start = line.GetStartFrame()
        self.size = int(line.GetSetting('timelineResolutionWidth')),int(line.GetSetting('timelineResolutionHeight'))

    # -- where things are --
    def playhead(self):
        code = self.line.GetCurrentTimecode()
        return frames(code,self.fps,self.drop or ';' in code)
    def go(self,frame):
        frame = max(self.start,min(int(frame),self.line.GetEndFrame()-1))
        self.line.SetCurrentTimecode(timecode(frame,self.fps,self.drop))
    def items(self,kind,track):
        return self.line.GetItemListInTrack(kind,track) or []
    def tracks(self,kind):
        return range(1,self.line.GetTrackCount(kind)+1)
    def clock(self,frame):
        s = max(0,frame-self.start)/self.fps
        return f'{int(s//60)}:{s%60:04.1f}'

    def at(self,frame):
        """The clip that you see at this frame: the highest one with a file of its own. The captions do not count."""
        for track in reversed(self.tracks('video')):
            if not self.line.GetIsTrackEnabled('video',track) or self.line.GetTrackName('video',track)==CAPTIONS:
                continue
            for item in self.items('video',track):
                if item.GetStart()<=frame<item.GetEnd() and item.GetClipEnabled():
                    return item
        return None

    def pictures(self):
        """All clips with a file on the video tracks, in order."""
        return sorted((i for t in self.tracks('video') if self.line.GetTrackName('video',t)!=CAPTIONS for i in self.items('video',t) if i.GetMediaPoolItem()),key=lambda i:i.GetStart())

    def about(self,item):
        """The file, its own speed, and which part of it is used. None when a clip has no file, like a title or a compound clip."""
        media = item.GetMediaPoolItem()
        path = media and media.GetClipProperty('File Path')
        if not path or not os.path.isfile(path):
            return None
        fps = float(media.GetClipProperty('FPS') or self.fps)
        a,b = item.GetSourceStartFrame(),item.GetSourceEndFrame()
        long = item.GetDuration()
        rate = fps/self.fps
        kind = str(media.GetClipProperty('Type'))
        return dict(media=media,path=path,fps=fps,rate=rate,a=a,b=b,start=item.GetStart(),end=item.GetEnd(),still=kind=='Still',
                    normal=kind=='Still' or abs((b-a)-long*rate)<=max(2,2*rate),
                    size=[int(n) for n in re.findall(r'\d+',str(media.GetClipProperty('Resolution')))[:2]],length=int(media.GetClipProperty('Frames') or 0) if kind!='Audio' else 0)

    # -- folders and copies --
    def folder(self,name):
        root = self.pool.GetRootFolder()
        found = next((f for f in root.GetSubFolderList() if f.GetName()==name),None)
        if not found:
            here = self.pool.GetCurrentFolder()
            found = self.pool.AddSubFolder(root,name)
            self.pool.SetCurrentFolder(here)
        return found

    def backup(self):
        """A copy of the whole timeline in the folder Jarvis backups. The work goes on in the timeline that is open."""
        line,name = self.line,self.line.GetName()
        at = line.GetCurrentTimecode()
        taken = {self.project.GetTimelineByIndex(i).GetName() for i in range(1,self.project.GetTimelineCount()+1)}
        made = base = f'{name} backup {time.strftime("%d.%m %H.%M")}'
        n = 2
        while made in taken:
            made = f'{base} ({n})'
            n += 1
        copy = line.DuplicateTimeline(made)
        if not copy:
            raise Trouble('Resolve did not make a copy of the timeline, so I changed nothing.')
        item = copy.GetMediaPoolItem()
        if item:
            self.pool.MoveClips([item],self.folder(BACKUPS))
        self.project.SetCurrentTimeline(line)
        line.SetCurrentTimecode(at)
        self.copy = copy
        return made

    def files(self,paths,folder=MADE):
        """Media pool clips for files. One that is there already is used again."""
        paths = [win(p) for p in paths]
        place = self.folder(folder)
        have = {}
        for f in (place,self.pool.GetCurrentFolder(),self.pool.GetRootFolder()):
            for c in f.GetClipList():
                have.setdefault(str(c.GetClipProperty('File Path')).lower(),c)
        new = [p for p in paths if p.lower() not in have]
        if new:
            here = self.pool.GetCurrentFolder()
            self.pool.SetCurrentFolder(place)
            for c in self.pool.ImportMedia(new) or []:
                have[str(c.GetClipProperty('File Path')).lower()] = c
            self.pool.SetCurrentFolder(here)
        if any(p.lower() not in have for p in paths):
            raise Trouble('Resolve could not open that file.')
        return [have[p.lower()] for p in paths]

    def put(self,media,a,b,at,track,kind=None):
        """One clip on the timeline, from source frame a up to b. Resolve says yes also when nothing happened, so look."""
        info = dict(mediaPoolItem=media,startFrame=int(a),endFrame=int(b),recordFrame=int(at),trackIndex=track)
        if kind:
            info['mediaType'] = kind
        made = [i for i in self.pool.AppendToTimeline([info]) or [] if i]
        side = 'audio' if kind==2 or media.GetClipProperty('Type')=='Audio' else 'video'
        if not made or not any(i.GetStart()==at for i in self.items(side,track)):
            raise Trouble('Resolve did not accept a clip at '+self.clock(at)+'.')
        return made[0]

    def free(self,kind,a,b,first=2):
        """A track from the second one up where nothing lies between a and b. Makes a new one when there is none."""
        for t in self.tracks(kind):
            if t>=first and not self.line.GetIsTrackLocked(kind,t) and self.line.GetTrackName(kind,t)!=CAPTIONS and all(i.GetEnd()<=a or i.GetStart()>=b for i in self.items(kind,t)):
                return t
        while self.line.GetTrackCount(kind)<first:
            self.line.AddTrack(kind,*(['stereo'] if kind=='audio' else []))
            if self.line.GetTrackCount(kind)==first:
                return first
        self.line.AddTrack(kind,*(['stereo'] if kind=='audio' else []))
        return self.line.GetTrackCount(kind)

    # -- looking --
    def look(self,frame):
        """What the viewer shows at a frame, as a file. The page of Resolve must be one with a viewer."""
        self.go(frame)
        time.sleep(1.2)
        path = Path(tempfile.gettempdir())/f'jarvis_resolve_{os.getpid()}.png'
        path.unlink(missing_ok=True)
        for _ in range(3):
            if self.project.ExportCurrentFrameAsStill(win(path)) and path.is_file():
                return str(path)
            time.sleep(1)
        return ''

    def verdict(self,frame):
        """{'still': path, 'black': bool}"""
        path = self.look(frame)
        if not path:
            return dict(still='',black=None)
        from PIL import Image
        with Image.open(path) as im:
            top = im.convert('L').resize((64,64)).getextrema()[1]
        return dict(still=path,black=top<12)

    def edit_page(self):
        if self.resolve.GetCurrentPage() not in ('edit','cut'):
            self.resolve.OpenPage('edit')
            time.sleep(.5)

# ---- 1. silence ----

def cut_plan(removed,start,end):
    """[(a, b, keep)] of a clip from start up to end, all frames of the timeline."""
    out,at = [],start
    for a,b in removed:
        if a>at:
            out.append((at,a,True))
        out.append((a,b,False))
        at = b
    if at<end:
        out.append((at,end,True))
    return out

def whole(spans,fps,start,end):
    """Seconds after the start of a clip -> frames of the timeline that can go. A piece of less than three frames is not left behind."""
    out = []
    for a,b in spans:
        a,b = max(start,start+math.ceil(a*fps)),min(end,start+math.floor(b*fps))
        if a-start<3:
            a = start
        if end-b<3:
            b = end
        if out and a-out[-1][1]<3:
            out[-1] = out[-1][0],b
        elif b-a>=3:
            out.append((a,b))
    return out

DEFAULTS = dict(Pan=0,Tilt=0,ZoomX=1,ZoomY=1,ZoomGang=True,RotationAngle=0,AnchorPointX=0,AnchorPointY=0,Pitch=0,Yaw=0,FlipX=False,FlipY=False,CropLeft=0,CropRight=0,CropTop=0,CropBottom=0,
                CropSoftness=0,CropRetain=False,DynamicZoomEase=0,CompositeMode=0,Opacity=100,Distortion=0,RetimeProcess=0,MotionEstimation=0,Scaling=0,ResizeFilter=0)

def silence(job):
    d = Desk()
    line = d.line
    d.edit_page()
    track = job.get('track') or 1
    if track>line.GetTrackCount('audio') or not d.items('audio',track):
        raise Trouble(f'There is no sound on audio track {track}.')
    if line.GetIsTrackLocked('audio',track):
        raise Trouble(f'Audio track {track} is locked. Unlock it first.')
    plans,skipped,quiet = [],[],0
    for a in d.items('audio',track):
        info = d.about(a)
        linked = a.GetLinkedItems() or []
        videos = [i for i in linked if i.GetTrackTypeAndIndex()[0]=='video']
        name = a.GetName()
        why = ''
        if not info:
            why = 'has no file of its own'
        elif not info['normal']:
            why = 'plays at another speed'
        elif len(videos)>1 or videos and videos[0].GetTrackTypeAndIndex()[1]!=track:
            why = 'has its picture on another track number than its sound'
        elif not videos and linked:
            why = 'is linked to other sound'
        elif videos and composed(videos[0],Path(tempfile.gettempdir())/f'jarvis_{os.getpid()}.comp')[1]!={}:
            why = 'has Fusion effects'
        elif videos and line.GetIsTrackLocked('video',track):
            why = 'is on a locked video track'
        elif videos and (videos[0].GetStart(),videos[0].GetEnd())!=(a.GetStart(),a.GetEnd()):
            why = 'has sound that is longer or shorter than its picture'
        if why:
            skipped.append(f'{name} {why}')
            continue
        y = sound(info['path'],info['a']/info['fps'],(info['b']-info['a'])/info['fps'])
        db = loudness(y)
        limit = job.get('threshold')
        limit = threshold(db) if limit is None else limit
        if limit is None:
            quiet += 1
            continue
        gone = whole(pauses(db,limit,job.get('least',.5),job.get('before',.12),job.get('after',.18)),d.fps,a.GetStart(),a.GetEnd())
        if gone:
            plans.append((a,videos,linked,info,cut_plan(gone,a.GetStart(),a.GetEnd())))
    removed = [(p[0],p[1]) for *_,plan in plans for p in plan if not p[2]]
    out = dict(cuts=len(removed),seconds=round(sum(b-a for a,b in removed)/d.fps,1),skipped=skipped,quiet=quiet)
    if not removed:
        return out
    was = line.GetEndFrame()
    out['backup'] = d.backup()
    # Music under the speech must not be cut to pieces with it. A locked track stays as it is.
    held = []
    for t in d.tracks('audio'):
        if t!=track and not line.GetIsTrackLocked('audio',t):
            ours = [(p[0].GetStart(),p[0].GetEnd()) for p in plans if any(i.GetTrackTypeAndIndex()==['audio',t] for i in p[2])]
            if any(i.GetStart()<b and i.GetEnd()>a and (i.GetStart(),i.GetEnd()) not in ours for i in d.items('audio',t) for a,b in removed):
                held.append(t)
    if held:
        out['held'] = [f'A{t}' for t in held]
    old = {}                     # start -> the same clip in the copy, with its colour grade
    for i in d.copy.GetItemListInTrack('video',track) or []:
        old[i.GetStart()] = i
    try:
        for t in held:
            line.SetTrackLock('audio',t,True)
        drop = []
        for a,videos,linked,info,plan in plans:
            looks = videos[0].GetProperty() if videos else {}
            colour = (videos[0] if videos else a).GetClipColor()
            group = [a]+linked
            begin,end = a.GetStart(),a.GetEnd()
            if not line.DeleteClips(group,False):
                raise Trouble('Resolve did not let go of '+a.GetName()+'.')
            kept = []
            for x,z,keep in plan:
                first = info['a']+round((x-begin)*info['rate'])
                last = info['b'] if z==end else info['a']+round((z-begin)*info['rate'])
                for nudge in (0,1,-1,2,-2):
                    piece = d.put(info['media'],first,last+nudge,x,track)
                    if piece.GetEnd()==z:
                        break
                    line.DeleteClips([piece]+(piece.GetLinkedItems() or []),False)
                else:
                    raise Trouble('A piece of '+info['media'].GetName()+' did not fit.')
                parts = piece.GetLinkedItems() or []
                if len(parts)!=len(linked):
                    raise Trouble('A piece of '+info['media'].GetName()+' lost its sound.')
                (kept if keep else drop).extend([piece] if keep else [piece]+parts)
            for piece in kept:
                if videos:
                    for key,value in looks.items():
                        if key in DEFAULTS and value!=DEFAULTS[key]:
                            piece.SetProperty(key,value)
                if colour:
                    piece.SetClipColor(colour)
            if videos and kept and begin in old:
                old[begin].CopyGrades(kept)
        if not line.DeleteClips(drop,True):
            raise Trouble('Resolve did not close the gaps.')
    except Exception as exc:
        for t in held:
            line.SetTrackLock('audio',t,False)
        d.project.SetCurrentTimeline(d.copy)
        why = str(exc) if isinstance(exc,Trouble) else f'Something went wrong ({type(exc).__name__}).'
        raise Trouble(f"{why} So I opened the copy from before the cuts, {out['backup']}. Nothing of yours is lost.") from exc
    for t in held:
        line.SetTrackLock('audio',t,False)
    total = sum(b-a for a,b in removed)
    left = sum(1 for t in (track,) for i in d.items('audio',t))
    out.update(before=round((was-d.start)/d.fps,1),after=round((line.GetEndFrame()-d.start)/d.fps,1),pieces=left)
    spoken = max(i.GetEnd() for i in d.items('audio',track))
    if not held and was-line.GetEndFrame()!=total:
        out['odd'] = True
    out['speech'] = round((spoken-d.start)/d.fps,1)
    out['subtitles'] = any(d.items('subtitle',t) for t in d.tracks('subtitle')) or any(line.GetTrackName('video',t)==CAPTIONS and d.items('video',t) for t in d.tracks('video'))
    out.update(d.verdict(removed[0][0]))
    return out

# ---- 2. captions ----

def spoken(job):
    """The sound of one track as a .wav, in place, for the ears of Jarvis."""
    import wave
    import numpy as np
    d = Desk()
    track = job.get('track') or 1
    rows = d.items('audio',track) if track<=d.line.GetTrackCount('audio') else []
    if not rows:
        raise Trouble(f'There is no sound on audio track {track}.')
    end = max(i.GetEnd() for i in rows)
    if (end-d.start)/d.fps>3600:
        raise Trouble('That timeline is longer than an hour. Cut it first.')
    out = np.zeros(math.ceil((end-d.start)/d.fps*RATE)+RATE,np.float32)
    skipped = []
    for i in rows:
        info = d.about(i)
        if not info or not info['normal']:
            skipped.append(i.GetName())
            continue
        if not i.GetClipEnabled():
            continue
        y = sound(info['path'],info['a']/info['fps'],(info['b']-info['a'])/info['fps'])
        at = round((i.GetStart()-d.start)/d.fps*RATE)
        out[at:at+len(y)] = y[:len(out)-at]
    with wave.open(job['wav'],'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes((np.clip(out,-1,1)*32767).astype('<i2').tobytes())
    return dict(fps=d.fps,size=d.size,seconds=(end-d.start)/d.fps,skipped=skipped,native=any(d.items('subtitle',t) for t in d.tracks('subtitle')),timeline=d.line.GetUniqueId())

def same(d,job):
    """The work on a clip or its sound took a while. Do not put the result on another timeline."""
    if job.get('timeline') and d.line.GetUniqueId()!=job['timeline']:
        raise Trouble('You opened another timeline in the meantime, so I stopped.')

def native(job):
    """Resolve's own subtitles on ST1."""
    d = Desk()
    same(d,job)
    r = d.resolve
    settings = {r.SUBTITLE_LANGUAGE:r.AUTO_CAPTION_AUTO,r.SUBTITLE_CAPTION_PRESET:r.AUTO_CAPTION_SUBTITLE_DEFAULT,r.SUBTITLE_CHARS_PER_LINE:job.get('letters',18),r.SUBTITLE_LINE_BREAK:r.AUTO_CAPTION_LINE_SINGLE}
    if not d.line.CreateSubtitlesFromAudio(settings):
        raise Trouble('Resolve did not make its own subtitles.')
    rows = [i for t in d.tracks('subtitle') for i in d.items('subtitle',t)]
    return dict(lines=len(rows),first=rows[0].GetName() if rows else '')

def captions(job):
    """Put the picture with the highlighted words on top."""
    d = Desk()
    same(d,job)
    d.edit_page()
    line = d.line
    media, = d.files([job['file']])
    long = int(media.GetClipProperty('Frames'))
    top = next((t for t in d.tracks('video') if line.GetTrackName('video',t)==CAPTIONS),None)
    if top:
        mine = [i for i in d.items('video',top) if i.GetName().startswith('Jarvis captions')]
        if mine:
            line.DeleteClips(mine,False)
        if d.items('video',top):
            top = None
    if not top:
        line.AddTrack('video')
        top = line.GetTrackCount('video')
        line.SetTrackName('video',top,CAPTIONS)
    d.put(media,0,long,d.start,top,1)
    # Otherwise the words are in the picture twice
    for t in d.tracks('subtitle'):
        line.SetTrackEnable('subtitle',t,False)
    return dict(track=f'V{top}',subtitles=line.GetTrackCount('subtitle'),**d.verdict(d.start+round(job['show']*d.fps)))

# ---- 3. cut-out ----

def shot(job):
    """Which file and moment is under the playhead."""
    d = Desk()
    at = d.playhead()
    item = d.at(at)
    if not item:
        raise Trouble('There is no clip under the playhead.')
    info = d.about(item)
    if not info:
        raise Trouble(item.GetName()+' has no video file of its own, so I cannot do that there. Compound clips and titles do not work.')
    if info['still'] and job.get('moving',True):
        raise Trouble('That is a still picture, not a video.')
    offset = round((at-info['start'])*info['rate'])
    return dict(file=info['path'],seconds=0 if info['still'] else (info['a']+offset)/info['fps'],offset=offset,name=item.GetName(),id=item.GetUniqueId(),frame=at,size=info['size'],normal=info['normal'],timeline=d.line.GetUniqueId())

def cut_out(job):
    d = Desk()
    same(d,job)
    item = d.at(job['frame'])
    if not item or item.GetUniqueId()!=job['id']:
        raise Trouble('The clip moved in the meantime, so I stopped.')
    page = d.resolve.GetCurrentPage()
    version = ''
    # The grade it has stays in its own version
    names = item.GetVersionNameList(0) or []
    n = 1
    while (version := 'Jarvis cut-out'+(f' {n}' if n>1 else '')) in names:
        n += 1
    before = (item.GetCurrentVersion() or {}).get('versionName','')
    if not item.AddVersion(version,0):
        raise Trouble('Resolve did not make a new version of the colour grade, so I changed nothing.')
    path = Path(tempfile.gettempdir())/f'jarvis_mask_{os.getpid()}.drx'
    path.write_text(click(job['x'],job['y'],job['offset']),encoding='utf-8')
    done = False
    try:
        d.resolve.OpenPage('color')
        d.go(job['frame'])
        time.sleep(1)
        # 2: the keyframes are counted from the start of the clip
        if not item.GetNodeGraph().ApplyGradeFromDRX(win(path),2):
            raise Trouble('Resolve did not take the mask.')
        done = bool(item.CreateMagicMask('BI'))
        if not done:
            raise Trouble('Magic Mask did not find anything to follow there.')
    finally:
        path.unlink(missing_ok=True)
        if not done and before:
            item.LoadVersionByName(before,0)
            item.DeleteVersionByName(version,0)
        d.resolve.OpenPage(page if page in ('edit','cut','color','fairlight') else 'edit')
    under = any(i.GetStart()<=job['frame']<i.GetEnd() for t in d.tracks('video') if t<item.GetTrackTypeAndIndex()[1] for i in d.items('video',t))
    return dict(version=version,before=before,under=under,track=f'V{item.GetTrackTypeAndIndex()[1]}',**d.verdict(job['frame']))

# ---- 4. effects ----

def spots(d,kind):
    """The markers of Jarvis (kind BEAT or EVENT), or all of them, as frames of the timeline."""
    return sorted(d.start+int(f) for f,m in (d.line.GetMarkers() or {}).items() if not kind or str(m.get('customData')).startswith(kind))

def mark(d,rows,kind,colour):
    """rows: [(frame, name, note)]. The old ones of the same kind go."""
    old = d.line.GetMarkers() or {}
    for f,m in old.items():
        if str(m.get('customData')).startswith(kind):
            d.line.DeleteMarkerAtFrame(f)
    made = 0
    for frame,name,note in rows:
        made += bool(d.line.AddMarker(int(frame-d.start),colour,name,note,1,kind))
    return made                    # a marker of your own at the same frame stays

def composed(item,path):
    """(names of its compositions, what is in it, how many frames it has). {} is nothing at all, None is the work of somebody else."""
    names = item.GetFusionCompNameList() or []
    if not names:
        return [],{},0
    if len(names)>1 or not item.ExportFusionComp(win(path),1):
        return names,None,0
    text = path.read_text(encoding='utf-8',errors='replace')
    path.unlink(missing_ok=True)
    span = re.search(r'RenderRange = \{ (-?\d+), (-?\d+) \}',text)
    return names,{} if empty(text) else recipe_in(text),int(span[2])-int(span[1])+1 if span else 0

def decorate(d,item,change):
    """Give a clip a composition of Jarvis, or change the one it has. Returns why not, or ''."""
    path = Path(tempfile.gettempdir())/f'jarvis_{os.getpid()}.comp'
    if not item.GetMediaPoolItem():
        return 'is a title or generator'
    info = d.about(item) or dict(start=item.GetStart(),fps=d.fps,rate=1,normal=False)
    if not info['normal'] and not item.GetFusionCompNameList():
        item.AddFusionComp()                       # an empty one, that tells how Resolve counts the frames of this clip
    names,old,long = composed(item,path)
    if old is None:
        return 'has Fusion work of your own'
    if not info['normal'] and long:
        rate = long/item.GetDuration()             # a composition comes before the retime, so it has as many frames as the source
        info.update(rate=rate,fps=d.fps*rate)
    frames_ = max(1,round(item.GetDuration()*info['rate']))
    if old and old['frames']!=frames_:
        old = {}
    recipe = dict(old,frames=frames_,fps=info['fps'],per=info['rate'])
    change(recipe,info)
    path.write_text(composition(recipe),encoding='utf-8')
    try:
        # This takes the place of the composition that is there, so there is only ever one of Jarvis
        if not item.ImportFusionComp(win(path)):
            return 'did not take the effect'
        if names!=[COMP]:
            item.RenameFusionCompByName(item.GetFusionCompNameList()[0],COMP)
    finally:
        path.unlink(missing_ok=True)
    return ''

def music(d):
    """The clip with the music: sound without a picture, the longest one."""
    rows = [i for t in d.tracks('audio') for i in d.items('audio',t) if not i.GetLinkedItems() and d.about(i)]
    if not rows:
        raise Trouble('I see no music on the timeline. Put a song on an audio track first.')
    return max(rows,key=lambda i:i.GetDuration())

def find_beats(d,every=1):
    song = music(d)
    info = d.about(song)
    y = sound(info['path'],info['a']/info['fps'],(info['b']-info['a'])/info['fps'],22050)
    bpm,times,bar = beats(y)
    rows = [(song.GetStart()+round(t*d.fps),'Beat' if (n-bar)%4 else 'Bar',f'{bpm:g} BPM') for n,t in enumerate(times) if (n-bar)%every==0]
    rows = [r for r in rows if r[0]<song.GetEnd()]
    return bpm,rows,mark(d,rows,BEAT,'Cyan'),song.GetName()

def beat_markers(job):
    d = Desk()
    bpm,rows,made,name = find_beats(d,job.get('every',1))
    return dict(bpm=bpm,markers=made,found=len(rows),song=name)

def effect(job):
    d = Desk()
    same(d,job)
    d.edit_page()
    kind,where = job['effect'],job['where']
    out = {}
    if where=='frames':
        hits = job['frames']
        out['markers'] = mark(d,[(f,job['label'][:60],kind) for f in hits],EVENT,'Purple')
    elif where=='times':
        hits = [d.start+round(t*d.fps) for t in job['times']]
    elif where=='beats':
        hits = spots(d,BEAT)
        if not hits:
            out['bpm'],rows,*_ = find_beats(d,job.get('every',2))
            hits = [r[0] for r in rows]
    elif where=='markers':
        hits = spots(d,'')
        if not hits:
            raise Trouble('There are no markers on the timeline.')
    else:
        hits = [d.playhead()]
    groups = {}
    for h in hits:
        item = d.at(h)
        if item:
            groups.setdefault(item.GetUniqueId(),(item,[]))[1].append(h)
    if not groups:
        raise Trouble('There is no clip there.')
    skipped,done = [],0
    first = None
    for item,mine in groups.values():
        def change(recipe,info):
            at = sorted({round((h-info['start'])*info['rate']) for h in mine})
            n = recipe['frames']
            if where=='clip' and kind=='blink':
                recipe['blink'] = [[0,n]]
            elif where=='clip' and kind=='ramp':
                recipe['ramp'] = [n//2]
            elif kind=='zoom':
                step = max(2,round(info['fps']*1.5))
                if where=='clip':
                    at = list(range(0,n,step))
                for a,b in zip(at,at[1:]+[None]):
                    recipe['zoom'] = together(recipe.get('zoom',[]),punch(a,info['fps'],1+job.get('amount',.25),b))
            elif where=='clip':
                step = max(1,round(info['fps']*.45))
                recipe[kind] = list(range(0,n,step))
            elif kind=='blink':
                recipe['blink'] = [w for w in recipe.get('blink',[]) if w!=[0,n]]+[[a,a+round(info['fps']*job.get('seconds',1))] for a in at]
            else:
                recipe[kind] = sorted(set(recipe.get(kind,[]))|set(at))
        why = decorate(d,item,change)
        if why:
            skipped.append(f'{item.GetName()} {why}')
        else:
            done += len(mine) if where!='clip' else 1
            first = first or (item,mine[0])
    out.update(done=done,clips=len(groups)-len(skipped),skipped=skipped,name=first[0].GetName() if first else '')
    if first:
        # In the middle of the zoom. In a blink the first five frames are black, so look right after them.
        shift = dict(zoom=.25,shake=.1,blink=5.5/d.fps,ramp=0)[kind]
        head = d.playhead()
        begin = first[0].GetStart() if where=='clip' else first[1]
        spot = min(begin+round(shift*d.fps),first[0].GetEnd()-1)
        out.update(d.verdict(spot))
        if out['black']:             # the dark half of a blink that was there already
            out.update(d.verdict(min(spot+5,first[0].GetEnd()-1)))
        d.go(head)
    return out

def parts(job):
    """Which parts of the timeline are meant, in frames, and what is to be seen there. Times are seconds from the start of the timeline."""
    d = Desk()
    f = lambda t:d.start+round(t*d.fps)
    long = job['length']
    if job['where']=='marked':
        mark_ = (d.line.GetMarkInOut() or {}).get('video') or {}
        if 'in' not in mark_ or 'out' not in mark_:
            raise Trouble('Nothing is marked on the timeline. Press I at the start and O at the end of the part.')
        # The marks are counted from the start of the timeline
        base = d.start if mark_['in']<d.start else 0
        rows = [(base+mark_['in'],base+mark_['out']+1)]
    elif job['where']=='markers':
        rows = [(a,a+round(long*d.fps)) for a in spots(d,'')]
        if not rows:
            raise Trouble('There are no markers on the timeline.')
    elif job.get('times'):
        rows = [(f(a),f(b) if b is not None else f(a+long)) for a,b in job['times']]
    else:
        at = d.playhead()
        rows = [(at,at+round(long*d.fps))]
    out = []
    for a,b in rows:
        first = d.at(a)
        if not first:
            raise Trouble(f'There is no clip at {d.clock(a)}.')
        if job.get('stay'):
            b = first.GetEnd()
        b = min(b,d.line.GetEndFrame())
        looks,step = [],max(1,round(max(1.,(b-a)/d.fps/8)*d.fps))
        for at in range(a,b,step) if job.get('look') else ():
            item = d.at(at)
            info = item and d.about(item)
            if info and info['normal'] and not (info['still'] and looks):
                looks.append(dict(frame=at,file=info['path'],seconds=0 if info['still'] else (info['a']+(at-info['start'])*info['rate'])/info['fps'],still=info['still']))
        if job.get('look') and not looks:
            raise Trouble(first.GetName()+' has no video file of its own, so I cannot look for something in it.')
        out.append(dict(a=a,b=b,looks=looks))
    return dict(parts=out,timeline=d.line.GetUniqueId())

def zoom(job):
    """Keyframed zooms. parts: [{a, b, path: [[frame, x, y]]}] in frames of the timeline. A part can go on over a cut."""
    d = Desk()
    same(d,job)
    d.edit_page()
    slow,stay,size = job.get('slow'),job.get('stay'),1+job['amount']
    todo,skipped = {},[]
    for part in job['parts']:
        a,b = part['a'],part['b']
        at = a
        while at<b:
            item = d.at(at)
            if not item:
                at += 1
                continue
            end = min(b,item.GetEnd())
            todo.setdefault(item.GetUniqueId(),(item,[]))[1].append((at,end,at==a,end==b,part))
            at = end
    done = set()
    for item,mine in todo.values():
        def change(recipe,info):
            n = recipe['frames']
            g = lambda f:round((f-info['start'])*info['rate'])
            for x,y,first,last,part in mine:
                rise = round(((part['b']-part['a']) if slow else .35*d.fps)*info['rate'])
                fall = 0 if stay else round((.1 if slow else .35)*d.fps*info['rate'])
                path = [(g(f),px,py) for f,px,py in part.get('path') or []]
                new = move(g(x),min(g(y),n-1) if last and not stay else g(y),max(1,rise) if first else 0,max(1,fall) if last and fall else 0,size,path)
                recipe['zoom'] = together(recipe.get('zoom',[]),new)
        why = decorate(d,item,change)
        if why:
            skipped.append(f'{item.GetName()} {why}')
        else:
            done |= {(m[4]['a'],m[4]['b']) for m in mine}
    out = dict(done=len(done),clips=len(todo)-len(skipped),skipped=skipped,at=[d.clock(a)+' to '+d.clock(b) for a,b in sorted(done)])
    if done:
        head = d.playhead()
        a,b = sorted(done)[0]
        out.update(d.verdict(a+round((b-a)*(.9 if slow else .5))))
        d.go(head)
    return out

def plain(job):
    """Take the effects of Jarvis off: the clip at the playhead, or all of them."""
    d = Desk()
    rows = [d.at(d.playhead())] if job['where']!='all' else d.pictures()
    n = 0
    for i in rows:
        if i and COMP in (i.GetFusionCompNameList() or []):
            i.AddFusionComp()                    # the last one cannot be deleted. An empty one changes nothing
            n += bool(i.DeleteFusionCompByName(COMP))
    return dict(done=n)

def smooth(job):
    d = Desk()
    rows = [d.at(d.playhead())] if job['where']!='all' else d.pictures()
    rows = [i for i in rows if i]
    if not rows:
        raise Trouble('There is no clip there.')
    good = sum(bool(i.SetProperty('RetimeProcess',3)) and bool(i.SetProperty('MotionEstimation',5)) for i in rows)
    return dict(done=good,of=len(rows))

# ---- 5. montage ----

def ticks(n,fps):
    """A number of frames as the exact fraction of a second that FCPXML wants."""
    whole = round(fps)
    return f'{round(n*100)*1001}/{whole*100000}s' if abs(fps-whole)>.001 else f'{round(n*100)}/{whole*100}s'

def cutting_list(pieces,size,fps,length,name):
    """An FCPXML timeline. pieces: [(clip, first source frame, start, end, speed curve or None)], frames of the timeline."""
    from html import escape
    from urllib.parse import quote
    q = lambda t:escape(str(t),True)
    known,assets,spine = {},'',''
    for c,first,a,b,path in pieces:
        own = float(c.GetClipProperty('FPS') or fps)
        code = str(c.GetClipProperty('Start TC') or '')
        # Resolve finds the file by its name and its timecode. With a wrong start it silently takes another one
        base = frames(code,own,';' in code) if re.fullmatch(r'\d\d[:;]\d\d[:;]\d\d[:;]\d\d',code) else 0
        if c.GetUniqueId() not in known:
            known[c.GetUniqueId()] = n = f'c{len(known)}'
            w,h = (re.findall(r'\d+',str(c.GetClipProperty('Resolution')))+['1920','1080'])[:2]
            assets += (f'<format id="{n}f" frameDuration="{ticks(1,own)}" width="{w}" height="{h}"/><asset id="{n}" name="{q(c.GetName())}" start="{ticks(base,own)}" duration="{ticks(int(c.GetClipProperty("Frames")),own)}" hasVideo="1" format="{n}f">'
                       f'<media-rep kind="original-media" src="file://localhost/{quote(str(c.GetClipProperty("File Path")).replace(chr(92),"/").lstrip("/"),safe="/:")}"/></asset>')
        n = known[c.GetUniqueId()]
        speed = ''
        if path:
            # The curve begins at the very start of the file. Resolve ignores where a curve starts that begins later
            begin = (base+first)/own
            both = lambda x,v:f'<timept time="{round((begin+x/fps)*60000)}/60000s" value="{round((base+first+v)/own*60000)}/60000s" interp="linear"/>'
            speed = '<timeMap frameSampling="optical-flow">'+(f'<timept time="{ticks(base,own)}" value="{ticks(base,own)}" interp="linear"/>' if first else '')+''.join(both(x,v) for x,v in path)+'</timeMap>'
        spine += f'<asset-clip ref="{n}" name="{q(c.GetName())}" offset="{ticks(a,fps)}" start="{ticks(base+first,own)}" duration="{ticks(b-a,fps)}" format="{n}f">{speed}</asset-clip>'
    return ('<?xml version="1.0" encoding="UTF-8"?><!DOCTYPE fcpxml><fcpxml version="1.10"><resources>'
            f'<format id="line" frameDuration="{ticks(1,fps)}" width="{size[0]}" height="{size[1]}"/>{assets}</resources><library><event name="Jarvis"><project name="{q(name)}">'
            f'<sequence format="line" duration="{ticks(length,fps)}" tcStart="0s" tcFormat="NDF"><spine>{spine}</spine></sequence></project></event></library></fcpxml>')

def montage(job):
    d = Desk(False)
    here = d.pool.GetCurrentFolder().GetClipList()
    kind = lambda c:str(c.GetClipProperty('Type'))
    chosen = d.pool.GetSelectedClips() or []
    if isinstance(chosen,dict):
        chosen = list(chosen.values())
    clips = [c for c in chosen if kind(c).startswith('Video')]
    if len(clips)<2:
        clips = [c for c in here if kind(c).startswith('Video')]
    songs = [c for c in chosen if kind(c)=='Audio'] or [c for c in here if kind(c)=='Audio']
    if job.get('song'):
        want = re.sub(r'\W','',job['song'].lower())
        songs = [c for c in here if kind(c)=='Audio' and want in re.sub(r'\W','',c.GetName().lower())]
    if not clips:
        raise Trouble('Open the media pool folder with your clips, or select them there. I see no videos in the one that is open.')
    if len(songs)!=1:
        raise Trouble('I see no music in that folder. Add the song to it.' if not songs else 'There is more than one song there: '+', '.join(c.GetName() for c in songs[:5])+'. Tell me which one.')
    song = songs[0]
    path = song.GetClipProperty('File Path')
    y = sound(path,0,job.get('seconds',30)+4,22050)
    bpm,times,bar = beats(y)
    every = job.get('every',2)
    n = 1
    names = {d.project.GetTimelineByIndex(i).GetName() for i in range(1,d.project.GetTimelineCount()+1)}
    while (name := 'Jarvis montage'+(f' {n}' if n>1 else '')) in names:
        n += 1
    d.fps = float(d.project.GetSetting('timelineFrameRate'))
    limit = round(min(job.get('seconds',30),len(y)/22050)*d.fps)
    marks = [round(t*d.fps) for k,t in enumerate(times) if (k-bar)%every==0]
    marks = [m for m in marks if 6<=m<=limit-6]
    edges = [0]+marks+[limit]
    spans = [(a,b) for a,b in zip(edges,edges[1:])]
    # A clip that is shorter than a cut is left out, so the others still take turns
    most = max(b-a for a,b in spans)/d.fps
    fits = [c for c in clips if int(c.GetClipProperty('Frames') or 0)>most*float(c.GetClipProperty('FPS') or d.fps)+2]
    short = [c.GetName() for c in clips if c not in fits]
    if not fits:
        raise Trouble(f'Your clips are too short for this. Every cut needs about {most:.1f} seconds.')
    clips = fits
    uses = {}
    for k in range(len(spans)):
        uses[k%len(clips)] = uses.get(k%len(clips),0)+1
    seen,pieces = {},[]
    for k,(a,b) in enumerate(spans):
        c = clips[k%len(clips)]
        fps = float(c.GetClipProperty('FPS') or d.fps)
        rate,long = fps/d.fps,int(c.GetClipProperty('Frames'))
        path = [(x,v*rate) for x,v in rush(b-a)] if job.get('ramps',True) and b-a>=8 else None
        need = math.ceil(path[-1][1] if path else (b-a)*rate)+1
        if need>=long:
            path,need = None,math.ceil((b-a)*rate)+1
        u = seen.get(k%len(clips),0)
        seen[k%len(clips)] = u+1
        pieces.append((c,int((long-need)*(u+.5)/uses[k%len(clips)]),a,b,path))
    size = [int(d.project.GetSetting('timelineResolution'+n)) for n in ('Width','Height')]
    file = Path(tempfile.gettempdir())/f'jarvis_{os.getpid()}.fcpxml'
    file.write_text(cutting_list(pieces,size,d.fps,limit,name),encoding='utf-8')
    # The import also makes a compound clip for every curve. Those go in the folder of Jarvis, not between your clips
    place = d.pool.GetCurrentFolder()
    d.pool.SetCurrentFolder(d.folder(MADE))
    try:
        line = d.pool.ImportTimelineFromFile(win(file),dict(timelineName=name,importSourceClips=False,sourceClipsFolders=[place]))
    finally:
        file.unlink(missing_ok=True)
        d.pool.SetCurrentFolder(place)
    if not line:
        raise Trouble('Resolve did not make the montage.')
    if line.GetMediaPoolItem():
        d.pool.MoveClips([line.GetMediaPoolItem()],place)
    line.SetStartTimecode('01:00:00:00')
    d.project.SetCurrentTimeline(line)
    d.use(line)
    d.edit_page()
    # A clip with a curve comes in as a compound clip, and what is inside follows the project
    warp = any(p[4] for p in pieces) and job.get('smooth',True) and bool(d.project.SetSetting('imageMotionEstimationMode','speedWarpBetter'))
    made = d.items('video',1)
    if [(i.GetStart()-d.start,i.GetEnd()-d.start) for i in made]!=spans or not all(i.GetMediaPoolItem() for i in made):
        raise Trouble(f'Resolve did not take all the clips over. Look at the timeline {name}.')
    skipped = []
    for k,(item,(c,first,a,b,path)) in enumerate(zip(made,pieces)):
        shape = [int(n) for n in re.findall(r'\d+',str(c.GetClipProperty('Resolution')))[:2]]
        if path and len(shape)==2 and all(shape):   # inside a compound clip the whole picture is fitted already
            fit = [size[0]/shape[0],size[1]/shape[1]]
            zoom = max(fit)/min(fit)
            if zoom>1.01:
                zoom *= 1.15 if job.get('effect')=='shake' else 1            # a shake would show the black next to it
                item.SetProperty('ZoomX',zoom)
                item.SetProperty('ZoomY',zoom)
        else:
            item.SetProperty('Scaling',3)           # fills the picture
        rate = float(c.GetClipProperty('FPS') or d.fps)/d.fps
        if not path and (rate<1 or rate%1):             # frames have to be made up
            item.SetProperty('RetimeProcess',3)
            item.SetProperty('MotionEstimation',5)
        if job.get('effect') in ('zoom','shake') and k:
            def change(recipe,info):
                recipe[job['effect']] = [0] if job['effect']=='shake' else [punch(0,info['fps'])]
            why = decorate(d,item,change)
            if why:
                skipped.append(f'{c.GetName()} {why}')
    fps = float(song.GetClipProperty('FPS') or d.fps)
    d.put(song,0,round(limit/d.fps*fps),d.start,1,2)
    mark(d,[(d.start+m,'Beat',f'{bpm:g} BPM') for m in marks],BEAT,'Cyan')
    return dict(name=name,bpm=bpm,cuts=len(pieces),clips=len(seen),short=short,ramps=sum(bool(p[4]) for p in pieces),warp=warp,seconds=round(limit/d.fps,1),song=song.GetName(),skipped=skipped,**d.verdict(d.start+edges[1]+3))

# ---- 6. memes and sounds ----

def meme(job):
    """A file at the playhead: its picture on V2 or higher, its sound on A2 or higher."""
    d = Desk()
    d.edit_page()
    at = d.playhead()
    media, = d.files([job['file']],'Memes')
    kind = str(media.GetClipProperty('Type'))
    fps = float(media.GetClipProperty('FPS') or d.fps)
    long = int(media.GetClipProperty('Frames') or 0) if kind!='Audio' else round(job['length']*fps)
    a,b = at,at+max(1,math.ceil(long/fps*d.fps))
    out = dict(name=media.GetName(),at=d.clock(at))
    made = []
    if kind.startswith('Video'):
        t = d.free('video',a,b)
        made.append(d.put(media,0,long,at,t,1))
        out['video'] = f'V{t}'
    if kind=='Audio' or kind=='Video + Audio':
        t = d.free('audio',a,b)
        made.append(d.put(media,0,long,at,t,2))
        out['audio'] = f'A{t}'
    if len(made)==2:
        d.line.SetClipsLinked(made,True)
    if 'video' in out:
        out.update(d.verdict(at+min(5,(b-a)//2)))
    d.go(at)
    return out

# ---- back ----

def undo(job):
    """Open the newest copy that was made of this timeline."""
    d = Desk()
    name = re.sub(r' backup \d\d\.\d\d \d\d\.\d\d(?: \(\d+\))?$','',d.line.GetName())
    if name!=d.line.GetName():
        raise Trouble(f'You are looking at the copy already. The changed one is called {name}.')
    rows = [d.project.GetTimelineByIndex(i) for i in range(1,d.project.GetTimelineCount()+1)]
    rows = [t for t in rows if re.fullmatch(re.escape(name)+r' backup \d\d\.\d\d \d\d\.\d\d(?: \(\d+\))?',t.GetName())]
    if not rows:
        raise Trouble('I made no copy of this timeline. Press Ctrl+Z in Resolve.')
    # Resolve lists them by name, and the name holds day.month: put month first
    def when(t):
        m = re.search(r'backup (\d\d)\.(\d\d) (\d\d)\.(\d\d)(?: \((\d+)\))?$',t.GetName())
        return m[2],m[1],m[3],m[4],int(m[5] or 1)
    last = max(rows,key=when)
    d.project.SetCurrentTimeline(last)
    return dict(name=last.GetName(),changed=name)

def line(job):
    """All clips with a picture, to look for something in them."""
    d = Desk()
    rows = []
    for i in d.pictures() if job.get('where')=='all' else [d.at(d.playhead())]:
        info = i and d.about(i)
        if info and info['normal'] and not info['still']:
            rows.append(dict(file=info['path'],fps=info['fps'],a=info['a'],b=info['b'],start=info['start'],end=info['end'],name=i.GetName()))
    if not rows:
        raise Trouble('There is no video there that I can look through.')
    return dict(rows=rows,fps=d.fps,timeline=d.line.GetUniqueId())

JOBS = dict(silence=silence,spoken=spoken,native=native,captions=captions,shot=shot,cut_out=cut_out,beats=beat_markers,effect=effect,parts=parts,zoom=zoom,plain=plain,smooth=smooth,montage=montage,meme=meme,undo=undo,line=line)

def main():
    job = json.loads(sys.stdin.buffer.read())
    # The library writes lines of its own to stdout, so the answer goes through a copy that only this program has
    answer = os.fdopen(os.dup(1),'wb')
    os.dup2(2,1)
    try:
        out = dict(ok=JOBS[job['op']](job))
    except Trouble as exc:
        out = dict(trouble=str(exc))
    except Exception as exc:
        import traceback
        spot = traceback.extract_tb(exc.__traceback__)[-1]
        out = dict(error=f'{type(exc).__name__} {exc}'[:300]+f' ({Path(spot.filename).name} {spot.lineno})')
    answer.write(json.dumps(out).encode())
    answer.close()
    os._exit(0)                  # the library can hang or crash while it is being put away

if __name__=='__main__':
    main()
