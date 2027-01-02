"""The closed box for what Maya builds, and the picture for the stream. A small server of its own, only on this PC.

http://localhost:PORT/p/...      a preview for Robin. Another address than Maya's window on purpose: the browser puts it into a process of its own, so a page that hangs does not take her window along
http://127.0.0.1:PORT/show/KEY   the browser source for OBS. ?shape=tall for TikTok. Shows what Robin allowed and nothing else, from a copy that was made when he said yes
What she built is strange code. It gets: no internet, no files, no cookies, no window of Maya, no camera, microphone, clipboard, downloads, popups, and it can not lead anywhere else.
"""
import json
import re
import secrets
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import play_store as store

PAGE = Path(__file__).resolve().parent.parent/'interface'/'play'/'show.html'
FIRST,TRIES = 21320,6
BOX = ("sandbox allow-scripts; default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob:; media-src data: blob:; font-src data:; "
    "connect-src 'none'; form-action 'none'; base-uri 'none'; object-src 'none'; frame-src 'none'; worker-src 'none'; frame-ancestors {}")
NEVER = 'camera=(), microphone=(), geolocation=(), clipboard-read=(), clipboard-write=(), display-capture=(), fullscreen=(), usb=(), serial=(), hid=(), bluetooth=(), midi=(), payment=(), screen-wake-lock=()'
# It stands in front of every page of hers: tells faults and that it is alive, takes what chat plays, and gives a memory that ends with the page
HEAD = """<script>(()=>{const P=window.parent,say=(k,d)=>{try{P.postMessage({maya:k,d},'*')}catch(e){}},no=()=>null;let n=0;
addEventListener('error',e=>{if(n++<8)say('fault',String(e.message||'A part did not load').slice(0,200)+(e.lineno?' (line '+Math.max(1,e.lineno-LINES)+')':''))},true);addEventListener('unhandledrejection',e=>{if(n++<8)say('fault',String(e.reason).slice(0,200))});
addEventListener('securitypolicyviolation',e=>{if(n++<8)say('fault','It wanted something that is not allowed: '+e.violatedDirective)});
for(const k of['open','alert','print'])window[k]=no;window.confirm=()=>true;window.prompt=()=>'';for(const k of['RTCPeerConnection','webkitRTCPeerConnection','WebSocket','EventSource','Worker','SharedWorker'])try{Object.defineProperty(window,k,{value:undefined})}catch(e){}
for(const k of['localStorage','sessionStorage']){const m=new Map;try{Object.defineProperty(window,k,{value:{getItem:x=>m.has(String(x))?m.get(String(x)):null,setItem:(x,v)=>{if(m.size<200)m.set(String(x),String(v).slice(0,20000))},removeItem:x=>m.delete(String(x)),clear:()=>m.clear(),key:i=>[...m.keys()][i]??null,get length(){return m.size}}})}catch(e){}}
const L=[];window.Maya={onChat:f=>{if(typeof f==='function')L.push(f)},score:(who,points)=>say('score',{who:String(who).slice(0,40),points:Number(points)||0}),event:t=>say('event',String(t).slice(0,160))};
addEventListener('message',e=>{if(e.source!==P||!e.data||e.data.maya!=='chat')return;for(const f of L)try{f({name:e.data.name,command:e.data.command,text:e.data.text})}catch(x){say('fault',String(x))}});
addEventListener('click',e=>{const a=e.target&&e.target.closest&&e.target.closest('a[href]');if(a&&!String(a.getAttribute('href')).startsWith('#'))e.preventDefault()},true);addEventListener('submit',e=>e.preventDefault(),true);
setInterval(()=>say('beat',1),500);say('beat',1)})()</script>"""
HEAD = HEAD.replace('LINES',str(HEAD.count('\n')))
def boxed(raw):
    """Her page with the piece in front."""
    text = raw.decode('utf-8','replace')
    m = re.search(r'<head[^>]*>',text[:3000],re.I) or re.search(r'<html[^>]*>',text[:3000],re.I) or re.match(r'\s*<!doctype[^>]*>',text,re.I)
    at = m.end() if m else 0
    return (text[:at]+HEAD+text[at:]).encode('utf-8')

_lock = threading.Condition()
server,port = None,0
token = secrets.token_urlsafe(18)        # new with every start of Maya: no link to a preview from yesterday opens anything
now = dict(n=0,on=False,kind='',title='',data=None,key='',raw=None,type='',creation='',version=0,sha='',commands=[],at=0.)
inputs = deque(maxlen=200)               # what chat played: (number, name, command, text)
_count = 0
watching = {}                            # {shape: when it asked last}
window_at = ''                           # the address of Maya's own window
score = None                             # playground takes the points of a game that is shown

def key():
    """The link for OBS stays the same, so Robin pastes it once."""
    path = store.HOME/'show.json'
    got = store.read(path,{}).get('key','')
    if not re.fullmatch(r'[\w-]{20,60}',got):
        got = secrets.token_urlsafe(20)
        store.write(path,dict(key=got))
    return got
def show(kind,title='',data=None,raw=None,type='',creation='',version=0,sha='',commands=()):
    """Puts something on the stream. Only playground calls it, after Robin's yes. raw: the bytes themselves, so nothing that changes later gets on the stream."""
    with _lock:
        inputs.clear()
        now.update(n=now['n']+1,on=True,kind=kind,title=store.words(title,70),data=data,raw=raw,type=type,key=secrets.token_urlsafe(18),creation=creation,version=version,sha=sha,commands=list(commands),at=time.time())
        _lock.notify_all()
def update(data):
    """New numbers in what is shown already."""
    with _lock:
        if now['on']:
            now.update(data=data,m=now.get('m',0)+1)
            _lock.notify_all()
def hide():
    """Empty at once."""
    with _lock:
        was = now['on']
        now.update(n=now['n']+1,on=False,kind='',title='',data=None,raw=None,type='',key='',creation='',version=0,sha='',commands=[])
        inputs.clear()
        _lock.notify_all()
        return was
def played(name,command,text):
    """A viewer plays. Words only, and only for the game that is shown."""
    global _count
    with _lock:
        if not now['on'] or command not in now['commands']:
            return False
        _count += 1
        inputs.append((_count,name[:40],command,text[:60]))
        _lock.notify_all()
        return True
def seen():
    """Is OBS or LIVE Studio really looking? {shape: seconds ago}."""
    return {k:round(time.monotonic()-t) for k,t in watching.items() if time.monotonic()-t<60}

class Page(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    timeout = 40
    def log_message(self,*args):
        pass
    def _send(self,body,kind='application/json',status=200,csp="default-src 'none'",more=()):
        self.send_response(status)
        for name,value in (('Content-Type',kind),('Content-Length',str(len(body))),('Cache-Control','no-store'),('X-Content-Type-Options','nosniff'),('Referrer-Policy','no-referrer'),('Content-Security-Policy',csp),('Permissions-Policy',NEVER),('Cross-Origin-Resource-Policy','cross-origin'),*more):
            self.send_header(name,value)
        self.end_headers()
        self.wfile.write(body)
    def _no(self,status=404):
        self.close_connection = True
        self._send(b'{}',status=status)
    def _host(self):
        """localhost is for what she built, the other two are for the picture around it."""
        name,_,p = self.headers.get('Host','').partition(':')
        return name if p==str(port) and name in ('localhost','127.0.0.1','localtest.me') else ''
    def _box(self,raw,kind):
        around = ' '.join(dict.fromkeys([window_at or "'none'",f'http://127.0.0.1:{port}',f'http://localtest.me:{port}']))
        if kind=='text/html':
            return self._send(boxed(raw),'text/html; charset=utf-8',csp=BOX.format(around))
        self._send(raw,kind,csp="default-src 'none'")
    def do_GET(self):
        host,(path,_,query) = self._host(),self.path.partition('?')
        part = path.strip('/').split('/')
        if not host:
            return self._no(403)
        try:
            if host=='localhost' and len(part)==4 and part[0]=='p' and secrets.compare_digest(part[1],token) and part[3].isdigit():
                c = store.card(part[2])
                return self._box(store.content(part[2],int(part[3])),'text/html' if store.FILE[c['kind']].endswith('html') else 'image/png')
            if host=='localhost' and len(part)==4 and part[0]=='small' and secrets.compare_digest(part[1],token) and part[3].isdigit():
                raw = store.picture(part[2],int(part[3]))
                return self._box(raw,'image/png') if raw else self._no()
            if len(part)>=2 and part[0]=='show' and secrets.compare_digest(part[1],key()):
                if len(part)==2 and host!='localhost':
                    me = f"http://{host}:{port}"
                    return self._send(PAGE.read_bytes(),'text/html; charset=utf-8',csp=f"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src {me}; img-src http://localhost:{port}; frame-src http://localhost:{port}; base-uri 'none'; form-action 'none'; frame-ancestors 'self' {window_at}")
                if len(part)==3 and part[2]=='now' and host!='localhost':
                    return self._now(dict(p.partition('=')[::2] for p in query.split('&')))
                if len(part)==4 and part[2]=='file' and host=='localhost':
                    with _lock:
                        raw,kind = (now['raw'],now['type']) if now['on'] and now['key'] and secrets.compare_digest(part[3],now['key']) else (None,'')
                    return self._box(raw,kind) if raw else self._no()
        except (KeyError,OSError,ValueError):
            pass
        self._no()
    def _now(self,q):
        number = lambda k:int(q.get(k,'')) if q.get(k,'').isdigit() and len(q[k])<12 else -1
        n,m,i = number('n'),number('m'),number('i')
        shape = 'tall' if q.get('shape')=='tall' else 'look' if q.get('shape')=='look' else 'wide'
        until = time.monotonic()+20
        with _lock:
            while True:
                watching[shape] = time.monotonic()
                new = [r for r in inputs if r[0]>i]
                if n!=now['n'] or m!=now.get('m',0) or new and i>=0 or time.monotonic()>=until or not server:
                    break
                _lock.wait(min(5,until-time.monotonic()))
            out = dict(n=now['n'],m=now.get('m',0),i=_count,on=now['on'],kind=now['kind'],title=now['title'],data=now['data'],file=f'http://localhost:{port}/show/{key()}/file/{now["key"]}' if now['raw'] else '',chat=[r[1:] for r in new] if i>=0 and n==now['n'] else [])
        self._send(json.dumps(out,ensure_ascii=False).encode('utf-8'))
    def do_POST(self):
        size = self.headers.get('Content-Length','')
        size = int(size) if size.isdigit() and len(size)<5 else 0
        body = self.rfile.read(size) if 0<size<=2000 else b''
        host = self._host()
        part = self.path.strip('/').split('/')
        if host not in ('127.0.0.1','localtest.me') or self.headers.get('Origin')!=f'http://{host}:{port}' or self.headers.get('X-Maya')!='1' or len(part)!=3 or part[0]!='show' or part[2]!='told' or not secrets.compare_digest(part[1],key()):
            return self._no(403)
        try:
            got = json.loads(body)
            if score and isinstance(got,dict) and got.get('n')==now['n']:
                score(got)
        except Exception:
            pass
        self._send(b'{}')

class _Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False
    def handle_error(self,*a):           # a browser that hangs up is no fault
        pass
def open_(window=''):
    """Starts it once. The port, or 0."""
    global server,port,window_at
    window_at = window or window_at
    if server:
        return port
    for n in range(FIRST,FIRST+TRIES):
        try:
            server = _Server(('127.0.0.1',n),Page)
        except OSError:
            continue
        port = n
        threading.Thread(target=server.serve_forever,daemon=True,name='playground pages').start()
        return port
    return 0
def close():
    global server,port
    old,server = server,None
    if old:
        hide()
        old.shutdown()
        old.server_close()
        port = 0
def preview(id,n):
    return f'http://localhost:{open_()}/p/{token}/{id}/{n}'
def small(id,n):
    return f'http://localhost:{open_()}/small/{token}/{id}/{n}'
def links():
    p = open_()
    return dict(wide=f'http://127.0.0.1:{p}/show/{key()}',tall=f'http://127.0.0.1:{p}/show/{key()}?shape=tall',studio=f'http://localtest.me:{p}/show/{key()}?shape=tall#tiktok.studio',look=f'http://127.0.0.1:{p}/show/{key()}?shape=look') if p else {}
