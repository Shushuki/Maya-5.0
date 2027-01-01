"""What the phones see: one page for TikTok LIVE Studio, and the page of the simulator. Both only on this PC.

http://127.0.0.1:21300/portrait    1080 x 1920: thank-you cards, what she says, the open question. Transparent, so her figure from VTube Studio stands behind it
http://127.0.0.1:21300/simulator   pretend viewers for a test
The port stays the same, so the link in LIVE Studio is pasted once. /state is public by nature: only what viewers hear and see anyway.
Nothing that a viewer writes is ever shown here. Names and gifts are checked before, by the plugin.
"""
import json
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path

PAGES = Path(__file__).resolve().parent.parent/'interface'/'tiktok'
FIRST,TRIES = 21300,6
STAYS = 20                       # seconds in which a card still counts for a page that was just opened
CSP = ("default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-src 'self'; frame-ancestors 'self'; "
    "img-src 'self' data: https://*.tiktokcdn.com https://*.tiktokcdn-us.com https://*.tiktokcdn-eu.com https://*.tiktokcdn-in.com https://*.ttlivecdn.com https://*.ibyteimg.com https://*.muscdn.com https://*.tiktokv.com")

_lock = threading.Lock()
_cards = deque(maxlen=40)        # dict(id, at, ...)
_number = 0
_now = dict(state='idle',mood='neutral',level=0.,line='',board=None,text='',on=False,test=False,goal=None,game=None,power=0,top=None,away='',legend=[])
FUN = dict(goal=None,game=None,power=0,top=None,away='',legend=[])
_log = deque(maxlen=300)         # of the simulator
_told = 0
server,port = None,0
ask = None                       # the plugin: what the simulator wants, a dict in and a dict out

class Watcher:
    """Sits where the picture in OBS sits, so it gets the same checked words and nothing else."""
    phone = True
    async def send_json(self,packet):
        kind,data = packet.get('kind'),packet.get('data')
        with _lock:
            if kind in ('state','level'):
                _now[kind] = data
            elif kind=='mood':
                _now['mood'] = (data or {}).get('name','neutral')
            elif kind=='subtitle':
                _now['line'] = str(data.get('text',''))[:400] if data and data.get('on') else ''
            elif kind=='board':
                _now['board'] = dict(title=str(data.get('title',''))[:60],text=str(data.get('text',''))[:160],count=str(data.get('count',''))[:12]) if data and data.get('text') else None
            elif kind=='publicCard' and isinstance(data,dict) and data.get('hide'):
                _cards.clear()
                _now.update(line='',game=None,top=None)
        if kind=='subtitle' and data and data.get('on') and _now['test']:
            log('maya',str(data.get('text',''))[:400])
    async def close(self):
        pass
watcher = Watcher()

def show(on,test=False):
    """A live or a test begins or ends."""
    import window
    with _lock:
        _now.update(on=bool(on),test=bool(test),line='',board=None,**FUN)
        _cards.clear()
        if not on:
            _now['text'] = ''
    (window.watchers.add if on else window.watchers.discard)(watcher)

def card(**what):
    """A card for some seconds. With the same key it changes the one that is there, for a combo that is still growing."""
    global _number
    with _lock:
        old = next((c for c in _cards if what.get('key') and c.get('key')==what['key'] and time.monotonic()-c['at']<12),None)
        _number += 1
        if old:
            old.update(what,at=time.monotonic(),id=_number)
        else:
            _cards.append(dict(what,at=time.monotonic(),id=_number,card=_number))
def put(**what):
    """The goal, the game, the meter and the best givers."""
    with _lock:
        _now.update({k:v for k,v in what.items() if k in FUN})
def text(words):
    with _lock:
        _now['text'] = str(words)[:80]
def clear():
    with _lock:
        _cards.clear()
        _now.update(line='',board=None,text='',**FUN)
def state(after=-1):
    with _lock:
        now = time.monotonic()
        rows = [{k:v for k,v in c.items() if k not in ('at','key')} for c in _cards if c['id']>after and now-c['at']<STAYS] if after>=0 else []
        return dict(_now,last=_number,cards=rows)

def log(who,words):
    """One line on the page of the simulator."""
    global _told
    with _lock:
        _told += 1
        _log.append(dict(id=_told,who=who,text=str(words)[:400]))

class Page(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    timeout = 20
    def log_message(self,*args):
        pass
    def _named(self):
        """LIVE Studio takes no address with 127.0.0.1. localtest.me is a public name for this PC, so it may see the picture for the viewers and nothing else."""
        return self.headers.get('Host','')==f'localtest.me:{port}' and self.path.partition('?')[0] in ('/','/portrait','/state')
    def _ours(self):
        """Only this PC asks for this PC. A page from the internet that points its name here is refused."""
        return self.headers.get('Host','') in (f'127.0.0.1:{port}',f'localhost:{port}')
    def _send(self,body,kind='application/json',status=200):
        self.send_response(status)
        for name,value in (('Content-Type',kind),('Content-Length',str(len(body))),('Cache-Control','no-store'),('X-Content-Type-Options','nosniff'),('Content-Security-Policy',CSP),('Referrer-Policy','no-referrer')):
            self.send_header(name,value)
        self.end_headers()
        self.wfile.write(body)
    def _json(self,what,status=200):
        self._send(json.dumps(what,ensure_ascii=False).encode(),status=status)
    def do_GET(self):
        if not self._ours() and not self._named():
            return self._json(dict(error='no'),403)
        path,_,query = self.path.partition('?')
        number = next((int(v) for k,_,v in (p.partition('=') for p in query.split('&')) if k=='after' and v.isdigit() and len(v)<12),-1)
        if path=='/state':
            return self._json(state(number))
        if path=='/log':
            with _lock:
                rows = [r for r in _log if r['id']>number]
            return self._json(dict(rows=rows,**_now_short()))
        name = {'/':'portrait','/now':None}.get(path,path.strip('/'))
        if name in ('portrait','simulator') and (PAGES/f'{name}.html').is_file():
            return self._send((PAGES/f'{name}.html').read_bytes(),'text/html; charset=utf-8')
        self._json(dict(error='not here'),404)
    def do_POST(self):
        """Only the page of the simulator: its own address, and a header that no other website can send without being asked first."""
        size = self.headers.get('Content-Length','')
        size = int(size) if size.isdigit() and len(size)<6 else 0
        body = self.rfile.read(size) if 0<size<=8192 else b''
        if not self._ours() or self.headers.get('Origin') not in (f'http://127.0.0.1:{port}',f'http://localhost:{port}') or self.headers.get('X-Maya')!='1' or self.path!='/simulator' or not ask:
            self.close_connection = True
            return self._json(dict(error='no'),403)
        try:
            what = json.loads(body)
            got = ask(what) if isinstance(what,dict) else dict(error='no')
        except ValueError:
            got = dict(error='no')
        except Exception as exc:
            got = dict(error='That did not work: '+type(exc).__name__)
        self._json(got)

def _now_short():
    return dict(on=_now['on'],test=_now['test'])

class _Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False      # two programs on one port would steal each other's pages

def open_():
    """Start it once. The port, or 0."""
    global server,port
    if server:
        return port
    for n in range(FIRST,FIRST+TRIES):
        try:
            server = _Server(('127.0.0.1',n),Page)
        except OSError:
            continue
        port = n
        threading.Thread(target=server.serve_forever,daemon=True,name='tiktok screen').start()
        return port
    return 0
def close():
    global server,port
    if server:
        server.shutdown()
        server.server_close()
        server,port = None,0
def studio_link():
    """For LIVE Studio: it wants to see a name with a dot, and what stands behind # never leaves the browser."""
    return link()+'#tiktok.studio'
def link(page='portrait'):
    return f'http://127.0.0.1:{open_()}/{page}'
