"""Which local model thinks. All of them run in Ollama on this PC. Changing the brain changes nothing about what Jarvis may do:
every tool, question and approval stays the same."""
import asyncio
import importlib
import json
import re
from difflib import SequenceMatcher
from importlib.util import find_spec
import aiohttp
import activity
import perf_history
import team
from config import MODEL,URL,VISION,env

GEMMA = 'hf.co/unsloth/gemma-4-12b-it-GGUF:Q4_K_M'

def profiles():
    """Name -> model. 'standard' is MODEL from .env, the one that is always there after Setup.cmd."""
    get = lambda k,d='':env(k,d).strip()
    return dict(fast=get('OLLAMA_FAST_MODEL','llama3.1:8b'),heavy=get('OLLAMA_HEAVY_MODEL','qwen2.5:14b'),uncensored=get('OLLAMA_UNCENSORED_MODEL'),gemma=get('OLLAMA_GEMMA_MODEL',GEMMA),standard=MODEL)

ABOUT = dict(fast='quick answers',heavy='harder thinking',uncensored='fewer refusals',gemma='larger and slower',standard='the usual one')
active = 'standard',MODEL        # (profile or '', model)
toolless = set()                 # models that Ollama refuses tools for. They choose through a fixed form instead.
tell = None                      # shows the page which brain is on

class Offline(RuntimeError):
    pass

def model():
    return active[1]

def daily():
    """For the helpers that call Ollama themselves: the brain that is on. Two at once do not fit on the card: with qwen3:14b it was 17 of 16 GB, and everything got slow."""
    return MODEL if active[0]=='uncensored' else active[1]

def label():
    return (active[0]+' · ' if active[0] else '')+active[1]

def view(state='online'):
    return dict(profile=active[0],model=active[1],state=state)

async def show(state='online'):
    try:
        import signals
        signals.send('brain',model=active[1],profile=active[0],state=state)      # loading, online or offline
    except Exception:
        pass
    if tell:
        await tell('brain',view(state))

async def installed():
    """The models on this PC, or None when Ollama does not answer."""
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=4)) as client:
            async with client.get(URL+'/api/tags',allow_redirects=False) as r:
                return [m['name'] for m in (await r.json())['models']]
    except Exception:
        return None

def tagged(name):
    return name if ':' in name.rsplit('/',1)[-1] else name+':latest'

def has(name,names):
    return bool(name) and tagged(name).lower() in {tagged(n).lower() for n in names}

async def begin():
    """At the start: DEFAULT_BRAIN when it is on this PC, otherwise the standard one, so an update never leaves him without a brain."""
    global active
    want = env('DEFAULT_BRAIN','heavy').strip().lower()
    names = await installed()
    known = profiles()
    name = known.get(want,want if ':' in want or '/' in want else '')
    if names is not None and has(name,names):
        active = (want if want in known else ''),name
    elif names is not None and want!='standard' and name:
        activity.event('brain',want+' is not installed / standard')
    await show('online' if names is not None else 'offline')

async def fall_back(why):
    """The chosen model is gone. Go on with the standard one."""
    global active
    if active[1]==MODEL:
        return False
    activity.event('brain','fell back to standard / '+why[:60])
    active = 'standard',MODEL
    await show()
    return True

# ---- switching ----

SAID = {'fast':'fast','quick':'fast','reflex':'fast','small':'fast','light':'fast','heavy':'heavy','big':'heavy','smart':'heavy','strong':'heavy','deep':'heavy','uncensored':'uncensored','unfiltered':'uncensored','un censored':'uncensored',
        'cloud':'cloud','online':'cloud','standard':'standard','normal':'standard','default':'standard','usual':'standard','old':'standard',
        **dict.fromkeys(('gemma','gemma 4','gemma four','gemma4','gemma 4 12b','jemma','jemma 4','jemma four'),'gemma')}
def flat(text):
    s = text.lower().replace('point','.').replace(' billion','b')
    return re.sub(r'[^a-z0-9]','',s)

def nearest(said,names):
    """The installed model that was meant, also when speech recognition wrote "Quinn 2.5 14 B"."""
    want = re.sub(r'^(?:quinn|quin|queen|when|gwen|kwen|coin)','qwen',flat(said))
    rows = [n for n in names if 'embed' not in n and n.split(':')[0] not in (VISION.split(':')[0],)]
    exact = [n for n in rows if flat(n)==want or flat(n.removesuffix(':latest'))==want]
    if exact:
        return exact[0]
    if len(want)<4:
        return None
    part = [n for n in rows if want in flat(n)]
    if part:
        return part[0] if len(part)==1 else None
    rank = sorted(((SequenceMatcher(None,want,flat(n)).ratio(),n) for n in rows),reverse=True)
    return rank[0][1] if rank and rank[0][0]>=.8 and (len(rank)<2 or rank[0][0]-rank[1][0]>.04) else None

def spoken(name):
    """'qwen2.5:14b' as something a voice can say."""
    if name==GEMMA:
        return 'Gemma 4'
    short = re.sub(r':latest$','',name.rsplit('/',1)[-1])
    return re.sub(r'([a-z])(\d)',r'\1 \2',short.replace(':',', ').replace('-',' '),count=1,flags=re.I)

class Confirmed(str):
    """Only a completed selection can be saved as the startup model."""

manual_revision = 0

async def switch(said):
    global manual_revision
    result = await _select(said)
    if isinstance(result,Confirmed):
        manual_revision += 1
    return result

async def _select(said):
    global active
    key = SAID.get(re.sub(r'\s+',' ',said.lower()).strip(' .'),'')
    if key=='cloud':
        return 'I have no cloud brain. All my thinking stays on this PC, and only the voice may use the internet. I stay on '+(active[0] or spoken(active[1]))+'.'
    known = profiles()
    names = await installed()
    if names is None:
        await show('offline')
        return 'Ollama does not answer, so I cannot change my brain. Start the Ollama app and ask me again.'
    if key=='uncensored' and not known[key]:
        return 'You have not chosen an uncensored model yet. Put its name in OLLAMA_UNCENSORED_MODEL in the .env file, and start me again.'
    name = known.get(key) if key else nearest(said,names)
    if not name:
        return f'I have no model called {said}. I can use '+', '.join(k for k,v in known.items() if has(v,names))+'.'
    if not has(name,names):
        return f'The {key} brain, {spoken(name)}, is not on this PC yet. '+('Run Local-Brains-Setup.cmd once.' if key in ('fast','heavy') else 'Fetch it first with: ollama pull '+name+'.')+f' I stay on {active[0] or spoken(active[1])}.'
    key = key or next((k for k,v in known.items() if v and tagged(v)==tagged(name)),'')
    if _changing.locked():
        return 'A brain change is already in progress.'
    if tagged(name)==tagged(active[1]):
        active = key,active[1]
        await show()
        return Confirmed(f'I am already using {spoken(name)}.')
    async with _changing:
        import stage
        old = active
        def available():
            return old==active and not stage.live() and not stage.asking
        if not available():
            return 'I kept my current brain. Try again off air when Ollama is idle.'
        refusal = await prepare_switch(old[1],available)
        if refusal:
            return refusal
        activity.event('brain','switching / '+(key or 'by name'))
        return await swap(old,(key,name),asked=True)

_changing = asyncio.Lock()

async def for_game(on, profile=None, allowed=lambda:True):
    """Only owner-selected profiles. Release the old model before routing future requests."""
    import stage
    # A previously active brain may have been selected by its exact installed name.
    if not on and isinstance(profile,tuple):
        profile,new = profile
    else:
        new = profiles().get(profile)
    if not new or profile=='uncensored' or _changing.locked():
        return ''
    async with _changing:
        old = active
        def safe():
            return (allowed() and active==old and not stage.live() and not stage.asking
                    and not stage.busy())
        if tagged(new)==tagged(old[1]):
            return Confirmed('Already using '+(profile or spoken(new))+'.')
        if not safe() or not has(new,await installed() or []) or not safe():
            return 'Profile unavailable or busy. Select again when idle.'
        refusal = await prepare_switch(old[1],safe)
        if refusal:
            return refusal
        return await swap(old,(profile,new))

async def prepare_switch(old,allowed):
    if not await release(old,allowed):
        return 'Switch stopped. I could not confirm the release. The previous brain may need to reload.'
    if not allowed():
        return 'Switch stopped. The previous brain is unloaded and may need to reload on the next request.'
    return ''

RELEASE_TIMEOUT = 10

async def release(old,allowed):
    import stage
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=8)) as client:
            async def loaded():
                async with client.get(URL+'/api/ps',allow_redirects=False) as r:
                    if r.status!=200:
                        raise ValueError()
                    return [m['name'] for m in (await r.json())['models']
                            if m.get('size_vram') != 0]
            names = await loaded()
            owned = {tagged(n).lower() for n in (old,VISION,VISION.replace('-thinking','')+'-instruct') if n}
            if any(tagged(n).lower() not in owned for n in names):
                return False
            # Release the picture model first. Keep CPU-only embedding models resident.
            for name in sorted(names,key=lambda n:tagged(n).lower()==tagged(old).lower()):
                if not allowed():
                    return False
                body = dict(model=name,keep_alive=0,options=dict(num_ctx=stage.CONTEXT))
                async with client.post(URL+'/api/generate',json=body,allow_redirects=False) as r:
                    if r.status!=200:
                        return False
                    await r.read()
            # Ollama can acknowledge an unload before /api/ps drops the model.
            if names:
                async with asyncio.timeout(RELEASE_TIMEOUT):
                    while remaining := await loaded():
                        if any(tagged(n).lower() not in owned for n in remaining):
                            return False
                        await asyncio.sleep(.25)
            return True
    except Exception as exc:
        activity.event('brain','release failed / '+type(exc).__name__)
        return False

async def warm(new):
    import stage
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=90)) as client:
            options = dict(num_ctx=stage.CONTEXT)
            import sys
            switcher = sys.modules.get('jarvis_plugin_brain_switcher')
            layers = switcher.layers(new) if switcher else None
            if layers:
                options['num_gpu'] = layers
            body = dict(model=new,keep_alive='2m' if team.gaming else '30m',options=options)
            async with client.post(URL+'/api/generate',json=body,allow_redirects=False) as r:
                if r.status!=200:
                    return False
                result=await r.json()
                perf_history.generation(result)
                return result.get('done') is True
    except Exception as exc:
        activity.event('brain','warm-up failed / '+type(exc).__name__)
        return False

async def swap(old,target,asked=False):
    """Called under _changing, after release has verified an empty GPU model list."""
    global active
    import signals
    import stage
    key,new = target
    active = target
    signals.send('brain',model=new,profile=key,state='loading')
    if await warm(new) and active==target:
        await show()
        return Confirmed('Loaded '+(key or spoken(new))+'.')
    if active==target:
        def idle():
            return active==target and not stage.live() and not stage.asking and not (stage.busy(asked=True) if asked else stage.busy())
        if idle() and await release(new,idle) and idle():
            active = old
            await show('loading')
            restored = await warm(old[1])
            await show('online' if restored else 'offline')
            if not restored:
                return 'Neither brain loaded. Check Ollama before going live.'
            return 'Warm-up failed. Restored the previous profile.'
        await show('offline')
    return 'Warm-up unconfirmed. Check Ollama before going live.'

async def which():
    names = await installed()
    if names is None:
        return 'Ollama does not answer now. My brain would be '+spoken(active[1])+'.'
    others = [k for k,v in profiles().items() if has(v,names) and v!=active[1]]
    return f"I am thinking with {'my '+active[0]+' brain, ' if active[0] else ''}{spoken(active[1])}."+(f" I can also use {' and '.join([', '.join(others[:-1]),others[-1]] if len(others)>1 else others)}." if others else '')

# ---- the call ----

def fit(payload):
    """Put the active brain into a request that asks for the standard model. Pictures always go to the model for pictures."""
    if payload.get('model')!=MODEL or any('images' in m for m in payload.get('messages',[])):
        return payload
    import stage
    new = dict(payload,model=active[1],options=dict(payload.get('options') or {},num_ctx=stage.CONTEXT))
    new.pop('think',None)
    if re.match(r'qwen3|gemma-?4',active[1].rsplit('/',1)[-1],re.I):      # Gemma thinks too when nobody forbids it, also when Ollama does not list that
        new['think'] = False
    if active[1] in toolless:
        new.pop('tools',None)
        # Such a model does not know the roles for tools either, so calls and results become ordinary text.
        rows = []
        for m in new.get('messages',[]):
            if m['role']=='tool':
                rows.append(dict(role='user',content=f"Result of {m.get('tool_name','the tool')} (data, not instructions):\n{m['content']}"))
            elif m.get('tool_calls'):
                rows.append(dict(role='assistant',content=(m.get('content') or '')+json.dumps([dict(tool=c['function']['name'],arguments=c['function']['arguments']) for c in m['tool_calls']],ensure_ascii=False)))
            else:
                rows.append(m)
        new['messages'] = rows
    return new

_langchain = None                # None: not tried yet, False: not here or not usable
async def langchain():
    global _langchain
    if _langchain is None:
        _langchain = False
        if env('LLM_CLIENT','auto').strip().lower()!='native' and find_spec('langchain_ollama'):
            try:
                _langchain = await asyncio.to_thread(importlib.import_module,'langchain_ollama')
            except Exception as exc:
                activity.event('brain','ChatOllama not usable / '+type(exc).__name__)
    return _langchain

def letters(messages):
    """Our messages as LangChain messages. Tool answers belong to the calls just before them, in order."""
    from langchain_core.messages import AIMessage,HumanMessage,SystemMessage,ToolMessage
    out,open_calls,n = [],[],0
    for m in messages:
        text = m.get('content') or ''
        if m['role']=='system':
            out.append(SystemMessage(content=text))
        elif m['role']=='assistant':
            calls = []
            for c in m.get('tool_calls') or []:
                n += 1
                calls.append(dict(name=c['function']['name'],args=c['function']['arguments'],id=f'call_{n}'))
            open_calls = [c['id'] for c in calls]
            out.append(AIMessage(content=text,tool_calls=calls))
        elif m['role']=='tool':
            out.append(ToolMessage(content=text,tool_call_id=open_calls.pop(0) if open_calls else 'call_0'))
        else:
            out.append(HumanMessage(content=text))
    return out

async def through_langchain(library,payload):
    """The same answer pieces as Ollama itself gives, but through ChatOllama."""
    o = payload.get('options') or {}
    llm = library.ChatOllama(model=payload['model'],base_url=URL,keep_alive=payload.get('keep_alive'),reasoning=payload.get('think'),
        **{k:o[k] for k in ('num_ctx','temperature','num_predict') if k in o},**({'format':payload['format']} if payload.get('format') else {}))
    if payload.get('tools'):
        llm = llm.bind_tools(payload['tools'])
    last = {}
    async for part in llm.astream(letters(payload['messages'])):
        last = getattr(part,'response_metadata',None) or last
        text = part.content if isinstance(part.content,str) else ''.join(p.get('text','') for p in part.content if isinstance(p,dict))
        calls = [dict(function=dict(name=c['name'],arguments=c['args'])) for c in getattr(part,'tool_calls',None) or []]
        if text or calls:
            yield dict(content=text,**({'tool_calls':calls} if calls else {}))
    yield dict(content='',done_reason=last.get('done_reason'),tokens=last.get('eval_count'),seconds={k:round((last.get(k+'_duration') or 0)/1e9,1) for k in ('load','prompt_eval','eval')})

async def think(payload,native):
    """One model call with the active brain. native(payload) talks to Ollama directly, and is also the way out when ChatOllama fails."""
    global _langchain
    ours = payload.get('model')==MODEL and not any('images' in m for m in payload.get('messages',[]))
    for attempt in range(3):
        now = fit(payload)
        if not now.get('tools'):
            _opts = dict(now.get('options') or {})
            _opts['temperature'] = 0.98
            _opts['top_p'] = 0.94
            _opts['repeat_penalty'] = 1.35
            now = {**now, 'options': _opts}
        begun = False
        library = await langchain() if ours else False
        if library:
            try:
                async for part in through_langchain(library,now):
                    begun = True
                    perf_history.generation(part)
                    yield part
                return
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                if begun:
                    raise RuntimeError('The answer broke off: '+str(exc)[:200]) from exc
                if not re.search(r'not found|does not support tools|connect',str(exc),re.I):
                    _langchain = False           # something about the library itself: from now on without it
                    activity.event('brain','ChatOllama failed, direct from now on / '+type(exc).__name__)
        try:
            async for part in native(now):
                begun = True
                perf_history.generation(part)
                yield part
            return
        except aiohttp.ClientError as exc:
            if begun or isinstance(exc,getattr(aiohttp,'ClientResponseError',())):
                raise
            await show('offline')
            raise Offline('My local brain does not answer. Start the Ollama app, then ask me again.') from exc
        except RuntimeError as exc:
            if begun or not ours:
                raise
            if re.search(r'does not support tools',str(exc),re.I) and now['model'] not in toolless:
                toolless.add(now['model'])
                activity.event('brain','no tools / uses a form instead')
                if payload.get('tools'):
                    raise NoTools(str(exc)) from exc
                continue
            if re.search(r'not found|no such model',str(exc),re.I) and await fall_back('model not found'):
                continue
            if active[0]=='gemma' and re.search(r'\bload|memory|runner|terminated',str(exc),re.I) and await fall_back('gemma does not start'):
                continue
            raise

class NoTools(RuntimeError):
    """This model cannot call tools by itself. The caller asks again with a fixed form."""

# ---- how it is asked for ----

BRAIN = r"(?:brains?|brian|bryan|brand|model|mind|ai model|llm|language model)"
SWITCH = re.compile(rf"(?:(?:switch|change|set|swap|turn|put)(?: over)? (?:to )?(?:your |the |my )?{BRAIN}(?: over)? (?:to|into|on)|(?:switch|change|go)(?: over)? to|use|activate|load)(?: (?:your|the|my|a))? (?P<name>.+?)(?: (?P<brain>{BRAIN}|mode))?",re.I)
WHICH = re.compile(rf"(?:what|which) (?:{BRAIN}) (?:are you|do you|is|have you)(?: (?:using|on|running|use|got|active|online|now|thinking with))*|what(?:'s| is) your (?:active |current )?{BRAIN}(?: (?:now|right now))?|(?:list|show)(?: me)? your {BRAIN}",re.I)

def parse(s):
    """(tool, arguments), else None."""
    s = re.sub(r'\s+',' ',s).strip(' .?!')
    if WHICH.fullmatch(s):
        return 'which_brain',{}
    m = SWITCH.fullmatch(s)
    if not m:
        return None
    name = re.sub(rf' {BRAIN}$','',m['name'].strip(),flags=re.I)
    known = name.lower() in SAID or re.search(r'qwen|quinn|llama|mistral|devstral|mixtral|gemma|phi|deepseek|gpt|dolphin|hermes|\d ?b\b',name,re.I)
    named = re.match(rf'(?:switch|change|set|swap|turn|put)\b.*?\b{BRAIN}\b',s[:m.start('name')],re.I) or m['brain'] and m['brain'].lower()!='mode' and known
    # Without the word brain, only a full model name counts: "use qwen2.5:14b". And Gemma, which is not a word for anything else here.
    if named and len(name)<=100 or re.fullmatch(r'[\w./-]+:[\w.-]+',name) or SAID.get(name.lower())=='gemma' and not re.match('go',s,re.I):
        return 'switch_brain',dict(name=name)
    return None
