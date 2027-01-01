"""What runs here, and is everything all right? "Maya version status" and "Maya diagnostics".

It only looks: nothing is started, loaded, opened or changed, and no setting or key is read. The details stand on the page, and she says one sentence.
"""
import asyncio
import hashlib
import json
import os
import re
import shutil
import sys
import time
import places

ASKS = dict(version=re.compile(r"(?:(?:hey |ok(?:ay)? )?maya'?s?,? )?(?:show |tell me |what is )?(?:me )?(?:your |the )?version (?:status|info(?:rmation)?|check)",re.I),
    health=re.compile(r"(?:(?:hey |ok(?:ay)? )?maya'?s?,? )?(?:run |show |start |do )?(?:me )?(?:your |the |a )?(?:(?:self )?diagnostics?|self[- ]?(?:test|check))(?: check| report)?",re.I))
def parse(text):
    want = ' '.join(str(text).replace('\u2019',"'").split()).strip(' .!?')
    return next((k for k,r in ASKS.items() if r.fullmatch(want)),None)

# The files that carry what is new in 3.1 and 4.0
NEW = ('../Brain/events','../Brain/resources','../Brain/memory','../Brain/continuity','../Brain/mood','../Brain/character','../Brain/notes','../Brain/director','../Brain/interests','window','chronicle','retell','memory','recollect','discreet','conversation','director','flow','hosting','story','same_idea','research','tool_policy','show_plan','practice','maya_grounding','startup','places',
    'plugins/memory_tools','plugins/maya_host','plugins/maya_practice','plugins/live_screen_cohost')
LATER = 'is loaded when a show needs it'
began = time.time()
def _file(name):
    return places.BASE/((name if '/' in name else 'python/'+name)+'.py')
def _sum(path):
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()[:8]
    except OSError:
        return ''
at_start = {n:_sum(_file(n)) for n in NEW}        # as they were when she started
def _module(name):
    return sys.modules.get('jarvis_plugin_'+name[8:] if name.startswith('plugins/') else name.removeprefix('../').replace('/','.'))
def modules():
    """[(name, short checksum, what is wrong or '')]. Loaded means: this program really runs the code of that file."""
    rows = []
    for n in NEW:
        mod,file,now = _module(n),_file(n),_sum(_file(n))
        real = getattr(mod,'__file__',None)
        wrong = 'the file is missing' if not now else 'not loaded' if not mod and n.startswith('plugins/') else LATER if not mod and now==at_start[n] else 'changed since she started, restart her' if not mod else 'loaded from another folder' if not real or os.path.normcase(os.path.realpath(real))!=os.path.normcase(os.path.realpath(file)) else 'changed since she started, restart her' if now!=at_start[n] else ''
        rows.append((n,now,wrong))
    return rows

def folder(path):
    """Without the name of the Windows account in it."""
    from pathlib import Path
    try:
        return Path(path).relative_to(Path.home()).as_posix()          # the page shows no backslash
    except ValueError:
        return Path(path).as_posix()
def _said(name):
    """The page leaves out the sign _."""
    return name.replace('plugins/','').replace('../Brain/','').replace('_',' ')
def _on(x):
    return 'on' if x else 'off'
def _plugin(name):
    return sys.modules.get('jarvis_plugin_'+name)

def version():
    """(the text for the page, what she says)."""
    import Brain
    import brains
    import chronicle
    import conversation
    import engine
    import maya_grounding
    import memory
    import practice
    import stage
    rows = modules()
    bad = [f'{n}: {w}' for n,_,w in rows if w and w!=LATER]
    later = [n for n,_,w in rows if w==LATER]
    screen,studio = _plugin('live_screen_cohost'),_plugin('obs_tools')
    obs = getattr(studio,'status',None) or {}
    solo = practice.now is not None and not practice.now.viewers
    recall = 'ready' if solo and engine.three() else 'loaded, works in practice without viewers' if engine.three() else 'off, it belongs to Maya 3'
    if stage.bad('Nightshade'):
        recall += ' (attention: the word check blocks Nightshade)'
    show = stage.showing()
    lines = [f'Maya {places.VERSION}, started {time.strftime("%H:%M",time.localtime(began))}',
        f'Program: {folder(places.BASE)}',f'Her data: {folder(places.DATA)}',
        f'Brain: {brains.model()}',f'Conversation engine: {engine.NAMES[engine.three()]}',
        f'Memory: {_on(memory.on)}, talks with times {_on(chronicle.on)}, practice is {"kept" if chronicle.keeps_practice() else "not kept"}',
        f'Recall 2: {recall}'+(f', story details: {len(maya_grounding.story(conversation.owner_rows()))}' if solo else ''),
        'Practice: '+('off' if practice.now is None else 'on, just the two of us' if solo else 'on, with pretend viewers'),
        'New in 4.0: '+', '.join(f'{name.lower()} {_on(Brain.on(key))}' for key,name in Brain.NAMES.items()),
        'Screen commentary: '+_on(screen and screen.watching()),
        'Show: '+(stage.SHOWS.get(show,show) if show else 'none')+'. OBS: '+('not connected' if not obs.get('on') else 'STREAMING' if obs.get('live') else 'recording' if obs.get('recording') else 'connected, not streaming'),
        f'Files that carry the new things: {len(rows)-len(bad)-len(later)} of {len(rows)} loaded from this folder'+(f', {_said(", ".join(later))} when a show needs it' if later else ''),*('! '+_said(b) for b in bad),
        'Checksums: '+', '.join(f'{_said(n)} {s}' for n,s,w in rows if not w or w==LATER)]
    return '\n'.join(lines),f'I am Maya {places.VERSION}, '+('and everything new is loaded.' if not bad else f'but {len(bad)} of my files {"is" if len(bad)==1 else "are"} not right. It stands on the page.')

async def health():
    """(the text for the page, what she says). Each check says what to do when it fails."""
    import brains
    import config
    import gpu
    import startup
    good,bad = [],[]
    def note(ok,what,do=''):
        (good if ok else bad).append(what if ok else what+(f' {do}' if do else ''))
    async def ask(path):
        import aiohttp
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=4)) as s, s.get(config.URL+path) as r:
            return (await r.json()).get('models') or []
    try:
        have,loaded = await asyncio.gather(ask('/api/tags'),ask('/api/ps'))
        name = brains.model()
        note(True,'Ollama answers.')
        note(any(m.get('name','').removesuffix(':latest')==name.removesuffix(':latest') for m in have),f'Her brain {name} is installed.' if have else f'Her brain {name}: not found.','Say: reset your brain.')
        mine = sum(m.get('size_vram') or 0 for m in loaded)/2**30
        good.append('In the graphics card now: '+(', '.join(f'{m["name"].split("/")[-1]} {(m.get("size_vram") or 0)/2**30:.1f} GB' for m in loaded) or 'no brain, the first answer takes a few seconds longer')+'.')
        slow = [m['name'].split('/')[-1] for m in loaded if (m.get('size') or 0)-(m.get('size_vram') or 0)>2**28]
        if slow:
            bad.append(f'{", ".join(slow)} does not fit in the graphics card completely, so she is slow. Close a game or ComfyUI.')
    except Exception as exc:
        mine = 0
        note(False,f'Ollama does not answer ({type(exc).__name__}).','Start Ollama from the start menu.')
    try:
        card = await asyncio.to_thread(gpu.reading)
        if card.get('vram') is not None and card.get('vram_total'):
            free = card['vram_total']-card['vram']
            note(free>1,f'Graphics memory: {card["vram"]:.1f} of {card["vram_total"]:.0f} GB used, {mine:.1f} GB of it by her brains.','It is nearly full, so she may be slow. Close what you do not need.')
    except Exception as exc:
        note(False,f'The graphics card could not be read ({type(exc).__name__}).')
    missing = await asyncio.to_thread(startup.missing)
    note(not missing,'Settings, speech models and voice are there.' if not missing else ' '.join(missing))
    note(any((places.MODELS/'openwakeword').glob('*.onnx')) if (places.MODELS/'openwakeword').is_dir() else False,'The wake word models: found.' if (places.MODELS/'openwakeword').is_dir() else 'The wake word models are missing.')
    try:
        import sounddevice as sd
        ears,mouth = sd.query_devices(kind='input')['name'],sd.query_devices(kind='output')['name']
        good.append(f'Microphone: {ears}. Speakers: {mouth}.')
    except Exception:
        note(False,'Windows has no microphone or no speakers ready.','Look at the sound settings.')
    try:
        probe = places.STATE/'.write-test'
        probe.write_text('ok','utf-8')
        probe.unlink()
        note(True,'Her data folder can be written.')
    except OSError:
        note(False,'Her data folder can not be written, so she forgets everything.','Is the disk full?')
    free = shutil.disk_usage(places.ROOT).free/2**30
    note(free>10,f'Free disk space: {free:.0f} GB.','That is little.')
    rows = [(n,w) for n,_,w in modules() if w and w!=LATER]
    note(not rows,'All files of this version are loaded.' if not rows else 'Files: '+'; '.join(f'{_said(n)} {w}' for n,w in rows)+'.')
    crash = places.LOGS/'last-crash.txt'
    if crash.is_file() and time.time()-crash.stat().st_mtime<3*86400:
        bad.append(f'She stopped by a fault on {time.strftime("%A at %H:%M",time.localtime(crash.stat().st_mtime))}. The details are in Logs, last-crash.txt.')
    text = '\n'.join([f'Maya {places.VERSION} diagnostics',*('! '+b for b in bad),*('OK: '+g for g in good)])
    return text,'Everything I can check is fine.' if not bad else f'{"One thing is" if len(bad)==1 else f"{len(bad)} things are"} not right. '+re.split(r'(?<=[.!?])\s',bad[0])[0]

async def tell(which):
    return await health() if which=='health' else await asyncio.to_thread(version)
