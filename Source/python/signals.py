"""What other parts of Maya may know about her, and how they hear it: the contract between the two developers, version 1. The words of it stand in docs/coordination/INTEGRATION-CONTRACT.md.

- listen(fn): every signal as a dict. Each listener has a thread and a line of its own, so one that is slow, hangs or falls over never holds her voice or her talk.
- state(): how everything is now, for somebody who comes later or connects again.
- speech(): what is heard at this moment and how far it is. For lips.
- may(work) and limit(...): the part that watches the PC says what has to rest.
Nothing in here waits, asks a model or goes online, and no words of a private line are ever in it.
"""
import queue
import sys
import threading
import time
import speech_gate

VERSION = '1.0'
NAMES = ('speech.start','speech.end','mood','face','gesture','viewer','gift','show','game','stream','microphone','mute','emergency','brain','performance','health','limits','avatar','resources')
MOST = 400                       # signals that wait for a slow listener. Then the oldest are lost, and the next one says how many
_ears = []
_number = 0
_lock = threading.Lock()

class Ear:
    """One listener."""
    def __init__(self,fn,names):
        self.fn,self.names,self.line,self.lost,self.faults,self.on = fn,frozenset(names or NAMES),queue.Queue(MOST),0,0,True
        threading.Thread(target=self._run,daemon=True,name='signals '+getattr(fn,'__name__','ear')[:30]).start()
    def put(self,row):
        if not self.on or row['name'] not in self.names:
            return
        while True:
            try:
                return self.line.put_nowait(row)
            except queue.Full:
                try:
                    self.line.get_nowait()
                    self.lost += 1
                except queue.Empty:
                    pass
    def _run(self):
        while True:
            row = self.line.get()
            if row is None or not self.on:
                return
            if self.lost:
                row,self.lost = dict(row,lost=self.lost),0
            try:
                self.fn(row)
            except Exception as exc:
                self.faults += 1
                if self.faults in (1,10,100):
                    import activity
                    activity.event('signals',f'a listener / {type(exc).__name__} / {self.faults}')
    def close(self):
        self.on = False
        with _lock:
            if self in _ears:
                _ears.remove(self)
        try:
            self.line.put_nowait(None)
        except queue.Full:
            pass
def listen(fn,names=None):
    """fn(signal) for each signal, or only for these names. Returns an Ear: close() ends it."""
    wrong = set(names or ())-set(NAMES)
    if wrong:
        raise ValueError('Unknown signals: '+', '.join(sorted(wrong)))
    ear = Ear(fn,names)
    with _lock:
        _ears.append(ear)
    return ear
def send(name,/,**data):
    """Something happened. From any thread, and back at once."""
    global _number
    if name not in NAMES:
        raise ValueError('Unknown signal: '+name)
    if name=='resources':
        resources.clear()
        resources.update(data)
    with _lock:
        _number += 1
        row = dict(v=VERSION,n=_number,name=name,at=time.monotonic(),time=time.time(),data=data)
        ears = list(_ears)
    for ear in ears:
        ear.put(row)
    return row

# ---- her voice ----

_line = 0
_heard = None                    # the number of the sentence that is heard, and its words when viewers hear them too
def voice(on,text='',secret=False,public=False,whole=False):
    """speech_gate tells each sentence, in the thread that plays it."""
    global _line,_heard
    if on:
        _line += 1
        row = speech_gate.now
        open_ = bool(public and not secret)
        _heard = dict(line=_line,text=str(text)[:600] if open_ else '',public=open_,seconds=round(len(row[0])/row[1],3) if row else 0.,rate=int(row[1]) if row else 0)
        send('speech.start',**_heard)
    elif _heard:
        last,_heard = _heard,None
        send('speech.end',line=last['line'],whole=bool(whole),stopped=not whole)
def speech():
    """What is heard at this moment, or None: number, place in seconds, length, and how loud (0 to 1). The sound itself is speech_gate.now, only for reading."""
    row,line = speech_gate.now,_heard
    if not row or not line:
        return None
    samples,rate,since = row
    import window
    return dict(line,position=round(max(0.,min(line['seconds'],time.monotonic()-since)),3),level=window.level())

# ---- what has to rest ----

WORK = ('ideas','build','learning')          # what she begins by herself, building in the playground, and training without viewers
_limits = {}                     # {who: {work: False}}
mode = dict(name='normal',why='',by='')
def limit(by,allow=None,name='',why=''):
    """The part that watches the PC: limit('performance', dict(build=False), 'gaming', 'World of Warcraft'). allow None takes its word back."""
    if allow is None:
        _limits.pop(by,None)
    else:
        wrong = set(allow)-set(WORK)
        if wrong:
            raise ValueError('Unknown work: '+', '.join(sorted(wrong)))
        _limits[by] = {k:bool(v) for k,v in allow.items()}
    if name:
        mode.update(name=str(name)[:30],why=str(why)[:120],by=str(by)[:30])
        send('performance',**mode)
    send('limits',**{w:may(w) for w in WORK})
def may(work):
    """Is this allowed now? Talking is not in the list: it is always allowed. Without anybody who watches the PC, only the old gaming switch counts."""
    if any(row.get(work) is False for row in _limits.values()):
        return False
    team = sys.modules.get('team')
    return not (work=='ideas' and not _limits and team and team.gaming)

# ---- how everything is ----

resources = {}                   # the last that the hardware monitor told
renderer = 'vtube'               # who moves her face: 'vtube', or the name of another part. See claim()
_face = {}
def claim(name='vtube'):
    """Another part shows her face now, so the line to VTube Studio rests. claim() gives it back."""
    global renderer,_face
    renderer = str(name or 'vtube')[:30]
    _face = {} if renderer=='vtube' else dict(renderer=renderer,available=True,why='')
    return renderer
def face(available,why=''):
    """The renderer that took her face tells if it works. Her voice and her talk do not wait for it."""
    global _face
    if renderer!='vtube':
        _face = dict(renderer=renderer,available=bool(available),why=str(why)[:120])
def _safe(fn,usual=None):
    try:
        return fn()
    except Exception:
        return usual
def _slow():
    """What changes now and then. {signal: data}. Only what is known already, nothing is asked."""
    import brains,hosting,stage,team,window
    sess = stage.session()
    face = getattr(stage.find('maya_vtuber'),'_VTS',None) or {}
    obs = getattr(stage.find('obs_tools'),'status',None) or {}
    tale = getattr(sys.modules.get('conversation'),'rounds',None)
    return dict(
        show=dict(name=stage.showing(),hosting='alone' if hosting.away() else 'with Robin',quiet=bool(stage.hushed())),
        game=dict(running=bool(tale and tale.running()),pc=str(team.game[0]) if team.game else '',gaming=bool(team.gaming)),
        stream=dict(live=bool(stage.live()),obs=bool(obs.get('on')),recording=bool(obs.get('recording'))),
        microphone=dict(on=bool(sess and sess.voice.enabled)),
        mute=dict(on=bool(sess and not sess.voice.output)),
        avatar=_face or dict(renderer=renderer,available=bool(renderer=='vtube' and face.get('connected')),why=''),
        mood=window.mood() or dict(name='neutral',strength=0.))
def state():
    """Everything at once. Each part is None when nobody knows."""
    import brains
    out = _safe(_slow,{}) or {}
    return dict(v=VERSION,n=_number,speech=_safe(speech),brain=_safe(lambda:dict(model=brains.active[1],profile=brains.active[0],state='known')),performance=dict(mode),limits={w:may(w) for w in WORK},resources=dict(resources),health=_safe(_health,{}),**{k:out.get(k) for k in ('show','game','stream','microphone','mute','mood','avatar')})
def _health():
    import live_parts
    return {i:r.get('state') for i,r in live_parts.rows.items()}
_before = {}
def look():
    """Sends what changed since the last look. main.py calls it once a second, in the loop of the program."""
    global _before
    new = _safe(_slow)
    if new is None:
        return 0
    health = _safe(_health,{})
    n = 0
    for k,v in new.items():
        if k in _before and _before[k]!=v:
            send(k,**v)
            n += 1
    for k,v in health.items():
        if _before.get('health',{}).get(k,v)!=v:
            send('health',part=k,state=v)
            n += 1
    _before = dict(new,health=health)
    return n
_job = None
def start():
    """With the program. Cheap: one look at things that are known already."""
    import asyncio
    global _job
    async def run():
        while True:
            await asyncio.sleep(1)
            look()
    if _job is None or _job.done():
        _job = asyncio.get_running_loop().create_task(run())
