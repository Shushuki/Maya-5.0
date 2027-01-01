"""The brains by name: "list my brains", "switch brain to qwen2.5:14b", "... and make it my default", "reset my brain".

python/brains.py does the switching: it puts the old model out of the graphics memory and loads the new one. This adds the list, a default
that stays after a restart, the way back to the standard brain, and a question before a model that is missing is downloaded.
In .env, MODEL is the standard brain and DEFAULT_BRAIN is the one he starts with. OLLAMA_MODEL alone does not choose a brain: only the
ComfyUI tools read it, to know what to put out of the memory. So a new default is written to both.

A model of 24B does not fit next to Firefox and ComfyUI. Ollama does not see those, puts too much on the card, and Windows moves it to slow
memory. So a big brain gets a fixed number of layers on the card: 6 tokens a second instead of 3. BIG_BRAIN_LAYERS=0 in .env turns that off."""
import asyncio
import contextlib
import importlib.util
import json
import os
import re
import shutil
import sys
from pathlib import Path
import aiohttp
import places
import activity
import agent
import armory
import brains
import eyes
import phrases
import registry
import team
from config import BASE,MODEL,PLUGINS,URL,env
from registry import jarvis_tool,schema
from studio_setup import put

CARD = 15e9                              # bytes. A bigger model does not fit on the 16 GB card together with its context
LIBRARY = 'registry.ollama.ai'
NAME = re.compile(r'(?:hf\.co/)?[\w.-]+(?:/[\w.-]+)?:[\w.-]+',re.A)

def before(name):
    """Load another plugin now, although it comes later in the alphabet."""
    key = 'jarvis_plugin_'+name
    if key not in sys.modules:
        spec = importlib.util.spec_from_file_location(key,PLUGINS/(name+'.py'))
        module = sys.modules[key] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

# brain_tools has a switch_brain with only a name. This one takes its place, because two tools cannot have the same name.
before('brain_tools')
registry.tools.pop('switch_brain',None)

def short(name):
    return 'Gemma 4' if name==brains.GEMMA else name.removesuffix(':latest')

# ---- big brains ----

BIG = 12e9               # bytes. Smaller ones, such as qwen3:8b, are left to Ollama
sizes = {}               # model: bytes, from the last look at what is installed
unfit = set()            # models that did not start with a fixed number of layers

def layers(name):
    """How many layers of this model go on the card, or None when Ollama decides."""
    text = (env('BIG_BRAIN_LAYERS','') or '').strip() or '26'
    count = int(text) if text.isascii() and text.isdigit() else 0
    # ChatOllama does not pass the number on, and two different numbers would load the model twice.
    return count if count and sizes.get(name,0)>=BIG and name not in unfit and not brains._langchain else None

async def installed():
    """brains.installed, which also keeps the sizes."""
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=4)) as client:
            async with client.get(brains.URL+'/api/tags',allow_redirects=False) as r:
                rows = (await r.json())['models']
                names = [m['name'] for m in rows]
    except Exception:
        return None
    sizes.update({m['name']:m.get('size') or 0 for m in rows})
    return names

_fit = brains.fit
def fit(payload):
    new = _fit(payload)
    count = layers(new.get('model')) if payload.get('model')==MODEL else None
    return dict(new,options=dict(new.get('options') or {},num_gpu=count)) if count else new

def refused(name,why):
    unfit.add(name)
    activity.event('brain','fixed layers do not work / '+why[:60])

_think = brains.think
async def think(payload,native):
    """When a model does not start with the fixed number, the same question goes again without it."""
    async def careful(now):
        begun = False
        try:
            async for part in native(now):
                begun = True
                yield part
            return
        except RuntimeError as exc:
            if begun or 'num_gpu' not in (now.get('options') or {}) or re.search(r'does not support tools|not found|no such model',str(exc),re.I):
                raise
            refused(now['model'],type(exc).__name__)
        async for part in native(dict(now,options={k:v for k,v in now['options'].items() if k!='num_gpu'})):
            yield part
    async for part in _think(payload,careful):
        yield part

_swap = brains.swap
async def swap(old,new):
    """brains.swap, with the same number of layers as in a question, otherwise Ollama would load the model a second time.
    When Gemma does not start, the standard brain goes on."""
    count = layers(new)
    if not count and new!=brains.profiles()['gemma']:
        return await _swap(old,new)
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=180)) as client:
            async def send(**data):
                async with client.post(brains.URL+'/api/generate',json=data,allow_redirects=False) as r:
                    await r.read()
                    return r.status
            await send(model=old,keep_alive=0)
            if not (team.gaming or team.game) and brains.active[1]==new:
                status = await send(model=new,keep_alive='30m',options=dict(num_ctx=12288,**(dict(num_gpu=count) if count else {})))
                if status!=200 and not count:
                    if brains.active[1]==new:
                        await brains.fall_back('gemma does not start')
                elif status!=200:
                    refused(new,str(status))
                    await send(model=new,keep_alive='30m',options=dict(num_ctx=12288))
    except Exception as exc:
        activity.event('brain','not loaded ahead / '+type(exc).__name__)
    if brains.active[1]==new:
        await brains.show()

async def aloud(said):
    here = next((s for n in ('__main__','main') if (s := getattr(sys.modules.get(n),'present',None))),None)
    if here:
        await here.announce(said,private=False)

_fall_back = brains.fall_back
_saying = set()
async def fall_back(why):
    """brains.fall_back, and she says it when it was Gemma. Not awaited, because a question may be waiting for its answer."""
    was = brains.active[0]
    done = await _fall_back(why)
    if done and was=='gemma':
        task = asyncio.create_task(aloud(f'Gemma 4 did not start, so I am back on {short(MODEL)}.'))
        _saying.add(task)
        task.add_done_callback(_saying.discard)
    return done

brains.installed,brains.fit,brains.think,brains.swap,brains.fall_back = installed,fit,think,swap,fall_back

# ---- the list ----

@jarvis_tool('list_available_brains','All models that Ollama has on this PC, and which one is thinking now.',schema(),'low')
async def list_available_brains():
    names = await brains.installed()
    now = brains.active[1]
    if names is None:
        return f'Ollama does not answer now, so I cannot see the list. My brain is set to {short(now)}.'
    known = {brains.tagged(v).lower():k for k,v in brains.profiles().items() if v}
    talk,other = [],[]
    for name in sorted(names,key=str.lower):
        if brains.tagged(name).lower()==brains.tagged(now).lower():
            continue
        if use := special(name):
            other.append(f'{short(name)} ({use})')
        else:
            kind = known.get(brains.tagged(name).lower())
            talk.append(short(name)+(f' ({kind})' if kind else ''))
    kind = f', my {brains.active[0]} brain' if brains.active[0] else ''
    lines = [f'You have {len(names)} models. Active now: {short(now)}{kind}.' if brains.has(now,names) else f'You have {len(names)} models, but {short(now)}, the one I am set to, is not among them.']
    if talk:
        lines.append('I can switch to: '+', '.join(talk)+'.')
    if other:
        lines.append('Not for thinking: '+', '.join(other)+'.')
    return '\n'.join(lines)

def special(name):
    """What a model is for when it cannot be a brain. The same ones that brains.nearest leaves out."""
    return 'search' if 'embed' in name else 'pictures' if name.split(':')[0]==brains.VISION.split(':')[0] else ''

# ---- switching ----

@jarvis_tool('switch_brain','Change the local model that thinks: the name of a model in Ollama, or fast, heavy, uncensored or standard. save_as_default also starts with it next time.',
             schema(['model_name'],model_name=dict(type='string',minLength=2,maxLength=100),save_as_default=dict(type='boolean')),'low')
async def switch_brain(model_name,save_as_default=False):
    said = re.sub(r'\s+',' ',model_name).strip(' .')
    names = await brains.installed()
    key = brains.SAID.get(said.lower(),'')
    name = brains.profiles().get(key) if key else brains.nearest(said,names or [])
    if names is None or key and not brains.has(name,names):
        return await brains.switch(said)             # it says what is wrong
    if not name:
        return await missing(said,names)
    old = brains.active[1]
    await brains.switch(key or name)
    new = brains.active[1]
    kept = ' '+save(new) if save_as_default else ''
    if brains.tagged(old).lower()==brains.tagged(new).lower():
        return f'{short(new)} is already the active brain.'+kept
    text = f'Switched active brain to {short(new)}.'
    if await unloaded(old):
        text += f' {short(old)} is out of the graphics memory.'
    else:
        text += f' {short(old)} is still finishing something, and leaves the graphics memory after that.'
    text += ' The new one loads when I need it, because a game is running.' if team.gaming or team.game else ' The new one is coming online, so my first answer takes a little longer.'
    return text+kept

@jarvis_tool('reset_default_brain',f'Go back to the standard brain, {MODEL}, and put the other model out of the graphics memory.',schema(),'low')
async def reset_default_brain():
    return await switch_brain('standard')

async def unloaded(name,seconds=6):
    """True when Ollama no longer has this model in memory. A model that is answering somebody stays until it is done."""
    try:
        async with asyncio.timeout(seconds),aiohttp.ClientSession() as client:
            while True:
                async with client.get(URL+'/api/ps',allow_redirects=False) as r:
                    if not brains.has(name,[m['name'] for m in (await r.json())['models']]):
                        return True
                await asyncio.sleep(.3)
    except (aiohttp.ClientError,asyncio.TimeoutError,KeyError,ValueError):
        return False

def save(name):
    """The default in .env. Every other line stays as it is, and nothing of the file is shown."""
    start = brains.active[0] or name
    path = places.CONFIG/'.env'
    new = path.with_name('.env.new')
    try:
        raw = path.read_bytes().decode('utf-8-sig')
        text = put(put(raw.replace('\r\n','\n'),'OLLAMA_MODEL',name),'DEFAULT_BRAIN',start)
        new.write_bytes((text.replace('\n','\r\n') if '\r\n' in raw else text).encode())
        new.replace(path)
    except (OSError,UnicodeError) as exc:
        with contextlib.suppress(OSError):
            new.unlink()
        activity.event('brain','default not saved / '+type(exc).__name__)
        return 'I could not write that in the .env file, so it is only for now.'
    os.environ.update(OLLAMA_MODEL=name,DEFAULT_BRAIN=start)         # he looks at these again when the page opens
    activity.event('brain','new default')
    return 'I start with it from now on.'

# ---- a model that is not here ----

MODEL_LIKE = re.compile(r'[:/]|\d ?b\b|qwen|quinn|llama|mistral|devstral|mixtral|gemma|\bphi|deepseek|gpt|dolphin|hermes|granite|command[- ]r',re.I)

def guesses(said):
    """'Dolphin Mistral 24 B' as the library may write it."""
    if NAME.fullmatch(said):
        return [said]
    if NAME.fullmatch(said+':latest') and '/' in said:
        return [said+':latest']
    s = re.sub(r'(\d)(?: ?billion| b)\b',r'\1b',said.lower().replace(' point ','.'))
    m = re.fullmatch(r'(.+?)[ :-]+(\d+(?:\.\d+)?b)',s)
    base,size = m.groups() if m else (s,'latest')
    found = [f'{glue.join(base.split())}:{size}' for glue in ('-','')]
    return [n for n in dict.fromkeys(found) if NAME.fullmatch(n)]

async def library(name):
    """The size in bytes, 0 when the library has no such model, None when it cannot be reached. Only the name goes out."""
    host,path = ('hf.co',name[6:]) if name.startswith('hf.co/') else (LIBRARY,name if '/' in name else 'library/'+name)
    path,tag = path.rsplit(':',1)
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=8)) as client:
            async with client.get(f'https://{host}/v2/{path}/manifests/{tag}',headers={'Accept':'application/vnd.docker.distribution.manifest.v2+json'}) as r:
                if r.status in (400,401,404):
                    return 0
                r.raise_for_status()
                return sum(layer['size'] for layer in json.loads(await r.text())['layers']) or None
    except (aiohttp.ClientError,asyncio.TimeoutError,KeyError,TypeError,ValueError):
        return None

def space():
    folder = Path(os.getenv('OLLAMA_MODELS') or Path.home()/'.ollama'/'models')
    try:
        return shutil.disk_usage(folder if folder.exists() else folder.anchor or Path.home()).free
    except OSError:
        return None

async def missing(said,names):
    stay = f' I stay on {short(brains.active[1])}.'
    close = [n for n in names if brains.flat(said) and brains.flat(said) in brains.flat(n)]
    brain = [n for n in close if not special(n)]
    if len(brain)>1:
        return f'Which one do you mean: {", ".join(map(short,brain))}?'+stay
    if close:
        return f'{short(close[0])} is for {special(close[0])}, so it cannot be my brain.'+stay
    if not MODEL_LIKE.search(said):                  # any other words stay on this PC
        return f'I have no brain called {said}. Say "list my brains" to hear which ones there are.'+stay
    if busy():
        return f'I am still downloading {short(pulling["name"])}, {pulling["percent"]} percent so far.'+stay
    unsure = False
    for name in guesses(said):
        size = await library(name)
        if size:
            break
        unsure = unsure or size is None
    else:
        return (f'{said} is not on this PC, and I could not reach the Ollama library to look for it.' if unsure else f"{said} is not on this PC, and Ollama's library has no model with that name either.")+stay
    free = space()
    if free is not None and free<size+5e9:
        return f'{short(name)} is not on this PC. It is {size/1e9:.0f} GB, and there is only {free/1e9:.0f} GB free on that drive.'+stay
    large = ' It is too big for your graphics card, so it would be slow.' if size>CARD else ''
    async def go(emit):
        if busy():
            return f'I am already downloading {short(pulling["name"])}.'
        start(name)
        return f'I am downloading {short(name)}. I will tell you when it is ready. To stop it, say: stop the brain download.'
    return eyes.propose(f'{short(name)} is not on this PC yet.{large} Shall I download it? It is {size/1e9:.1f} GB.',go,'jarvis')

pulling = None           # the download that is going on: name, percent, task

def busy():
    return bool(pulling) and not pulling['task'].done()

def start(name):
    global pulling
    pulling = dict(name=name,percent=0)
    pulling['task'] = asyncio.create_task(fetch(pulling))

async def pull(row):
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=None,sock_connect=10,sock_read=300)) as client:
        async with client.post(URL+'/api/pull',json=dict(model=row['name'],stream=True),allow_redirects=False) as r:
            last = {}
            async for line in r.content:
                if line.strip():
                    last = json.loads(line)
                    if last.get('error'):
                        raise RuntimeError(str(last['error'])[:200])
                    if last.get('total',0)>1e8:                      # the model itself, not its small files
                        row['percent'] = int(100*last.get('completed',0)/last['total'])
            if r.status!=200 or last.get('status')!='success':
                raise RuntimeError('Ollama stopped halfway')

async def fetch(row):
    name = short(row['name'])
    activity.event('brain','download started')
    try:
        await pull(row)
        said = f'{name} is on this PC now. To use it, say: switch brain to {name}.'
    except asyncio.CancelledError:
        activity.event('brain','download stopped')
        raise
    except Exception as exc:
        said = f'The download of {name} did not work: {str(exc) or type(exc).__name__}.'
    activity.event('brain','download ended')
    await aloud(said)

@jarvis_tool('stop_brain_download','Stop the download of a model.',schema(),'low')
async def stop_brain_download():
    if not busy():
        return 'No brain is being downloaded.'
    pulling['task'].cancel()
    return f'I stopped the download of {short(pulling["name"])}. If you ask for it again, it goes on from there.'

# ---- how it is asked for ----

BRAIN = r'(?:brains?|brian|bryan|brand|(?:ai|language|ollama) model|llm)'
MANY = r'(?:brains|brians|bryans|llms|(?:(?:ai|language|ollama|local|installed|available) )+models)'
KIND = r'(?: (?:available|installed|local|other|different))*'
HAVE = r'(?: (?:do (?:i|you|we) have|have (?:i|you|we) got|are (?:there|available|installed|ready|on (?:my|this|the) pc)|can (?:i|you) (?:use|choose)))?(?: (?:now|right now|installed|available|on (?:my|this|the) pc|to choose from))*'
LIST = re.compile(rf'(?:list|show|tell|give|read)(?: me)?(?: all)?(?: of)?(?: (?:my|your|the|our))?{KIND} {MANY}{HAVE}|(?:what|which){KIND} {MANY}{HAVE}|(?:list|show)(?: me)? (?:my|your) brands',re.I)
RESET = re.compile(rf'(?:reset|restore)(?: (?:back )?to)?(?: (?:my|your|the))?(?: default)? {BRAIN}(?: (?:back )?to (?:the |my |your )?default)?|(?:(?:go|switch|change|return)(?: back)? to|use) (?:my|your|the) default {BRAIN}|(?:switch|change|set|put)(?: (?:my|your|the))? {BRAIN} (?:back )?to (?:the |my |your )?default(?: (?:one|{BRAIN}))?',re.I)
DEFAULT = re.compile(rf'(?P<a>.+?),? (?:(?:and |then )*(?:save|make|set|keep|use) (?:it |that |this )?(?:as |to )?(?:my |your |the |a )?(?:new )?default(?: {BRAIN})?|as (?:my |your |the )?(?:new )?default(?: {BRAIN})?|by default|permanently|for good)',re.I)
CHOOSE = re.compile(rf'(?:set|change|switch) (?:my|your|the) default {BRAIN} to (?P<a>.+)|(?:make|set|use) (?P<b>.+?) (?:as |to )?(?:my|your|the) (?:new )?default {BRAIN}',re.I)
STOP = re.compile(rf'(?:stop|cancel) (?:the |that |my )?{BRAIN} download(?:ing)?|(?:stop|cancel) downloading (?:the |that |my )?{BRAIN}',re.I)

def parse(text):
    """(tool, arguments), else None."""
    s = re.sub(r'\s*\bcolon\b\s*',':',phrases.tidy(text),flags=re.I)
    if LIST.fullmatch(s):
        return 'list_available_brains',{}
    if RESET.fullmatch(s):
        return 'reset_default_brain',{}
    if STOP.fullmatch(s) or busy() and re.fullmatch(r'(?:stop|cancel) (?:the |that )?download(?:ing)?',s,re.I):
        return 'stop_brain_download',{}
    if m := CHOOSE.fullmatch(s):
        return 'switch_brain',dict(model_name=(m['a'] or m['b'])[:100],save_as_default=True)
    m = DEFAULT.fullmatch(s)
    s = re.sub(rf'^((?:switch|change|set|swap|put|go)(?: (?:my|your|the))?(?: {BRAIN})?) back to ',r'\1 to ',m['a'] if m else s,flags=re.I)
    found = brains.parse(s)
    if found and found[0]=='switch_brain':
        return 'switch_brain',dict(model_name=found[1]['name'],**(dict(save_as_default=True) if m else {}))
    return None

NEW = ('list_available_brains','reset_default_brain','stop_brain_download')
armory.INSIDE |= set(NEW)                # parts of Jarvis himself, so no card in the Tool armory
team.HIDDEN += NEW                       # like switch_brain: only the user's own sentence, never a model
_direct = agent.direct
def direct(text):
    return (parse(text) if len(text)<200 else None) or _direct(text)
agent.direct = direct
