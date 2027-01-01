"""ONLY use when user explicitly asks for ComfyUI or AI art generation. Pictures from ComfyUI on this PC, with a workflow that you exported yourself. See workflows/README.md.

A 16 GB card cannot hold the language model and an image model together. So Ollama's models leave the card first, and ComfyUI
gives the memory back when the work is done. Only the prompt goes to ComfyUI, and only to an address at home.
.env: COMFYUI_URL (http://127.0.0.1:8188) and OLLAMA_MODEL."""
import asyncio
import contextlib
import copy
import ipaddress
import json
import os
import random
import re
import socket
import subprocess
import time
import uuid
from pathlib import Path
from urllib.parse import urlsplit
import aiohttp
import armory
import team
import visual
import places
from config import BASE,ROOTS,URL as OLLAMA,env
from registry import jarvis_tool,schema

URL = (os.getenv('COMFYUI_URL','').strip() or 'http://127.0.0.1:8188').rstrip('/')
WORKFLOWS = BASE/'workflows'
HOME = places.MEDIA
OUTPUT = str(places.OUTPUT/'Comfy_Output')
START = 180                  # seconds that starting ComfyUI may take
WAIT = 1800                  # seconds for one picture or clip, waiting in the queue included
LARGEST = 2_000_000_000      # bytes of one result
PICTURES = ('.png','.jpg','.jpeg','.webp')
CLIPS = ('.mp4','.webm','.mov','.mkv','.gif')

class Trouble(RuntimeError):
    """Something the user can solve. The text is for him."""

def base():
    """The address of ComfyUI, on this PC or the home network."""
    p = urlsplit(URL)
    host = p.hostname or ''
    try:
        near = not ipaddress.ip_address(host).is_global
    except ValueError:
        near = '.' not in host or host.endswith(('.local','.lan','.localhost','.home.arpa'))
    if p.scheme not in ('http','https') or not host or p.username or p.query or p.fragment or not near:
        raise Trouble('COMFYUI_URL in .env is not usable. Use an address on this PC, such as http://127.0.0.1:8188.')
    return URL

async def tell(text):
    """A line in the log of the page."""
    emit = visual.out.get()
    if emit:
        with contextlib.suppress(Exception):
            await emit('log',text)

def playing():
    """Why the graphics card and processor are not free now, or ''."""
    return team.game[0]+' is running' if team.game else 'gaming mode is on' if team.gaming else ''

def folder(text):
    """An approved place for results: in her results, the media folder, the video folder or one of FILE_ROOTS."""
    text = str(text).strip().strip('"')
    path = Path(text).expanduser()
    if text.startswith(('\\\\','//')) or not path.is_absolute():
        raise ValueError('Give a whole path on this PC, such as '+OUTPUT+'.')
    path = path.resolve()
    videos = (env('VIDEO_OUTPUT_DIR','') or '').strip().strip('"')
    if not any(path.is_relative_to(a) for a in (HOME.resolve(),places.OUTPUT.resolve(),*ROOTS,*([places.output(videos).resolve()] if videos else []))):
        raise ValueError('I only save results in my own results, in the media folder or in the folders of FILE_ROOTS in .env.')
    path.mkdir(parents=True,exist_ok=True)
    return path

def free_name(path):
    """picture.png, or picture (2).png when that exists. Nothing is ever overwritten."""
    n,made = 2,path
    while made.exists():
        made = path.with_name(f'{path.stem} ({n}){path.suffix}')
        n += 1
    return made

# ---- the workflow ----

def load(name):
    """The exported workflow: {node number: {class_type, inputs}}"""
    name = name.strip()
    if not re.fullmatch(r'\w[\w .()\-]*',name):
        raise ValueError('Give only the file name of a workflow in the folder workflows.')
    path = WORKFLOWS/(name if name.lower().endswith('.json') else name+'.json')
    if not path.is_file():
        there = ', '.join(sorted(p.name for p in WORKFLOWS.glob('*.json')))
        raise Trouble(f'There is no workflow {path.name} in {WORKFLOWS}. '+(f'These are there: {there}.' if there else 'Export one from ComfyUI first. The README.md in that folder shows how.'))
    try:
        data = json.loads(path.read_text(encoding='utf-8-sig'))
    except ValueError:
        raise Trouble(f'{path.name} is not a readable JSON file. Export it from ComfyUI again.') from None
    if isinstance(data,dict) and isinstance(data.get('nodes'),list):
        raise Trouble(f'{path.name} was saved in the normal way. In ComfyUI choose File, then Export (API), and use that file.')
    if isinstance(data,dict) and isinstance(data.get('prompt'),dict):
        data = data['prompt']
    if not isinstance(data,dict) or not data or not all(isinstance(n,dict) and isinstance(n.get('class_type'),str) and isinstance(n.get('inputs'),dict) for n in data.values()):
        raise Trouble(f'{path.name} is not a workflow for the API. In ComfyUI choose File, then Export (API).')
    return data

def link(value,flow):
    """The node that an input is connected to, or None."""
    return str(value[0]) if isinstance(value,list) and len(value)==2 and str(value[0]) in flow else None

ENCODES = re.compile(r'TextEncode',re.I)
SIDE = ('negative','clip','model','vae','pixels','image','control_net','latent','latent_image','samples')       # these do not lead to the positive text
def positive(flow):
    """The nodes with the positive prompt, found by walking back from the sampler."""
    starts = []
    for node in flow.values():
        kind = node['class_type'].lower()
        if 'sampler' in kind or 'guider' in kind:
            starts += [n for key in ('positive','conditioning') if (n := link(node['inputs'].get(key),flow))]
    found,seen = [],set()
    while starts:
        n = starts.pop(0)
        if n in seen:
            continue
        seen.add(n)
        if ENCODES.search(flow[n]['class_type']):
            found.append(n)
        else:
            starts += [m for key,value in flow[n]['inputs'].items() if key not in SIDE and (m := link(value,flow))]
    if found:
        return found
    texts = [n for n,node in flow.items() if ENCODES.search(node['class_type'])]
    named = [n for n in texts if 'positive' in str((flow[n].get('_meta') or {}).get('title','')).lower()]
    if named or len(texts)==1:
        return named or texts
    raise Trouble('I cannot see which text node of this workflow is the positive prompt. Give that node a title with the word Positive in ComfyUI, and export it again.')

def write_text(flow,n,prompt):
    """Put the prompt in a text node, or in the node that its text comes from."""
    inputs,done = flow[n]['inputs'],False
    for key in ('text','clip_l','t5xxl','text_g','text_l','prompt'):
        if key not in inputs:
            continue
        done = True
        far = link(inputs[key],flow)
        source = flow[far]['inputs'] if far else {}
        name = next((k for k in ('value','text','string','prompt') if isinstance(source.get(k),str)),None)
        if name:
            source[name] = prompt
        else:
            inputs[key] = prompt            # also when the text comes through nodes that we do not know
    return done

def fill(flow,prompt):
    """A copy with the new prompt, and a new seed everywhere."""
    flow = copy.deepcopy(flow)
    if not any([write_text(flow,n,prompt) for n in positive(flow)]):
        raise Trouble('The positive text node of this workflow has no text field.')
    for node in flow.values():
        for key in ('seed','noise_seed'):
            if key not in node['inputs']:
                continue
            far = link(node['inputs'][key],flow)
            if far is None:
                node['inputs'][key] = random.randrange(2**48)
            elif isinstance(flow[far]['inputs'].get('value'),int):
                flow[far]['inputs']['value'] = random.randrange(2**48)
    return flow

# ---- the graphics card ----

async def make_room():
    """Every model of Ollama leaves the graphics card. Skipped without a word when Ollama is not there."""
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20,sock_connect=3)) as c:
            async def loaded():
                async with c.get(OLLAMA+'/api/ps',allow_redirects=False) as r:
                    return [m['name'] for m in (await r.json())['models']]
            # The name in .env, and what is really there, because the active brain can be another one.
            names = [os.getenv('OLLAMA_MODEL','').strip() or 'devstral:24b',*await loaded()]
            for name in dict.fromkeys(names):
                async with c.post(OLLAMA+'/api/generate',json=dict(model=name,keep_alive=0),allow_redirects=False) as r:
                    await r.read()
            for _ in range(20):             # Ollama answers before the memory is really free
                if not await loaded():
                    return True
                await asyncio.sleep(.5)
    except (aiohttp.ClientError,asyncio.TimeoutError,OSError,KeyError,ValueError,TypeError):
        pass
    return False

async def give_back():
    """ComfyUI empties the card, so the language model fits again."""
    with contextlib.suppress(aiohttp.ClientError,asyncio.TimeoutError,OSError,Trouble):
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10,sock_connect=2)) as c:
            async with c.post(base()+'/api/free',json=dict(unload_models=True,free_memory=True)) as r:
                await r.read()

# ---- the work ----

async def up():
    with contextlib.suppress(aiohttp.ClientError,asyncio.TimeoutError):
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=8,sock_connect=2)) as c:
            async with c.get(base()+'/api/system_stats',allow_redirects=False) as r:
                return r.status==200
    return False

def program():
    """The ComfyUI that belongs to Jarvis, when it is installed and COMFYUI_URL means this PC."""
    place = HOME/'ComfyUI'/'ComfyUI_windows_portable'
    return place if urlsplit(URL).hostname in ('127.0.0.1','localhost') and (place/'python_embeded'/'python.exe').is_file() and (place/'ComfyUI'/'main.py').is_file() else None

def launch(place):
    """Start it in a small window of its own, which the user can close. Only this PC can reach it.
    Without smart memory the text model leaves the card before the picture is made. On a 16 GB Radeon that is 30 seconds instead of 160.
    Not --enable-dynamic-vram: with version 0.50 on a Radeon it gave broken colours from the second picture on."""
    small = subprocess.STARTUPINFO(dwFlags=subprocess.STARTF_USESHOWWINDOW,wShowWindow=7)        # minimised, and not in front of a game or video
    return subprocess.Popen([str(place/'python_embeded'/'python.exe'),'-s',str(place/'ComfyUI'/'main.py'),'--windows-standalone-build','--disable-auto-launch','--disable-smart-memory',
                             '--listen','127.0.0.1','--port',str(urlsplit(URL).port or 8188)],cwd=place,startupinfo=small,creationflags=subprocess.CREATE_NEW_CONSOLE)

async def answers():
    """Ready to work. Starts ComfyUI when it is off, and raises when that is not possible."""
    if await up():
        return
    place = program()
    if not place:
        raise Trouble(f'ComfyUI does not answer at {URL}. Start ComfyUI and ask me again.')
    await tell('ComfyUI Â· starting')
    proc,until = launch(place),time.monotonic()+START
    while time.monotonic()<until:
        await asyncio.sleep(1)
        if await up():
            return
        if proc.poll() is not None:
            raise Trouble(f'ComfyUI stopped while it was starting. Start it yourself with run_amd_gpu.bat in {place}, and its window shows why.')
    raise Trouble(f'ComfyUI was not ready after {START} seconds. Look at its window in the taskbar.')

def why(data):
    """What ComfyUI has against a workflow, in one line."""
    first = data.get('error')
    rows = [str(first.get('message') or '') if isinstance(first,dict) else str(first or '')]
    for node in (data.get('node_errors') or {}).values():
        rows += [f"{node.get('class_type')}: {e.get('message')} {e.get('details') or ''}".strip() for e in node.get('errors') or []]
    return '; '.join(r for r in rows if r)[:500] or 'no reason given'

def results(outputs):
    """[(filename, subfolder, type)] of everything that was made. Real results before previews."""
    rows = []
    for node in outputs.values():
        for value in node.values() if isinstance(node,dict) else ():
            for f in value if isinstance(value,list) else ():
                if isinstance(f,dict) and Path(str(f.get('filename') or '')).suffix.lower() in PICTURES+CLIPS:
                    rows.append((str(f['filename']),str(f.get('subfolder') or ''),str(f.get('type') or 'output')))
    return [r for r in rows if r[2]=='output'] or rows

async def drop(c,number):
    """Take our own job out of the queue, or stop it when it is running. Other jobs go on."""
    with contextlib.suppress(aiohttp.ClientError,asyncio.TimeoutError):
        for path,body in (('/api/queue',dict(delete=[number])),('/api/interrupt',dict(prompt_id=number))):
            async with c.post(base()+path,json=body,timeout=aiohttp.ClientTimeout(total=5)) as r:
                await r.read()

async def fetch(c,row,out):
    """One result, copied to out."""
    name,sub,kind = row
    path = free_name(out/re.sub(r'[^\w.\- ()]','_',Path(name.replace('\\','/')).name))
    part = path.with_name(path.name+'.part')
    size = 0
    try:
        async with c.get(base()+'/api/view',params=dict(filename=name,subfolder=sub,type=kind)) as r:
            if r.status!=200:
                raise Trouble(f'ComfyUI did not hand over {name}.')
            with part.open('wb') as f:
                async for block in r.content.iter_chunked(1<<20):
                    size += len(block)
                    if size>LARGEST:
                        raise Trouble(f'{name} is too large.')
                    f.write(block)
        if not size:
            raise Trouble(f'{name} came out empty.')
        part.replace(path)
    finally:
        part.unlink(missing_ok=True)
    return path

async def render(prompt,workflow,out):
    """One run of ComfyUI: the files it made, copied to out. The caller frees the card afterwards with give_back."""
    flow = fill(load(workflow),prompt)
    await answers()
    await make_room()
    number,ended = None,False
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=None,sock_connect=5,sock_read=60)) as c:
        try:
            async with c.post(base()+'/api/prompt',json=dict(prompt=flow,client_id=uuid.uuid4().hex)) as r:
                data = await r.json(content_type=None)
                if r.status!=200 or not isinstance(data,dict) or not data.get('prompt_id'):
                    raise Trouble(f'ComfyUI does not accept {workflow}: '+why(data if isinstance(data,dict) else {}))
            number = data['prompt_id']
            until,missed,row = time.monotonic()+WAIT,0,None
            while not row:
                if time.monotonic()>until:
                    raise Trouble(f'ComfyUI was not ready after {WAIT//60} minutes, so I stopped it.')
                await asyncio.sleep(1)
                try:
                    async with c.get(f'{base()}/api/history/{number}') as r:
                        row,missed = (await r.json()).get(number),0
                except (aiohttp.ClientError,asyncio.TimeoutError):
                    missed += 1
                    if missed>=10:
                        raise Trouble('ComfyUI stopped answering while it was working. It may have run out of memory.') from None
            ended = True
            status = row.get('status') or {}
            if status.get('status_str')=='error':
                said = next((m[1] for m in status.get('messages') or [] if m[0]=='execution_error'),None)
                raise Trouble('ComfyUI failed'+(f" in {said.get('node_type')}: {str(said.get('exception_message')).strip()[:300]}" if said else '. Its own window shows why.'))
            made = results(row.get('outputs') or {})
            if not made:
                raise Trouble('The workflow ran but made no picture or video. It needs a Save Image or Save Video node.')
            return [await fetch(c,row,out) for row in made]
        except (aiohttp.ClientError,asyncio.TimeoutError,ValueError) as exc:
            raise Trouble(f'The connection to ComfyUI broke ({type(exc).__name__}).') from None
        finally:
            if number and not ended:
                await asyncio.shield(drop(c,number))

@jarvis_tool('generate_comfy_media','Make a picture or clip with ComfyUI on this PC from a description, and return the path of the saved file. Takes a minute or more. '
             'prompt: what must be seen, in English, with style and light. Give workflow_name and output_dir only when the user names them.',
             schema(['prompt'],
                    prompt=dict(type='string',minLength=1,maxLength=4000),
                    workflow_name=dict(type='string',minLength=1,maxLength=120,description='A file in the folder workflows. Normally flux_9x16.json'),
                    output_dir=dict(type='string',minLength=1,maxLength=300,description='Whole path. Normally '+OUTPUT)),'low')
async def generate_comfy_media(prompt: str,workflow_name: str = 'flux_9x16.json',output_dir: str = OUTPUT):
    if playing():
        raise Trouble('Not while '+playing()+'. This needs the whole graphics card.')
    out = folder(output_dir)
    await tell('ComfyUI Â· making a picture')
    try:
        return '\n'.join(map(str,await render(prompt,workflow_name,out)))
    finally:
        await asyncio.shield(give_back())

def state():
    """For the card in the Tool armory: on when ComfyUI answers, or can be started when it is needed."""
    if program():
        return 'on'
    p = urlsplit(base())
    try:
        socket.create_connection((p.hostname,p.port or (443 if p.scheme=='https' else 80)),.3).close()
        return 'on'
    except OSError:
        return 'off'

if 'comfyui' not in armory.BY:
    armory.CARDS += (armory.Card('comfyui','ComfyUI','Makes pictures and clips on this PC.',('generate_comfy_media',),state,
                                 'Start ComfyUI on this PC and export a workflow into the folder workflows. The README.md there shows how.','image flux video generate picture'),)
    armory.BY['comfyui'] = armory.CARDS[-1]


def parse(text: str):
    return None

