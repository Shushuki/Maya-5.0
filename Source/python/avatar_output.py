"""Private controls and an on-demand, local, playback bridge."""
import asyncio
import os
import json
from pathlib import Path
import secrets
import re
import subprocess
import sys
import time
import webbrowser
from collections import deque

from aiohttp import web
from avatar_director import Director
import avatar_import
import avatar_lips
import sections
import signals

ROOT = Path(__file__).resolve().parents[1]/'avatar'
SIZES = {'portrait':[720,1280], 'landscape':[1280,720], 'compact':[540,960]}
KEYS = {'transparent':'transparent','green':'#00ff00','blue':'#0000ff','magenta':'#ff00ff','night':'#101325'}
FACES = ('happy','laughing','smug','shocked','angry','blush','thinking','sad')
MOVES = ('nod','shake','bounce','tilt','gasp','zoom_in')
OWNER = 'maya avatar'
RENDERERS = {'openllm':'Open-LLM-VTuber','png':'PNG','live2d':'Pixi Live2D'}
DRAWING = set()  # Only successfully acknowledged outputs hold a claim.



LINE_FACES = dict(embarrassed='blush',disappointed='sad',excited='happy',confused='thinking',smile='happy',amused='laughing',sarcastic='smug',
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
        self.lips = avatar_lips.Envelope()
        self.public_start=None
        self.director = Director()
        self.levels = deque(maxlen=20)

    def event(self, row):
        if row['n'] <= self.n:
            return
        self.n = row['n']
        kind, d = row['name'], row['data']
        name = d.get('name','')
        self.director.event(kind,d,row.get('at',time.monotonic()))
        if kind=='speech.start' and d.get('public'):
            self.public_start=row.get('at')
        elif kind in ('speech.end','mute','emergency'):
            self.public_start=None
        if kind == 'emergency' or kind == 'mute' and d.get('on'):
            if kind == 'emergency':
                self.emergency = True
            else:
                self.mute = True
            self.mood = self.face = self.move = ''
            self.levels.clear()
            self.lips.reset()
        elif kind == 'speech.start' and d.get('public') and self.emergency:
            self.emergency = False
        elif kind == 'mute':
            self.mute = self.emergency = False
        elif kind == 'speech.end':
            self.levels.clear()
            self.lips.reset()
        elif kind == 'mood':
            self.mood = mood_face(name)
        elif kind == 'face' and name in FACES:
            self.face, self.until = name, row['at']+min(10,float(d.get('seconds') or 2))
        elif kind == 'gesture' and name in MOVES:
            self.move, self.end = name, row['at']+min(5,float(d.get('seconds') or .8))

    def frame(self, now, delay, settings=None):
        playback=avatar_lips.speech_gate.now
        resting = self.mute or self.emergency
        speech = None if resting else signals.speech()
        if not speech or not speech['public']:
            self.levels.clear()
            self.lips.reset()
        else:
            self.levels.append((now,speech['line'],avatar_lips.level(speech,playback)))
        amount = next((v for t,line,v in reversed(self.levels)
                       if t<=now-delay/1000 and line==speech['line']),None)
        if amount is not None:
            amount=self.lips.sample(speech['line'],amount,now,settings or avatar_lips.defaults())
        else:
            amount=0
        cues=dict(face='',move='') if resting else self.director.frame(
            now,self.face if now<self.until else '',self.move if now<self.end else '')
        if not resting and not cues['face']:
            cues['face']=self.mood
        return dict(mouth=max(0,min(1,amount)),rest=resting,**cues)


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


FRAMING = {f'{layout}_{field}':limits for layout in ('portrait','landscape')
           for field,limits in [('zoom',(50,400,100)),('height',(-300,300,0))]}


def framing_file():
    from config import DATA
    return DATA/'state'/'avatar-framing.json'


def valid(key,value):
    low,high,_ = FRAMING[key]
    return type(value) in (int,float) and low <= value <= high


def read_framing():
    try:
        data = json.loads(framing_file().read_text('utf8'))
    except (OSError,ValueError):
        data = {}
    return {k:int(data[k]) if isinstance(data,dict) and valid(k,data.get(k)) else default
            for k,(_,_,default) in FRAMING.items()}


def save_framing(data):
    path = framing_file()
    path.parent.mkdir(parents=True,exist_ok=True)
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(data),'utf8')
    temp.replace(path)


class Output:
    def __init__(self):
        self.runner = self.socket = self.secondary = None
        self.lock = asyncio.Lock()
        self.size, self.key, self.delay = 'portrait','green',0
        self.status = 'VTube Studio is the default.'
        self.kind = 'png'
        self.obs_url = None
        self.settings = avatar_lips.defaults()
        self.wizard = avatar_import.Wizard()
        self.preview = None
        self.tests = []
        self.support = {}
        self.frames = deque(maxlen=90)
        self.framing = read_framing()
        self.layout = 'portrait'

    def page(self):
        frames = list(self.frames)
        rate = (len(frames)-1)/(frames[-1]-frames[0]) if len(frames)>1 and frames[-1]>frames[0] else 0
        return dict(sub='Public output only · no microphone, chat or private text',cards=[
            dict(title='Maya Avatar Output',text=self.status,
                 facts=[['Draw acknowledgements',f'{rate:.1f} per second']],rows=[
                dict(title=label,control=dict(kind='choice',act=name,value=getattr(self,name),
                     choices=[[v,RENDERERS.get(v,v.title())] for v in choices]))
                for label,name,choices in [('Renderer','kind',RENDERERS),
                    ('Canvas','size',SIZES),('Background','key',KEYS)] ]+[
                dict(title='Mouth delay',control=dict(kind='slider',act='delay',value=self.delay,
                    low=0,high=250,step=10,unit='ms'))],
                buttons=[dict(text='Open window',act='open',main=True),
                         dict(text='Start OBS source',act='obs'),
                         dict(text='TikTok + Twitch',act='both'),
                         dict(text='Copy private OBS URL',act='copy',off=not self.link()),
                         dict(text='Return to VTube Studio',act='stop')]),
            dict(title='Framing',text='Saved on this PC. Compact uses portrait. Positive height moves Maya up.',
                 rows=[dict(title=k.replace('_',' ').title(),control=dict(
                     kind='slider',act=k,value=self.framing[k],low=low,high=high,step=1,unit='%'))
                       for k,(low,high,_) in FRAMING.items()],
                 buttons=[dict(text='Reset framing',act='reset_frame')]),
            dict(title='Open-LLM-VTuber',text='Run Setup Maya Avatar.cmd with Maya closed. Select the renderer above. Dual mode opens a portrait window and a separate landscape OBS browser source. Each draws its own model. To render once, open one portrait window and capture that same window in both apps. Crop or reposition it in OBS. Use a color key for window capture or Transparent for browser sources.',
                 facts=[['Twitch output',self.secondary.status]] if self.secondary else [],
                 buttons=[dict(text='Check WebSDK files',act='check')]),self.wizard.card(),avatar_lips.card(self.settings)]+([
            dict(title='Private rig preview',facts=[[label,'Available' if enabled else 'Unavailable']
                for label,enabled in self.support.items()],rows=[dict(title='Test for two seconds',control=dict(
                kind='choice',act='preview',value='',choices=[('','Select a test')]+[r for r in self.tests if self.support.get(r[1],True)]))])]
            if self.tests else []))

    def link(self):
        return self.secondary.obs_url if self.secondary else self.obs_url

    def check_assets(self):
        from config import DATA
        root=DATA/'avatar'/'openllm'
        if not (root/'revision.txt').is_file():
            return 'Open-LLM-VTuber is not set up yet. Close Maya and run Setup Maya Avatar.cmd.'
        try:
            expected=json.loads((ROOT/'websdk.lock.json').read_text('utf8'))
            if (root/'revision.txt').read_text('ascii')!=expected['commit']:
                return 'The WebSDK version changed. Run Setup Maya Avatar.cmd again.'
            files=[root/'sdk'/Path(f).with_suffix('.mjs') for f in expected['files']]
            files.extend([root/'model/model.model3.json',root/'runtime/live2dcubismcore.min.js'])
            if not all(f.is_file() and f.stat().st_size for f in files):
                return 'Incomplete renderer files. Run setup again.'
            if 'mayaRig' not in (root/'sdk/src/lappmodel.mjs').read_text('utf8'):
                return 'Older Maya adapter. Rerun Setup Maya Avatar.cmd for mapped parameters and preview.'
            mapped=json.loads((root/'expressions.json').read_text('utf8'))
            return 'WebSDK files present. Mapped faces · '+(', '.join(n for n in FACES if n in mapped) or 'none')+'. Check motion in private preview.'
        except (KeyError,OSError,ValueError,TypeError):
            return 'Could not read renderer configuration. Run setup again.'

    async def act(self, name, value):
        async with self.lock:
            if name.startswith('lip.'):
                key=name[4:]
                if key not in avatar_lips.CONTROLS or type(value) not in (int,float):
                    return 'Invalid control.'
                _,_,low,high,_=avatar_lips.CONTROLS[key]
                if not low<=value<=high:
                    return 'Outside calibration range.'
                self.settings[key]=int(value)
                sections.refresh()
                return 'Calibration updated.'
            if name.startswith('rig.') or name=='preview':
                import stage
                from config import DATA
                if stage.live():
                    return 'Only available off air.'
                if name=='preview':
                    if value not in dict(self.tests) or not self.support.get(dict(self.tests).get(value),True) or self not in DRAWING:
                        return 'Open a private Open-LLM window first.'
                    self.preview=(value,time.monotonic()+2)
                    return 'Previewing the installed copy.'
                if self.runner:
                    return 'Stop output before importing.'
                try:
                    result=await asyncio.to_thread(self.wizard.action,name,value,DATA/'avatar/openllm')
                    sections.refresh()
                    return result
                except Exception:
                    return 'Could not read this export or runtime. Check the files and try again.'
            if name == 'check':
                return await asyncio.to_thread(self.check_assets)
            if name in FRAMING or name=='reset_frame':
                if name=='reset_frame':
                    updated={k:default for k,(_,_,default) in FRAMING.items()}
                elif valid(name,value):
                    updated={**self.framing,name:int(value)}
                else:
                    return 'Invalid framing value.'
                try:
                    await asyncio.to_thread(save_framing,updated)
                except OSError:
                    return 'Could not save framing. Previous settings retained.'
                self.framing.update(updated)
                sections.refresh()
                return ''
            if name == 'stop':
                await self.stop()
            elif name == 'copy' and self.link():
                try:
                    await asyncio.to_thread(copy_link,self.link())
                except (KeyError,OSError,subprocess.SubprocessError):
                    return 'Could not copy the OBS address.'
                return 'Private URL copied. Paste only into your local OBS browser source.'
            elif name in ('open','obs','both'):
                if self.runner:
                    return 'Stop the current output before reopening.'
                from config import DATA
                try:
                    if name=='both':
                        self.secondary = Output()
                        side = self.secondary
                        side.settings=self.settings
                        side.framing = self.framing
                        side.kind,side.key,side.delay,side.size = self.kind,self.key,self.delay,'landscape'
                        await side.start(DATA/'avatar',obs=True)
                    url = await self.start(DATA/'avatar',obs=name=='obs',portrait=name=='both')
                    if name!='obs':
                        await asyncio.to_thread(launch,url)
                except FileNotFoundError:
                    await self.stop()
                    self.status = 'Missing renderer files. Run Setup Maya Avatar.cmd for Open-LLM-VTuber or check the selected assets.'
                    sections.refresh()
                    return self.status
                except Exception:
                    await self.stop()
                    self.status = 'Could not open output. Check assets, browser and port availability.'
            elif name == 'delay' and type(value) in (int,float) and 0<=value<=250:
                self.delay = int(value)
            elif isinstance(value,str) and value in {'size':SIZES,'kind':RENDERERS,'key':KEYS}.get(name,()):
                if self.runner and name!='key':
                    return 'Stop output first.'
                setattr(self,name,value)
            else:
                return 'Invalid output setting.'
            if self.secondary:
                self.secondary.key,self.secondary.delay = self.key,self.delay
            sections.refresh()
            return self.status

    async def start(self, folder, obs=False, portrait=False):
        self.layout = 'landscape' if self.size=='landscape' and not portrait else 'portrait'
        folder = folder.resolve()
        self.folder = folder/'openllm' if self.kind=='openllm' else folder
        required = ['closed.png','open.png'] if self.kind=='png' else [
            'model/model.model3.json','runtime/pixi.min.js','runtime/live2dcubismcore.min.js',
            'runtime/cubism4.min.js']
        if self.kind=='openllm':
            required = ['model/model.model3.json','runtime/live2dcubismcore.min.js',
                        'sdk/src/lappdelegate.mjs','expressions.json','revision.txt']
        if not await asyncio.to_thread(lambda:all((self.folder/p).is_file() for p in required)):
            raise FileNotFoundError()
        if self.kind=='openllm' and not obs and not portrait:
            def tests():
                refs=json.loads((self.folder/'model/model.model3.json').read_text('utf8'))['FileReferences']
                return [('mouth','Mouth'),('blink','Blink'),('move','Head and body')]+[
                    (str(i),e['Name']) for i,e in enumerate(refs.get('Expressions',[])[:36])]
            self.tests=await asyncio.to_thread(tests)
        app = web.Application()
        key = await asyncio.to_thread(obs_key,folder) if obs else secrets.token_urlsafe(24)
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
        return 'http://'+self.host+prefix+'?'+self.kind+'&'+('portrait' if portrait else self.size)

    async def asset(self, request):
        if request.host!=self.host:
            raise web.HTTPForbidden()
        name = request.match_info['path'] or 'index.html'
        if name in ('index.html','render.js','openllm.mjs'):
            path = ROOT/name
        elif self.kind=='openllm' and re.fullmatch(r'sdk/(?:[A-Za-z0-9_]+/)+[A-Za-z0-9_]+[.]mjs',name):
            path = (self.folder/name).resolve()
            if not path.is_relative_to(self.folder/'sdk'):
                raise web.HTTPForbidden()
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
        headers = {'Content-Type':'text/javascript'} if path.suffix=='.mjs' else {}
        return web.FileResponse(path,headers={**headers,'Cache-Control':'no-store','Referrer-Policy':'no-referrer',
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
                ('mute','emergency','face','gesture','mood','speech.start','speech.end','gift','viewer','microphone','game'))
            state = signals.state()
            pose.n = state['n']
            pose.director.listening=bool((state.get('microphone') or {}).get('on'))
            pose.mute = bool((state.get('mute') or {}).get('on'))
            mood = (state.get('mood') or {}).get('name')
            pose.mood = mood_face(mood)
            while not sock.closed:
                start = time.monotonic()
                frame=pose.frame(start,self.delay,self.settings)
                perf=sys.modules.get('perf_center')
                if perf and perf.policy.get('quality')=='Reduced':
                    frame.update(gaze=0,move='')
                if self.preview:
                    import stage
                    test,end=self.preview
                    if start>=end or stage.live() or frame['rest'] or signals.speech():
                        self.preview=None
                    elif test=='mouth':
                        frame['mouth']=abs((end-start)%1-.5)*2
                    elif test=='move':
                        frame['move']='shake'
                    elif test=='blink':
                        frame['blink']=(end-start)%1<.18
                    else:
                        frame['expression']=int(test)
                if self.kind=='png':
                    frame.pop('gaze',None)
                    frame.pop('blink',None)
                zoom = self.framing[self.layout+'_zoom']
                height = self.framing[self.layout+'_height']
                if zoom!=100 or height:
                    frame.update(zoom=zoom/100,height=height/100)
                await asyncio.wait_for(sock.send_json(dict(frame,key=KEYS[self.key])),1)
                ack=await sock.receive_str(timeout=2)
                if self.kind=='openllm' and not self.frames and re.fullmatch(r'drawn:[01]{3}',ack):
                    self.support={label:bit=='1' for (_,label),bit in zip(self.tests[:3],ack[-3:])}
                elif ack!='drawn':
                    break
                self.frames.append(time.monotonic())
                if pose.public_start is not None and frame['mouth']>0:
                    import perf_history
                    perf_history.events['speech_ms']=(self.frames[-1]-pose.public_start)*1000
                    pose.public_start=None
                if self not in DRAWING:
                    DRAWING.add(self)
                    if signals.renderer != OWNER:
                        signals.claim(OWNER)
                    signals.face(True,'Drawing')
                    self.status = 'Drawing · '+self.kind
                    sections.refresh()
                fps = 20 if signals.resources.get('pressure') else {'gaming':24,'heavy':20}.get(signals.mode['name'],30)
                if perf:
                    fps=min(fps,perf.fps)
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
        DRAWING.discard(self)
        if not DRAWING and signals.renderer==OWNER:
            signals.face(False,'Output stopped')
            signals.claim()
        self.support={}
        self.frames.clear()
        self.status = 'Output disconnected. Reconnecting.' if self.runner else 'VTube Studio selected.'
        sections.refresh()

    async def stop(self):
        if self.secondary:
            await self.secondary.stop()
            self.secondary = None
        self.tests=[]
        self.preview=None
        self.obs_url = None
        self.release()
        if self.socket is not None:
            await self.socket.close()
        if self.runner:
            await self.runner.cleanup()
        self.runner = None
        self.status = 'VTube Studio selected.'


output = Output()
