"""The list of what happens, and what goes first.

An event has a kind, a time, "public or private" and "really seen or invented for practice". No words are written into it: of a sentence of Robin's or of a viewer it
only knows that there was one. The list lives in memory and is gone with the program.

Two ways to use it:
- tell(kind)            something happened at one moment, for example a viewer wrote
- with doing(kind):     something that lasts: Robin speaks, she answers, she says a line
What lasts and ranks higher holds the lower things back: a line that has not begun is dropped, and work that runs on the graphics card for something lower makes room.
A sentence of hers that is heard already is only stopped by Robin and by "stop", never by a viewer, because half sentences sound broken.
"""
import asyncio
import contextlib
import itertools
import time
from collections import deque
from contextvars import ContextVar
import Brain

RANK = dict(stop=90,robin=80,question=70,serious=65,viewer=50,game=40,found=30,plan=20,talk=10)
MOST = 600.                      # seconds. Something that never said its end does not hold everything back for ever
kind = ContextVar('kind',default='')     # what the line is that she is about to say. Empty: stage.py works it out

class Event:
    __slots__ = 'number','kind','at','public','seen','state','ended'
    def __init__(self,kind,public=False,seen=True):
        self.number,self.kind,self.at,self.public,self.seen,self.state,self.ended = next(_numbers),kind,time.monotonic(),bool(public),bool(seen),'now',None
    @property
    def rank(self):
        return RANK[self.kind]
    def __repr__(self):
        return f'<{self.kind} {self.state}>'
_numbers = itertools.count(1)
rows = deque(maxlen=400)
_lasting = {}
_ears = []

def listen(fn):
    """fn(event) is called at each begin and each end. It must be quick, and an error in it hurts nobody."""
    if fn not in _ears:
        _ears.append(fn)
def _say(event):
    for fn in list(_ears):
        try:
            fn(event)
        except Exception as exc:
            with contextlib.suppress(Exception):
                import activity
                activity.event('events',f'{event.kind} / {type(exc).__name__}')

def _scene():
    """(can others hear it, is it real) for this moment."""
    try:
        import practice
        import stage
        return bool(stage.live()),not practice.now
    except Exception:
        return False,True

def tell(kind,public=None,seen=None):
    """Something happened. Returns the event, or None when the list is off."""
    if not Brain.on('events') or kind not in RANK:
        return None
    live,real = _scene()
    event = Event(kind,live if public is None else public,real if seen is None else seen)
    event.state,event.ended = 'past',event.at
    rows.append(event)
    _say(event)
    return event
def begin(kind,public=None,seen=None):
    if not Brain.on('events') or kind not in RANK:
        return None
    live,real = _scene()
    event = Event(kind,live if public is None else public,real if seen is None else seen)
    rows.append(event)
    _lasting[event.number] = event
    _say(event)
    return event
def end(event,state='done'):
    if event and _lasting.pop(event.number,None):
        event.state,event.ended = state,time.monotonic()
        _say(event)
@contextlib.contextmanager
def doing(kind,public=None,seen=None):
    event = begin(kind,public,seen)
    try:
        yield event
    except BaseException as exc:
        end(event,'stopped' if isinstance(exc,asyncio.CancelledError) else 'failed')
        raise
    end(event)

def now():
    """What lasts at this moment, the most important first."""
    old = time.monotonic()-MOST
    for number,event in list(_lasting.items()):
        if event.at<old:
            end(event,'forgotten')
    return sorted(_lasting.values(),key=lambda e:-e.rank)
def above(kind,but=None):
    """The thing that lasts now and goes before this kind, or None."""
    if not Brain.on('events'):
        return None
    rank = RANK[kind]
    return next((e for e in now() if e.rank>rank and e is not but),None)
def lately(seconds=60,*kinds):
    since = time.monotonic()-seconds
    return [e for e in rows if e.at>=since and (not kinds or e.kind in kinds)]
def clear():
    rows.clear()
    _lasting.clear()

class Mouth:
    """One line at a time, like a lock. But when several lines wait, the most important one is next, not the oldest."""
    def __init__(self):
        self.taken,self.line,self.count = False,[],itertools.count()
    def locked(self):
        return self.taken
    async def __aenter__(self):
        await self._wait(RANK['plan'])
        return self
    async def __aexit__(self,*exc):
        self._next()
    @contextlib.asynccontextmanager
    async def turn(self,kind):
        await self._wait(RANK[kind])
        try:
            yield self
        finally:
            self._next()
    async def _wait(self,rank):
        if not self.taken and not self.line:
            self.taken = True
            return
        turn = asyncio.get_running_loop().create_future()
        row = (-rank if Brain.on('events') else 0,next(self.count),turn)           # switched off: the oldest first, as in 3.1
        self.line.append(row)
        try:
            await turn
        except asyncio.CancelledError:
            if row in self.line:
                self.line.remove(row)
            elif turn.done() and not turn.cancelled():
                self._next()             # it was given to us in the same moment
            raise
    def _next(self):
        self.line = [r for r in self.line if not r[2].done()]
        if self.line:
            row = min(self.line,key=lambda r:r[:2])
            self.line.remove(row)
            row[2].set_result(None)      # taken stays True: it goes from hand to hand
        else:
            self.taken = False
