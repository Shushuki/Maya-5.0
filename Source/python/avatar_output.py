"""Private controls and an on-demand, local, single-viewer playback bridge."""
import asyncio
import os
from pathlib import Path
import secrets
import re
import subprocess
import time
import webbrowser
from collections import deque

from aiohttp import web
import sections
import signals

ROOT = Path(__file__).resolve().parents[1]/'avatar'
SIZES = {'portrait':[720,1280], 'landscape':[1280,720], 'compact':[540,960]}
KEYS = {'green':'#00ff00','blue':'#0000ff','magenta':'#ff00ff','night':'#101325'}
FACES = ('happy','laughing','smug','shocked','angry','blush','thinking','sad')
MOVES = ('nod','shake','bounce','tilt','gasp','zoom_in')
OWNER = 'maya avatar'


LINE_FACES = dict(smile='happy',amused='laughing',sarcastic='smug',
                  surprised='shocked',annoyed='angry',curious='thinking',empathetic='sad')


def mood_face(name):
    from Brain.mood import FACES as lasting
    face = lasting.get(name,LINE_FACES.get(name,name))
    return face if face in FACES else ''


class Pose:
    def __init__(self):
        self.mood = self.face = self.move = ''
        self.until = self.end = self.n = 0
        self.mute = self.emergency = False
        self.levels = deque(maxlen=20)

    def event(self, row):
        if row['n'] <= self.n:
            return
        self.n = row['n']
        kind, d = row['name'], row['data']
        name = d.get('name','')
        if kind == 'emergency' or kind == 'mute' and d.get('on'):
            if kind == 'emergency':
                self.emergency = True
            else:
                self.mute = True
            self.mood = self.face = self.move = ''
            self.levels.clear()
        elif kind == 'speech.start' and d.get('public') and self.emergency:
            self.emergency = False
        elif kind == 'mute':
            self.mute = self.emergency = False
        elif kind == 'speech.end':
            self.levels.clear()
        elif kind == 'mood':
            self.mood = mood_face(name)
        elif kind == 'face' and name in FACES:
            self.face, self.until = name, row['at']+min(10,float(d.get('seconds') or 2))
        elif kind == 'gesture' and name in MOVES:
            self.move, self.end = name, row['at']+min(5,float(d.get('seconds') or .8))

    def frame(self, now, delay):
        resting = self.mute or self.emergency
        speech = None if resting else signals.speech()
        if not speech or not speech['public']:
            self.levels.clear()
        else:
            self.levels.append((now,speech['line'],speech['level']))
        amount = next((v for t,line,v in reversed(self.levels)
                       if t<=now-delay/1000 and line==speech['line']),0)
        return dict(mouth=max(0,min(1,amount)),rest=resting,
                    face='' if resting else self.face if now<self.until else self.mood,
                    move=self.move if not self.mute and now<self.end else '')


def launch(url):
    from config import DATA
    for var in ('ProgramFiles(x86)','ProgramFiles','LOCALAPPDATA'):
        if not os.getenv(var):
            continue
        edge = Path(os.environ[var])/'Microsoft/Edge/Application/msedge.exe'
        if edge.is_file():
            subprocess.Popen([str(edge),'--user-data-dir='+str(DATA/'avatar-edge'),
                              '--no-first-run','--disable-backgrounding-occluded-windows',
                              '--disable-renderer-backgrounding','--disable-background-timer-throttling',
                              '--app='+url])
            return
    webbrowser.open(url)


OBS_PORT = 21326


def obs_key(folder):
    state = folder.parent/'state'
    state.mkdir(parents=True,exist_ok=True)
    path = state/'avatar-obs.key'
    try:
        key = path.read_text('ascii').strip()
    except FileNotFoundError:
        key = secrets.token_urlsafe(32)
        with path.open('x',encoding='ascii') as file:
            file.write(key)
    if not re.fullmatch(r'[A-Za-z0-9_-]{43}',key):
        raise ValueError('Invalid local key')
    return key


def copy_link(url):
    # No URL in command arguments, page data or logs.
    exe = Path(os.environ['SystemRoot'])/'System32'/'clip.exe'
    subprocess.run([str(exe)],input=url.encode('ascii'),timeout=3,check=True)


class Output:
    def __init__(self):
        self.runner = self.socket = None
        self.lock = asyncio.Lock()
        self.size, self.key, self.delay = 'portrait','green',0
        self.status = 'VTube Studio is the default.'
        self.kind = 'png'
        self.obs_url = None
        self.frames = deque(maxlen=90)

    def page(self):
        frames = list(self.frames)
        rate = (len(frames)-1)/(frames[-1]-frames[0]) if len(frames)>1 and frames[-1]>frames[0] else 0
        return dict(sub='Public output only · no microphone, chat or private text',cards=[
            dict(title='Maya Avatar Output',text=self.status,
                 facts=[['Draw acknowledgements',f'{rate:.1f} per second']],rows=[
                dict(title=label,control=dict(kind='choice',act=name,value=getattr(self,name),
                     choices=[[v,v.title()] for v in choices]))
                for label,name,choices in [('Renderer','kind',('png','live2d')),
                    ('Canvas','size',SIZES),('Background','key',KEYS)] ]+[
                dict(title='Mouth delay',control=dict(kind='slider',act='delay',value=self.delay,
                    low=0,high=250,step=10,unit='ms'))],
                buttons=[dict(text='Open window',act='open',main=True),
                         dict(text='Start OBS source',act='obs'),
                         dict(text='Copy private OBS URL',act='copy',off=not self.obs_url),
                         dict(text='Return to VTube Studio',act='stop')]),
            dict(title='Local assets',text='Use your own closed.png and open.png under Data/avatar, or configure Live2D as described in Source/avatar/README.md. Stop output before changing renderer or canvas.')])

    async def act(self, name, value):
        async with self.lock:
            if name == 'stop':
                await self.stop()
            elif name == 'copy' and self.obs_url:
                try:
                    await asyncio.to_thread(copy_link,self.obs_url)
                except (KeyError,OSError,subprocess.SubprocessError):
                    return 'Could not copy the OBS address.'
                return 'Private URL copied. Paste only into your local OBS browser source.'
            elif name in ('open','obs'):
                if self.runner:
                    return 'Stop the current output before reopening.'
                from config import DATA
                try:
                    url = await self.start(DATA/'avatar',obs=name=='obs')
                    if name=='open':
                        await asyncio.to_thread(launch,url)
                except Exception:
                    await self.stop()
                    self.status = 'Could not open output. Check assets, browser and port availability.'
            elif name == 'delay' and type(value) in (int,float) and 0<=value<=250:
                self.delay = int(value)
            elif isinstance(value,str) and value in {'size':SIZES,'kind':('png','live2d'),'key':KEYS}.get(name,()):
                if self.runner and name!='key':
                    return 'Stop output first.'
                setattr(self,name,value)
            else:
                return 'Invalid output setting.'
            sections.refresh()
            return self.status

    async def start(self, folder, obs=False):
        self.folder = folder.resolve()
        required = ['closed.png','open.png'] if self.kind=='png' else [
            'model/model.model3.json','runtime/pixi.min.js','runtime/live2dcubismcore.min.js',
            'runtime/cubism4.min.js']
        if not all((self.folder/p).is_file() for p in required):
            raise FileNotFoundError()
        app = web.Application()
        key = await asyncio.to_thread(obs_key,self.folder) if obs else secrets.token_urlsafe(24)
        prefix = '/'+key+'/'
        if obs:
            async def source(request):
                if request.host != self.host:
                    raise web.HTTPForbidden()
                raise web.HTTPFound(location='./?'+self.kind+'&'+self.size,headers={'Cache-Control':'no-store'})
            app.router.add_get(prefix+'source',source)
        app.router.add_get(prefix+'pose',self.connect)
        app.router.add_get(prefix+'{path:.*}',self.asset)
        self.runner = web.AppRunner(app,access_log=None,shutdown_timeout=1)
        await self.runner.setup()
        site = web.TCPSite(self.runner,'127.0.0.1',OBS_PORT if obs else 0)
        await site.start()
        self.host = '127.0.0.1:'+str(self.runner.addresses[0][1])
        self.status = 'Waiting for the first frame. VTube Studio keeps control until then.'
        if obs:
            self.obs_url = 'http://'+self.host+prefix+'source'
            self.status = 'OBS source ready. Copy its URL and refresh your browser source.'
            return self.obs_url
        return 'http://'+self.host+prefix+'?'+self.kind+'&'+self.size

    async def asset(self, request):
        if request.host!=self.host:
            raise web.HTTPForbidden()
        name = request.match_info['path'] or 'index.html'
        if name in ('index.html','render.js'):
            path = ROOT/name
        elif name in ('open.png','closed.png','expressions.json','runtime/pixi.min.js',
                      'runtime/live2dcubismcore.min.js','runtime/cubism4.min.js') or (
                name.startswith('model/') and Path(name).suffix.lower() in ('.png','.json','.moc3')):
            path = (self.folder/name).resolve()
            if not path.is_relative_to(self.folder):
                raise web.HTTPForbidden()
        else:
            raise web.HTTPNotFound()
        if not path.is_file():
            raise web.HTTPNotFound()
        return web.FileResponse(path,headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer',
            'Content-Security-Policy':"default-src 'none'; script-src 'self' 'unsafe-eval'; img-src 'self' data: blob:; style-src 'unsafe-inline'; connect-src 'self' ws://"+self.host+"; frame-ancestors 'none'"})

    async def connect(self, request):
        if request.host!=self.host or request.headers.get('Origin')!='http://'+self.host or self.socket is not None:
            raise web.HTTPForbidden()
        sock = self.socket = web.WebSocketResponse(max_msg_size=16)
        ear = None
        try:
            await sock.prepare(request)
            pose, loop = Pose(), asyncio.get_running_loop()
            ear = signals.listen(lambda row:loop.call_soon_threadsafe(pose.event,row),
                ('mute','emergency','face','gesture','mood','speech.start','speech.end'))
            state = signals.state()
            pose.n = state['n']
            pose.mute = bool((state.get('mute') or {}).get('on'))
            mood = (state.get('mood') or {}).get('name')
            pose.mood = mood_face(mood)
            while not sock.closed:
                start = time.monotonic()
                await asyncio.wait_for(sock.send_json(dict(pose.frame(start,self.delay),key=KEYS[self.key])),1)
                if await sock.receive_str(timeout=2)!='drawn':
                    break
                self.frames.append(time.monotonic())
                if signals.renderer != OWNER:
                    signals.claim(OWNER)
                    signals.face(True,'Drawing')
                    self.status = 'Drawing · '+self.kind
                    sections.refresh()
                fps = 20 if signals.resources.get('pressure') else {'gaming':24,'heavy':20}.get(signals.mode['name'],30)
                await asyncio.sleep(max(0,1/fps-(time.monotonic()-start)))
        except (TimeoutError,ConnectionError,TypeError,RuntimeError):
            pass
        finally:
            if ear:
                ear.close()
            self.release()
            self.socket = None
            await sock.close()
        return sock

    def release(self):
        if signals.renderer==OWNER:
            signals.face(False,'Output stopped')
            signals.claim()
        self.frames.clear()
        self.status = 'VTube Studio selected. Refresh OBS or reopen the window to reconnect.'
        sections.refresh()

    async def stop(self):
        self.obs_url = None
        self.release()
        if self.socket is not None:
            await self.socket.close()
        if self.runner:
            await self.runner.cleanup()
        self.runner = None
        self.status = 'VTube Studio selected.'


output = Output()
