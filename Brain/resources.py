"""Who may use the graphics card at this moment.

Three rules:
- Talking with Robin goes first. A picture that she looks at only for herself stops at once when Robin speaks or asks something, and is not looked at again until that is over.
- The picture model is only loaded when it fits next to the brain. A model that has to share the card with main memory makes everything slow.
- When a game needs the card, she talks less by herself. She still answers as always.
There is no second language model, and nothing here unloads a model: other programs use Ollama too.
"""
import json
import socket
import threading
import time
from collections import deque
from contextvars import ContextVar
from http.client import HTTPConnection
from urllib.parse import urlsplit
import Brain
from Brain import events

GB = 2**30
FREE = 4.7                       # GB that the picture model (4.1) needs with its working memory
who = ContextVar('who',default='question')       # for whom a picture is looked at. 'question': Robin asked. 'talk': only for herself

class GivesWay(Exception):
    """Something more important needs the card. The work is dropped, and that is no error."""

_lock = threading.Lock()
_running = set()
class _Work:
    def __init__(self,kind):
        self.kind,self.sock,self.gone = kind,None,False
    def stop(self):
        self.gone = True
        if self.sock:
            try:
                self.sock.shutdown(socket.SHUT_RDWR)         # Ollama stops too when nobody listens any more
            except OSError:
                pass

def _hear(event):
    """Robin begins, or asks: what runs for something lower makes room."""
    if event.state=='now' and event.rank>=events.RANK['serious'] and Brain.on('resources'):
        make_room(event.rank)
events.listen(_hear)
def make_room(rank):
    with _lock:
        lower = [w for w in _running if events.RANK[w.kind]<rank]
    for work in lower:
        work.stop()
    return len(lower)

def direct():
    """Is Robin talking, or does Robin wait for an answer?"""
    if events.above('serious'):
        return True
    try:
        import stage
        return bool(stage.called())
    except Exception:
        return False

def _loaded(url):
    parts = urlsplit(url)
    conn = HTTPConnection(parts.hostname,parts.port or 80,timeout=3)
    try:
        conn.request('GET','/api/ps')
        return {m['name']:m.get('size_vram') or 0 for m in json.loads(conn.getresponse().read()).get('models') or []}
    finally:
        conn.close()
def fits(url,model):
    """Is this model in the card, or is there room for it? True when nobody can tell, as before."""
    try:
        import gpu
        if any(n.removesuffix(':latest')==model.removesuffix(':latest') for n in _loaded(url)):
            return True
        size,used = gpu.total(),gpu.used()
        return not size or used is None or (size-used)/GB>=FREE
    except Exception:
        return True

pause_background_vision = False

def picture(url,body,seconds):
    """One question to the picture model, in a thread. Returns the answer of Ollama. GivesWay when something more important comes, or when there is no room for it."""
    kind = who.get()
    if pause_background_vision and kind!="question":
        raise GivesWay("background vision paused for gaming")
    parts = urlsplit(url)
    if Brain.on('resources') and kind!='question':
        if direct():
            raise GivesWay('Robin goes first')
        if not fits(url,body['model']):
            raise GivesWay('no room in the card')
    work = _Work(kind)
    conn = HTTPConnection(parts.hostname,parts.port or 80,timeout=seconds)
    with _lock:
        _running.add(work)
    try:
        conn.connect()
        work.sock = conn.sock
        if work.gone or Brain.on('resources') and kind!='question' and direct():      # it came between the look and the start
            raise GivesWay('Robin goes first')
        conn.request('POST','/api/chat',json.dumps(body).encode('utf-8'),{'Content-Type':'application/json'})
        answer = conn.getresponse()
        data = answer.read()
        if work.gone:
            raise GivesWay('Robin goes first')
        if answer.status!=200:
            raise RuntimeError(f'Ollama answered {answer.status}')
        return json.loads(data)
    except GivesWay:
        raise
    except Exception:
        if work.gone:
            raise GivesWay('Robin goes first') from None
        raise
    finally:
        with _lock:
            _running.discard(work)
        conn.close()

# ---- a game that needs the card ----

_felt = deque(maxlen=5)          # the last ten seconds: is the card at its limit while a game runs?
def feel(info,game):
    """The window reads the card every two seconds anyway. This only looks at the numbers."""
    load,size,used = info.get('gpu'),info.get('vram_total'),info.get('vram')
    _felt.append(bool(game) and (load is not None and load>=95 or bool(size) and used is not None and size-used<.8))
def tight():
    """Has a game needed the whole card for about ten seconds?"""
    return Brain.on('resources') and len(_felt)==_felt.maxlen and all(_felt)
def pace():
    """How much longer she waits before she says something by herself."""
    return 1.8 if tight() else 1.
