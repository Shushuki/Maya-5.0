from pathlib import Path
"""Jarvis on the user's own phone, inside the home network only.

The phone is a second window on the same Jarvis: same conversation, memory and tasks. Everything is encrypted, a phone must be paired
once with a code from the PC, and it can be removed again. What acts on the PC itself, or looks at it, only works at the PC."""
import asyncio
import base64
import contextlib
import hashlib
import hmac
import io
import ipaddress
import json
import os
import queue
import secrets
import socket
import ssl
import sys
import tempfile
import threading
import time
import wave
from urllib.parse import unquote
from aiohttp import web
import places
import activity
import journal
import registry
from config import VOICE,env,DATA,INTERFACE

PORT = int(env('PHONE_PORT','8767'))
FILE = DATA/'.phone.dpapi'
LETTERS = 'ABCDEFGHJKMNPQRSTUVWXYZ23456789'      # nothing that looks alike
DAYS = 90
runner = None           # the open door, or None
place = ''              # address:port the phone uses
lines = set()           # connected phones
clips = {}              # spoken sentences that wait to be fetched
pairing = None          # dict(code, until, tries)
get_session = None      # set by main.py
_store = None
SHOWN = {'user','start','token','state','bot','task','log','approval','ask','reminder','clip','hush','partial','look'}

# ---- what is kept ----

def store():
    global _store
    if _store is None:
        _store = dict(cert='',key='',mark='',address='',until=0,phones=[])
        with contextlib.suppress(OSError,ValueError):
            _store.update(json.loads(journal.protect(FILE.read_bytes(),False)))
    return _store

def save():
    FILE.write_bytes(journal.protect(json.dumps(store()).encode(),True))

def address():
    """This PC in the home network. Nothing is sent: a connection without data only asks Windows for the way out."""
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
        try:
            s.connect(('192.0.2.1',9))
            found = s.getsockname()[0]
        except OSError:
            return ''
    ip = ipaddress.ip_address(found)
    return found if ip.is_private and not ip.is_loopback and not ip.is_link_local else ''

def neighbour(remote):
    """Only devices in the same home network."""
    try:
        a,b = ipaddress.ip_address(remote),ipaddress.ip_address(place.rsplit(':',1)[0])
    except ValueError:
        return False
    return a.version==4 and a.is_private and a in ipaddress.ip_network(f'{b}/22',strict=False) or a==b

# ---- pairing ----

def pair_code():
    global pairing
    code = ''.join(secrets.choice(LETTERS) for _ in range(8))
    pairing = dict(code=code,until=time.time()+300,tries=0)
    return code

def _hash(token): return hashlib.sha256(token.encode()).hexdigest()

def known(request):
    token = request.cookies.get('jarvis_phone','')
    if not token:
        return None
    mark,now = _hash(token),time.time()
    return next((p for p in store()['phones'] if hmac.compare_digest(p['mark'],mark) and now-p['seen']<DAYS*86400),None)

def picture(text):
    """The code as a square for the phone's camera."""
    import cv2
    code = cv2.QRCodeEncoder_create().encode(text)
    code = cv2.copyMakeBorder(code,3,3,3,3,cv2.BORDER_CONSTANT,value=255)
    code = cv2.resize(code,None,fx=7,fy=7,interpolation=cv2.INTER_NEAREST)
    return base64.b64encode(cv2.imencode('.png',code)[1].tobytes()).decode()

def status(fresh=False):
    """For the Phone panel on the PC."""
    data = dict(on=runner is not None,address='https://'+place if runner else '',setup=FILE.exists(),
        phones=[dict(id=p['id'],name=p['name'],seen=p['seen']) for p in store()['phones']],online=len(lines),mark=store()['mark'][:16])
    if fresh and runner:
        code = pair_code()
        data['code'] = code[:4]+' '+code[4:]
        with contextlib.suppress(Exception):
            data['picture'] = picture(f'https://{place}/#{code}')
    return data

def remove(key):
    store()['phones'] = [p for p in store()['phones'] if p['id']!=key]
    save()
    for line in [x for x in lines if x.phone==key]:
        line.close()
    activity.event('phone','removed')

# ---- messages to the phone ----

class Line:
    def __init__(self,phone):
        self.phone,self.queue = phone,asyncio.Queue(400)
    def put(self,kind,data):
        with contextlib.suppress(asyncio.QueueFull):
            self.queue.put_nowait((kind,data))
    def close(self):
        lines.discard(self)
        with contextlib.suppress(asyncio.QueueFull):
            self.queue.put_nowait(None)

def mirror(kind,data,where):
    """Called for everything the PC page gets. The phone shows the same conversation, but only its own approvals and pictures."""
    if not lines or (kind != 'clip' and kind not in SHOWN) or kind in ('approval','look','partial') and where!='phone' and data:
        return
    for line in list(lines):
        line.put(kind,data)

# ---- voice ----

class Mouth:
    """Turns sentences into sound files the phone fetches. The same voices and the same choice about private answers as on the PC."""
    def __init__(self):
        self.jobs,self.epoch,self.loop = queue.Queue(),0,None
        self.models = {}
        threading.Thread(target=self.work,daemon=True).start()
    def say(self,voice,text,private,lang='en'):
        if text.strip():
            if self.loop is None:
                try:
                    self.loop = asyncio.get_running_loop()
                except RuntimeError:
                    pass
            self.jobs.put((self.epoch,voice,text.strip(),private,lang))
    def hush(self):
        self.epoch += 1
        clips.clear()
    def sound(self,epoch,voice,text,private,lang):
        try:
            import importlib.util as _ilu_m, sys as _sys_m, numpy as _np_m
            _py_dir = str(Path(__file__).resolve().parent)
            if _py_dir not in _sys_m.path:
                _sys_m.path.insert(0, _py_dir)
            _kv_path = Path(__file__).resolve().parent.parent / "plugins" / "kokoro_voice.py"
            _kv_mtime = _kv_path.stat().st_mtime
            _kv_m = _sys_m.modules.get("_maya_kv_direct")
            if _kv_m is None or getattr(_kv_m, "_KV_MTIME", 0) != _kv_mtime:
                _sp_m = _ilu_m.spec_from_file_location("_maya_kv_direct", str(_kv_path))
                _kv_m = _ilu_m.module_from_spec(_sp_m)
                _kv_m._KV_MTIME = _kv_mtime
                _sys_m.modules["_maya_kv_direct"] = _kv_m
                _sp_m.loader.exec_module(_kv_m)
            _ready = _kv_m.sound(text)           # from memory, nothing is written to disk
            if _ready:
                _w, _sr = _ready
                _pcm16 = (_np_m.clip(_w, -1.0, 1.0) * 32767.0).astype(_np_m.int16).tobytes()
                return _pcm16, int(_sr)
        except Exception:
            import traceback as _tb_p
            (places.LOGS/'phone_tts_err.log').write_text(_tb_p.format_exc(), encoding="utf-8")
        import ms_tts
        pcm = bytearray()
        def write(raw):
            pcm.extend(raw)
            return epoch==self.epoch and len(pcm)<24000*2*180
        if voice.service=='microsoft' and voice.key and voice.fish and (voice.private or not private):
            with contextlib.suppress(Exception):
                ms_tts.play(voice.key,text,lang,write,lambda:epoch!=self.epoch)
            if pcm:
                return bytes(pcm),ms_tts.RATE
        if lang!='en':
            return None
        import qwen_tts
        if qwen_tts.ready(lang):
            with contextlib.suppress(qwen_tts.QwenError):
                qwen_tts.play(text,lang,write,lambda:epoch!=self.epoch)
            if pcm:
                return bytes(pcm),qwen_tts.rate
        else:
            qwen_tts.look_later()
        if VOICE not in self.models:
            from piper import PiperVoice
            self.models[VOICE] = PiperVoice.load(str(VOICE))
        model = self.models[VOICE]
        for chunk in model.synthesize(text):
            if not write(chunk.audio_int16_bytes):
                break
        return bytes(pcm),model.config.sample_rate
    def work(self):
        while True:
            epoch,voice,text,private,lang = self.jobs.get()
            if epoch!=self.epoch:
                continue
            try:
                made = self.sound(epoch,voice,text,private,lang)
            except Exception as exc:
                activity.event('phone','voice failed / '+type(exc).__name__)
                continue
            if not made or epoch!=self.epoch:
                continue
            out = io.BytesIO()
            with wave.open(out,'wb') as w:
                w.setnchannels(1);w.setsampwidth(2);w.setframerate(made[1]);w.writeframes(made[0])
            key = secrets.token_hex(12)
            clips[key] = out.getvalue()
            for old in list(clips)[:-20]:
                clips.pop(old,None)
            with contextlib.suppress(RuntimeError):
                self.loop.call_soon_threadsafe(mirror,'clip',key,'phone')
mouth = Mouth()

_ears = threading.Lock()
def listen(raw,most=40):
    """What was said in a recording from the phone. The sound is never saved."""
    import hearing
    from faster_whisper.audio import decode_audio
    with _ears:
        if hearing.current is None:
            hearing.current = hearing.load()[1]
        samples = decode_audio(io.BytesIO(raw),sampling_rate=16000)
        if len(samples)<800:
            return ''
        return hearing.command(hearing.transcribe(hearing.current,samples[:16000*most]))

# ---- the door ----

def guard(need=True,change=False):
    """Every request passes here: right network, right address, right page, and a paired phone."""
    def wrap(fn):
        async def run(request):
            if not neighbour(request.remote or '') or request.host!=place:
                raise web.HTTPForbidden()
            if change and (request.headers.get('Origin')!='https://'+place or request.headers.get('X-Jarvis')!='1'):
                raise web.HTTPForbidden()
            if need:
                request['phone'] = known(request)
                if not request['phone']:
                    raise web.HTTPUnauthorized()
            return await fn(request)
        return run
    return wrap

HEADERS = {'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer','Permissions-Policy':'microphone=(self), camera=(self)',
    'Content-Security-Policy':"default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob: data:; frame-ancestors 'none'; object-src 'none'; form-action 'none'; base-uri 'none'"}
@guard(need=False)
async def page(request):
    name = request.path[1:] or 'index.html'
    if name not in ('index.html','phone.js','phone.css'):
        raise web.HTTPNotFound()
    return web.FileResponse(INTERFACE/'phone'/name,headers=HEADERS)

@guard(need=False,change=True)
async def pair(request):
    global pairing
    data = await request.json()
    given = ''.join(str(data.get('code','')).upper().split())[:20]
    if not pairing or time.time()>pairing['until']:
        return web.json_response(dict(error='Make a new code on the PC: Phone, then Pair a phone.'),status=403)
    pairing['tries'] += 1
    if pairing['tries']>5 or not hmac.compare_digest(given.encode(),pairing['code'].encode()):
        activity.event('phone','wrong code')
        if pairing['tries']>=5:
            pairing = None
        return web.json_response(dict(error='That code is not right.'),status=403)
    pairing = None                  # one code, one phone
    token = secrets.token_urlsafe(32)
    name = 'iPhone' if 'iPhone' in request.headers.get('User-Agent','') else 'Android phone' if 'Android' in request.headers.get('User-Agent','') else 'Phone'
    store()['phones'] = store()['phones'][-4:]+[dict(id=secrets.token_hex(6),name=name,mark=_hash(token),seen=time.time())]
    save()
    activity.event('phone','paired')
    answer = web.json_response(dict(ok=True))
    answer.set_cookie('jarvis_phone',token,max_age=DAYS*86400,httponly=True,secure=True,samesite='Strict',path='/')
    return answer

@guard()
async def events(request):
    if len(lines)>=4:
        raise web.HTTPTooManyRequests()
    request['phone']['seen'] = time.time()
    save()
    answer = web.StreamResponse(headers={'Content-Type':'text/event-stream','Cache-Control':'no-store','X-Accel-Buffering':'no'})
    await answer.prepare(request)
    line = Line(request['phone']['id'])
    lines.add(line)
    activity.event('phone','connected')
    try:
        session = await get_session()
        for kind,data in session.recap():
            line.put(kind,data)
        while True:
            try:
                item = await asyncio.wait_for(line.queue.get(),20)
            except asyncio.TimeoutError:
                await answer.write(b': still here\n\n')
                continue
            if item is None:
                break
            await answer.write(('data: '+json.dumps(dict(kind=item[0],data=item[1]))+'\n\n').encode())
    except (ConnectionError,asyncio.CancelledError):
        pass
    finally:
        lines.discard(line)
    return answer

@guard(change=True)
async def say(request):
    data = await request.json()
    text = str(data.get('text','')).strip()[:4000]
    if text:
        await (await get_session()).from_phone(text)
    return web.json_response(dict(ok=True))

@guard(change=True)
async def audio(request):
    raw = await request.read()
    if not 500<len(raw)<6_000_000:
        return web.json_response(dict(text=''))
    begun = time.perf_counter()
    try:
        text = await asyncio.to_thread(listen,raw)
    except Exception as exc:
        activity.event('phone','hearing failed / '+type(exc).__name__)
        return web.json_response(dict(error='I could not read that recording.'),status=400)
    activity.event('phone',f'heard in {time.perf_counter()-begun:.1f}s'+('' if text else ' / nothing'))
    if text:
        await (await get_session()).from_phone(text)
    return web.json_response(dict(text=text))

def opened(raw):
    """A photo from the phone, the right way up and not larger than needed."""
    from PIL import Image,ImageOps
    import eyes
    image = Image.open(io.BytesIO(raw))
    if image.width*image.height>60_000_000:
        raise ValueError('too large')
    image = ImageOps.exif_transpose(image).convert('RGB')
    image.thumbnail((2400,2400))
    return eyes.Shot(image,source='camera')

@guard(change=True)
async def photo(request):
    raw = await request.read()
    question = unquote(request.headers.get('X-Question',''))[:300].strip() or 'What is this?'
    try:
        shot = await asyncio.to_thread(opened,raw)
    except Exception:
        return web.json_response(dict(error='I could not read that picture.'),status=400)
    await (await get_session()).from_phone(question,shot)
    return web.json_response(dict(ok=True))

@guard(change=True)
async def act(request):
    data = await request.json()
    session = await get_session()
    if data.get('kind')=='stop':
        mouth.hush()
        await session.interrupt('Stop on the phone')
    elif data.get('kind')=='decision' and session.where=='phone':
        session.gate.resolve(data.get('id'),data.get('allow') is True)
    elif data.get('kind')=='taskStop':
        await session.receive('taskStop',None)
    return web.json_response(dict(ok=True))

@guard()
async def clip(request):
    sound = clips.pop(request.match_info['id'],None)
    if not sound:
        raise web.HTTPNotFound()
    return web.Response(body=sound,content_type='audio/wav',headers={'Cache-Control':'no-store'})

async def open_door():
    """Start answering phones. Returns what went wrong, or ''."""
    global runner,place
    if runner:
        return ''
    here = address()
    if not here:
        return 'This PC is not connected to a home network.'
    s = store()
    if s['address']!=here or time.time()>s['until']-30*86400:
        import phone_cert
        cert,key,mark = await asyncio.to_thread(phone_cert.make,here)
        s.update(cert=cert,key=key,mark=mark,address=here,until=time.time()+800*86400)
        save()
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    # Python reads keys only from a file. It exists for a moment and is then removed.
    folder = tempfile.mkdtemp(prefix='jarvis-')
    try:
        path = os.path.join(folder,'k')
        with open(path,'w') as f:
            f.write(s['cert']+s['key'])
        context.load_cert_chain(path)
    finally:
        with contextlib.suppress(OSError):
            os.remove(path)
            os.rmdir(folder)
    app = web.Application(client_max_size=12*1024*1024)
    for route,fn in (('/events',events),('/clip/{id}',clip)):
        app.router.add_get(route,fn)
    for route,fn in (('/pair',pair),('/say',say),('/audio',audio),('/photo',photo),('/act',act)):
        app.router.add_post(route,fn)
    app.router.add_get('/{asset:.*}',page)
    made = web.AppRunner(app,access_log=None)
    await made.setup()
    place = f'{here}:{PORT}'
    try:
        await web.TCPSite(made,here,PORT,ssl_context=context).start()
    except OSError as exc:
        await made.cleanup()
        return f'Port {PORT} is not free ({exc.errno}).'
    mouth.loop = asyncio.get_running_loop()
    runner = made
    activity.event('phone','door open')
    return ''

async def close_door():
    global runner,pairing
    if runner:
        for line in list(lines):
            line.close()
        old,runner,pairing = runner,None,None
        await old.cleanup()
        activity.event('phone','door closed')

# ---- Phone-Setup.cmd ----

def setup():
    here = address()
    if not here:
        print('This PC is not connected to a home network. Connect it to your router and try again.')
        return 1
    if not FILE.exists():
        print('Making a certificate for this PC. This takes a few seconds.')
        import phone_cert
        cert,key,mark = phone_cert.make(here)
        store().update(cert=cert,key=key,mark=mark,address=here,until=time.time()+800*86400)
        save()
    activity.save('phone',True)
    print('\nReady. This PC is',here,'in your home network.')
    print('1. Close and start Maya again.\n2. Click Phone at the top of her page, then Pair a phone.\n3. Scan the square with your phone. The phone must use the same Wi-Fi.')
    print('\nYour phone warns once that it does not know the certificate. That is right: Maya made it herself, on this PC.')
    return 0

if __name__=='__main__':
    raise SystemExit(setup())
