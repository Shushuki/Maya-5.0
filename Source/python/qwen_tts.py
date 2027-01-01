"""Qwen3-TTS on this PC, through any server with an OpenAI-style /v1/audio/speech address.

It is a local voice, so private answers go here too. That is why only an address on this PC is accepted.
If the server is off, voice.py uses Piper. Looking whether it is back happens in the background, so no sentence has to wait for it."""
import http.client
import json
import queue
import socket
import threading
import time
from urllib.parse import urlsplit
from config import env
from ms_tts import plain

URL = env('QWEN_TTS_URL','http://localhost:8000/v1/audio/speech').strip()
VOICE = env('QWEN_TTS_VOICE','jarvis').strip() or 'jarvis'
MODEL = env('QWEN_TTS_MODEL','qwen3-tts').strip() or 'qwen3-tts'
try:
    RATE = int(env('QWEN_TTS_RATE','24000'))
    if not 8000<=RATE<=48000:
        raise ValueError
except ValueError:
    RATE = 24000
LANGUAGES = ('en',)     # Norwegian is not among the languages Qwen3-TTS was made for
CONNECT = 2             # seconds to reach the server
PATIENCE = 20           # seconds until the first sound
STALL = 8               # seconds without anything new after that
AGAIN = 30              # seconds between looks at a server that was off

rate = RATE             # what the server really sends, once it has said so
first = None            # seconds until the last text could be heard
_up = None              # None: not tried yet
_looked = -AGAIN
_speed = None           # seconds of sound made per second, from the last text
_plain_body = False     # this server does not accept the streaming words

class QwenError(Exception):
    """Nothing came from the local server. Piper takes over."""
class Offline(QwenError):
    pass

def problem():
    """Why this voice cannot be used at all, or ''."""
    if not URL:
        return 'switched off'
    u = urlsplit(URL)
    try:
        good = u.scheme=='http' and u.hostname in ('localhost','127.0.0.1','::1') and (u.port or 80) and not u.username and u.path.startswith('/')
    except ValueError:
        good = False
    return '' if good else 'QWEN_TTS_URL must be an http address on this PC'

def ready(lang='en'):
    """Worth trying for this sentence."""
    return lang in LANGUAGES and not problem() and _up is not False

def connect():
    """An open connection, within CONNECT seconds altogether."""
    u = urlsplit(URL)
    # "localhost" can mean two addresses. Windows takes seconds to give up on a closed one, so the usual one goes first.
    hosts = ('127.0.0.1','::1') if u.hostname=='localhost' else (u.hostname,)
    for host in hosts:
        line = http.client.HTTPConnection(host,u.port or 80,timeout=CONNECT/len(hosts))
        try:
            line.connect()
            return line
        except OSError:
            line.close()
    raise Offline('The local Qwen3-TTS server is off')

def look():
    """Is the server there? Only opens and closes a connection."""
    global _up,_looked
    if problem():
        return False
    _looked = time.monotonic()
    try:
        connect().close()
        _up = True
    except Offline:
        _up = False
    return _up

def look_later():
    """The same in the background, not too often."""
    global _looked
    if not problem() and time.monotonic()-_looked>=AGAIN:
        _looked = time.monotonic()
        threading.Thread(target=look,daemon=True).start()

def body(text):
    data = dict(model=MODEL,input=text,voice=VOICE,response_format='pcm')
    if not _plain_body:
        # Servers use different words for "send it while you make it". Most ignore the one they do not know.
        data.update(stream=True,stream_format='audio')
    return json.dumps(data).encode()

def _shut(line):
    """Ends a read that is still waiting in the other thread."""
    try:
        if line.sock:
            line.sock.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass
    line.close()

def _fetch(line,text,out):
    """Runs in its own thread, because reading can wait for a long time and Stop must work at once."""
    global _speed
    begun,size = time.perf_counter(),0
    try:
        line.sock.settimeout(PATIENCE+STALL)
        line.request('POST',urlsplit(URL).path+('?'+urlsplit(URL).query if urlsplit(URL).query else ''),body(text),{'Content-Type':'application/json','Accept':'audio/pcm','User-Agent':'Jarvis'})
        answer = line.getresponse()
        kind = (answer.headers.get('Content-Type') or '').split(';')[0].strip().lower()
        out.put(('head',(answer.status,kind,answer.headers.get('X-Audio-Sample-Rate') or answer.headers.get('X-Sample-Rate') or '')))
        while answer.status==200 and (block := answer.read1(4096)):
            size += len(block)
            out.put(('sound',block))
        if size>RATE*2:
            _speed = size/2/RATE/(time.perf_counter()-begun)      # for _hold, the next time
        out.put(('end',None))
    except (OSError,http.client.HTTPException,ValueError,AttributeError) as exc:
        out.put(('broken',type(exc).__name__))

WHY = {400:'Check QWEN_TTS_VOICE and QWEN_TTS_MODEL',401:'The server wants a key',404:'Check QWEN_TTS_URL and QWEN_TTS_VOICE',422:'Check QWEN_TTS_VOICE and QWEN_TTS_MODEL',503:'The server is still loading its model'}

def _hold(text):
    """Seconds of sound to collect first. A server that is slower than speech would stutter without this."""
    if _speed is None or _speed>=1.1:
        return .12
    return min(20,.3+len(text)/15*(1-min(1,_speed/1.1)))

def play(text,lang,write,stopped):
    """Hand over sound as it arrives, as in ms_tts. Raises QwenError if nothing, or only a part, came."""
    global _up,_looked,_plain_body,_speed,first,rate
    text = plain(text).strip()
    if not text or stopped():
        return
    if problem() or lang not in LANGUAGES:
        raise QwenError(problem() or 'not for this language')
    if _up is False:
        look_later()
        raise Offline('The local Qwen3-TTS server is off')
    begun = time.perf_counter()
    try:
        line = connect()
    except Offline:
        _up,_looked = False,time.monotonic()
        raise
    _up = True
    out = queue.Queue()
    threading.Thread(target=_fetch,args=(line,text,out),daemon=True).start()
    spare,held,heard,total,need = b'',b'',False,0,_hold(text)
    fed = time.perf_counter()
    try:
        while True:
            try:
                kind,data = out.get(timeout=.04)
            except queue.Empty:
                if stopped():
                    return
                if time.perf_counter()-fed>(STALL if total else PATIENCE):
                    _up,_looked = False,time.monotonic()
                    raise QwenError('The local Qwen3-TTS server does not answer')
                continue
            if stopped():
                return
            fed = time.perf_counter()
            if kind=='head':
                status,sort,said = data
                if status in (400,422) and not _plain_body:
                    _plain_body = True          # perhaps it only disliked the streaming words
                    return play(text,lang,write,stopped)
                if status!=200:
                    _up,_looked = False,time.monotonic()
                    raise QwenError(f"{WHY.get(status,'The local Qwen3-TTS server failed')} (HTTP {status})")
                if sort.startswith(('text/','application/json')) or sort in ('audio/mpeg','audio/mp3','audio/wav','audio/x-wav','audio/flac','audio/opus','audio/ogg','audio/aac'):
                    raise QwenError('The server sent '+sort+' instead of pcm')
                rate = int(said) if said.isdigit() and 8000<=int(said)<=48000 else RATE
                continue
            if kind=='sound':
                total += len(data)
                held += data
                if held[:4]==b'RIFF':
                    raise QwenError('The server sent wav instead of pcm')
                if not heard and len(held)<need*rate*2:
                    continue
            # Two bytes are one sample, so an odd byte waits for the next piece
            sound = spare+held
            size = len(sound)//2*2
            spare,held = sound[size:],b''
            if size:
                if not heard:
                    heard,first = True,time.perf_counter()-begun
                if not write(sound[:size]):
                    return
            if kind=='broken':
                raise QwenError('The connection to the local Qwen3-TTS server broke')
            if kind=='end':
                if not heard:
                    raise QwenError('The local Qwen3-TTS server sent no sound')
                return
            if kind=='sound':
                fed = time.perf_counter()       # playing took time, which is not the server's fault
    finally:
        _shut(line)
