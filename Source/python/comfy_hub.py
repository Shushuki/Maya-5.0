"""One job for ComfyUI, followed live: load a workflow, fill it in, queue it, hear how far it is, and fetch the picture or video.

plugins/comfy_tools.py already knows where ComfyUI is, starts it, finds the prompt and the seed, and frees the graphics card. This uses
those and adds the WebSocket with the progress, a picture to start a video from, and the shape. Nothing here knows about the page."""
import asyncio
import contextlib
import copy
import ctypes
import json
import re
import sys
import time
import uuid
from pathlib import Path
import aiohttp

IMAGE,VIDEO = 'image_workflow_api.json','video_workflow_api.json'
WAIT = 3600             # seconds for one job, waiting in the queue included
QUIET = 2               # seconds without a message before the history is asked as well
SHAPES = ('wide','tall','square')

def tools():
    return sys.modules['jarvis_plugin_comfy_tools']

# ---- the workflow ----

def sized(flow,shape):
    """The same number of pixels in another shape. Width and height can be in the nodes themselves or in a node that feeds them."""
    if shape not in SHAPES:
        return flow
    spots = []
    for node in flow.values():
        found = []
        for key in ('width','height'):
            value = node['inputs'].get(key)
            far = tools().link(value,flow)
            holder,name = (flow[far]['inputs'],'value') if far else (node['inputs'],key)
            if type(holder.get(name)) is not int:
                break
            found.append((holder,name))
        if len(found)==2:
            spots.append((found,[h[n] for h,n in found]))        # read first: two nodes can share one number
    for found,(w,h) in spots:
        big,small = max(w,h),min(w,h)
        step = 32 if min(w,h)%32==0 else 16
        side = round((w*h)**.5/step)*step
        for (holder,name),n in zip(found,dict(wide=(big,small),tall=(small,big),square=(side,side))[shape]):
            holder[name] = n
    return flow

def start_from(flow,name):
    """Let a video begin with this picture, which ComfyUI has already. Without a name the video is made from the words alone."""
    loads = [n for n,node in flow.items() if node['class_type']=='LoadImage']
    if name:
        if loads:
            for n in loads:
                flow[n]['inputs']['image'] = name
            return flow
        for node in flow.values():
            if re.search(r'ImageToVideo',node['class_type']) and 'start_image' not in node['inputs']:
                flow['jarvis_picture'] = dict(class_type='LoadImage',inputs=dict(image=name),_meta=dict(title='Start picture'))
                node['inputs']['start_image'] = ['jarvis_picture',0]
                return flow
        raise tools().Trouble('This video workflow cannot start from a picture. It needs a Load Image node, or a node such as Wan22ImageToVideoLatent.')
    # A picture that belongs to the example of the workflow must not end up in every video
    for n in loads:
        flow.pop(n)
        for node in flow.values():
            for key in [k for k,v in node['inputs'].items() if isinstance(v,list) and len(v)==2 and str(v[0])==n]:
                node['inputs'].pop(key)
    return flow

def prepare(workflow,prompt,shape='',picture=None):
    """The workflow with the new prompt, a new seed and the shape. picture: None for a workflow without one, else a name or ''."""
    flow = sized(tools().fill(tools().load(workflow),prompt),shape)
    return flow if picture is None else start_from(flow,picture)

def missing(flow):
    """The model files that a workflow names and that the ComfyUI of Jarvis does not have. [] when that cannot be seen."""
    place = tools().program()
    if not place:
        return []
    models = place/'ComfyUI'/'models'
    there = {p.name.lower() for p in models.rglob('*') if p.suffix in ('.safetensors','.gguf','.ckpt','.pt','.pth')}
    named = {re.split(r'[\\/]',v)[-1] for node in flow.values() for v in node['inputs'].values() if isinstance(v,str) and v.endswith(('.safetensors','.gguf','.ckpt','.pt','.pth'))}
    return sorted(n for n in named if n.lower() not in there)

# ---- is there room ----

def left():
    """GB that Windows can still give to programs, paging file included. When that runs out, Windows closes programs. None when unknown."""
    if sys.platform!='win32':
        return None
    class Status(ctypes.Structure):
        _fields_ = [('size',ctypes.c_ulong),('load',ctypes.c_ulong),*((n,ctypes.c_ulonglong) for n in ('ram','ram_left','all','all_left','own','own_left','more'))]
    now = Status(size=ctypes.sizeof(Status))
    return now.all_left/2**30 if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(now)) else None

# ---- how far it is ----

class Progress:
    """Turns the messages of ComfyUI into (share from 0 to 1, words)."""
    def __init__(self,flow):
        self.kinds = {n:node['class_type'] for n,node in flow.items()}
        self.samplers = [n for n,k in self.kinds.items() if re.search(r'sampler',k,re.I) and not re.search(r'select|scheduler',k,re.I)]
        self.share,self.text,self.done = .02,'Loading the model',set()
    def step(self,node,value,most):
        """A node that counts its own steps. Only the samplers do the long work."""
        if node in self.samplers and most:
            part = (len(self.done&set(self.samplers))+min(value,most)/most)/max(1,len(self.samplers))
            self.move(.06+.82*part,f'Step {min(int(value)+(value<most),int(most))} of {int(most)}')
        elif self.after() and most:
            self.move(.88+.1*min(1,value/most),'Finishing')
    def on(self,node):
        kind = self.kinds.get(node,'')
        if re.search(r'TextEncode',kind,re.I):
            self.move(.04,'Reading your words')
        elif node in self.samplers:
            self.move(.06,'Starting')
        elif self.after():
            self.move(.9 if re.search('Decode',kind) else .97,'Finishing')
    def after(self):
        return bool(self.samplers) and set(self.samplers)<=self.done
    def move(self,share,text):
        self.share,self.text = max(self.share,min(share,.99)),text
    def hear(self,kind,data):
        """One message. Returns True when the job is done."""
        if kind=='progress':
            self.step(str(data.get('node')),data.get('value') or 0,data.get('max') or 0)
        elif kind=='executing' and data.get('node') is not None:
            self.on(str(data['node']))
        elif kind=='progress_state':
            for n,row in (data.get('nodes') or {}).items():
                if row.get('state')=='finished':
                    self.done.add(str(n))
        elif kind=='executed':
            self.done.add(str(data.get('node')))
        elif kind=='execution_cached':
            self.done |= set(map(str,data.get('nodes') or []))-set(self.samplers)
        elif kind=='execution_success' or kind=='executing' and data.get('node') is None:
            return True
        return False

# ---- the work ----

async def upload(c,path):
    """A picture of this PC to ComfyUI, which only opens its own. Returns the name it got there."""
    form = aiohttp.FormData()
    form.add_field('image',await asyncio.to_thread(Path(path).read_bytes),filename='jarvis_'+uuid.uuid4().hex[:12]+Path(path).suffix.lower(),content_type='application/octet-stream')
    form.add_field('type','input')
    async with c.post(tools().base()+'/api/upload/image',data=form) as r:
        data = await r.json(content_type=None) if r.status==200 else None
        if not isinstance(data,dict) or not data.get('name'):
            raise tools().Trouble('ComfyUI did not take the picture.')
        return (data.get('subfolder')+'/' if data.get('subfolder') else '')+data['name']

def failed(data):
    said = ' '.join(str(data.get('exception_message') or '').split())[:300]
    if re.search(r'out of memory|OutOfMemory|allocat',said+str(data.get('exception_type')),re.I):
        return tools().Trouble('The graphics card ran out of memory. Close other programs that use it, or make the workflow smaller.')
    return tools().Trouble('ComfyUI failed'+(f" in {data.get('node_type')}: {said}" if said else '. Its own window shows why.'))

async def ran(c,number):
    """The row of the finished job in the history, or None while it is not there."""
    async with c.get(f'{tools().base()}/api/history/{number}') as r:
        return (await r.json(content_type=None)).get(number)

async def follow(ws,c,number,progress,tell,check):
    """Until the job is done. The messages say how far it is. When they stop, the history still says that it ended."""
    until,missed = time.monotonic()+WAIT,0
    outputs = {}
    while True:
        check()
        if time.monotonic()>until:
            raise tools().Trouble(f'ComfyUI was not ready after {WAIT//60} minutes, so I stopped it.')
        msg = None
        if ws and not ws.closed:
            with contextlib.suppress(asyncio.TimeoutError):
                msg = await ws.receive(timeout=QUIET)
        else:
            await asyncio.sleep(QUIET)
        ended = False
        if msg and msg.type==aiohttp.WSMsgType.TEXT:
            packet = json.loads(msg.data)
            kind,data = packet.get('type'),packet.get('data') or {}
            if data.get('prompt_id',number)!=number or kind=='status':
                continue                    # another job in the queue
            if kind=='execution_error':
                raise failed(data)
            if kind=='execution_interrupted':
                raise tools().Trouble('ComfyUI was told to stop.')
            if kind=='executed':
                outputs[str(data.get('node'))] = data.get('output') or {}
            ended = progress.hear(kind,data)
            await tell(progress.share,progress.text)
            if not ended:
                continue
        elif msg and msg.type==aiohttp.WSMsgType.BINARY:
            continue                        # small previews
        try:
            row,missed = await ran(c,number),0
        except (aiohttp.ClientError,asyncio.TimeoutError,ValueError):
            row,missed = None,missed+1
            if missed>=10:
                raise tools().Trouble('ComfyUI stopped answering while it was working. It may have run out of memory.') from None
        if row:
            status = row.get('status') or {}
            if status.get('status_str')=='error':
                raise failed(next((m[1] for m in status.get('messages') or [] if m[0]=='execution_error'),{}))
            return row.get('outputs') or outputs
        if ended and outputs:
            return outputs

async def run(flow,tell,check=lambda:None,picture=None,out=None):
    """Runs a prepared workflow. Returns (files, outputs): the pictures and videos copied to the folder out, or [] without a folder, and
    what every node gave back, see texts(). tell(share, words) hears how far it is. check() is called all the time and raises when the
    work must end. picture: a file on this PC for the Load Image node that has PICTURE in it. When it is cancelled, only this job
    leaves ComfyUI."""
    t = tools()
    flow = copy.deepcopy(flow)
    await t.answers()
    check()
    await t.make_room()
    number,ended,me = None,False,uuid.uuid4().hex
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=None,sock_connect=5,sock_read=60)) as c:
        ws = None
        try:
            if picture:
                name = await upload(c,picture)
                for node in flow.values():
                    if node['class_type']=='LoadImage' and node['inputs'].get('image')==PICTURE:
                        node['inputs']['image'] = name
            # Before the job goes in, so no message is missed
            with contextlib.suppress(aiohttp.ClientError,asyncio.TimeoutError):
                ws = await c.ws_connect(t.base().replace('http','ws',1)+'/ws?clientId='+me,max_msg_size=0,timeout=aiohttp.ClientWSTimeout(ws_close=2))
            progress = Progress(flow)
            await tell(progress.share,progress.text)
            async with c.post(t.base()+'/api/prompt',json=dict(prompt=flow,client_id=me)) as r:
                data = await r.json(content_type=None)
                if r.status!=200 or not isinstance(data,dict) or not data.get('prompt_id'):
                    raise t.Trouble('ComfyUI does not accept the workflow: '+t.why(data if isinstance(data,dict) else {}))
            number = data['prompt_id']
            outputs = await follow(ws,c,number,progress,tell,check)
            ended = True
            if out is None:
                return [],outputs
            await tell(.99,'Fetching it')
            return [await t.fetch(c,row,out) for row in t.results(outputs)],outputs
        except (aiohttp.ClientError,asyncio.TimeoutError,ValueError) as exc:
            raise t.Trouble(f'The connection to ComfyUI broke ({type(exc).__name__}).') from None
        finally:
            if number and not ended:
                await asyncio.shield(t.drop(c,number))
            if ws and not ws.closed:
                with contextlib.suppress(Exception):
                    await ws.close()

async def make(flow,out,tell,check=lambda:None,picture=None):
    """The pictures and videos of a workflow, as files in the folder out."""
    files,_ = await run(flow,tell,check,picture,out)
    if not files:
        raise tools().Trouble('The workflow ran but made no picture or video. It needs a Save Image or Save Video node.')
    return files

def texts(outputs):
    """The words that a workflow gave back, for example from a Preview Any node."""
    rows = [v for node in outputs.values() if isinstance(node,dict) for key in ('text','string') for v in (node.get(key) if isinstance(node.get(key),list) else [node.get(key)])]
    return [v.strip() for v in rows if isinstance(v,str) and v.strip()]

PICTURE = 'jarvis-start-picture'
