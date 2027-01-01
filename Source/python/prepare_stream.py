"""ONE sentence before a stream: "prepare for stream". Every part is looked at, and each says green, yellow or red in plain words, with what to do.

It never starts a stream, changes nothing in OBS and makes no sound. What it may repair by itself is harmless: her ears, her voice, room for her brain. A check that could
not be made is yellow and says so: it never counts as fine.
"""
import asyncio
import os
import re
import shutil
import sys
import time
from pathlib import Path
import activity
import places
import stage

NEED = ('Starting Soon','Just Chatting','Gameplay','Be Right Back','Technical Difficulties','Ending Soon')
last = None                      # the last result, for the page
_running = None
PRIVATE = re.compile(r"\b(?:gmail|e?mail|inbox|outlook|thunderbird|bank\w*|paypal|bitwarden|1password|lastpass|keepass\w*|whatsapp|messenger|telegram|signal|discord|passwords?|tax|invoice|doctor|health|private browsing|incognito|inprivate)\b",re.I)

def row(name,state,text,fix=''):
    return dict(name=name,state=state,text=text,fix=fix)
def _obs():
    return sys.modules.get('jarvis_plugin_obs_tools')
def _ollama():
    import config
    return config.URL.rstrip('/')

async def brain():
    import brains
    began = time.monotonic()
    said = await stage.ask([dict(role='user',content='Answer with the one word: ready')],tokens=8,temperature=0.,seconds=30,go_on=lambda:True)
    took = time.monotonic()-began
    if not said.strip():
        return row('Brain','red','My brain gave an empty answer. Say: reset your brain.','brain')
    name = brains.model().split('/')[-1]
    return row('Brain','green' if took<4 else 'yellow',f'{name} answered in {took:.1f} seconds.'+('' if took<4 else ' That is slow. If it was only just loaded, check again.'))

async def card():
    import aiohttp
    import gpu
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=4)) as s, s.get(_ollama()+'/api/ps') as r:
        loaded = (await r.json()).get('models') or []
    slow = [m['name'].split('/')[-1] for m in loaded if (m.get('size') or 0)-(m.get('size_vram') or 0)>2**28]
    now = await asyncio.to_thread(gpu.reading)
    if now.get('vram') is None or not now.get('vram_total'):
        return row('Graphics card','yellow','I could not read the graphics card.')
    free = now['vram_total']-now['vram']
    text = f'{now["vram"]:.1f} of {now["vram_total"]:.0f} GB used'+(f', {len(loaded)} brains loaded' if len(loaded)>1 else '')+'.'
    if slow or free<.7:
        return row('Graphics card','red' if slow else 'yellow',text+' It is full, so I would be slow. Close ComfyUI or other programs that use it.','room' if len(loaded)>1 else '')
    return row('Graphics card','green' if free>2 else 'yellow',text+('' if free>2 else ' A game needs more than what is left, so I may get slower.'),'room' if len(loaded)>1 and free<=2 else '')

async def ears():
    sess = stage.session()
    import sounddevice as sd
    try:
        name = (await asyncio.to_thread(sd.query_devices,None,'input'))['name']
    except Exception:
        return row('Microphone','red','Windows has no microphone ready. Plug it in, and look at the sound settings.')
    if not sess or not sess.voice.enabled:
        return row('Microphone','yellow',f'{name} is there, but my ears are off, so I do not hear you.','mic')
    if 'microphone' in getattr(sess.voice,'lost',()):
        return row('Microphone','red','Your microphone is gone. I keep trying to get it back. Plug it in again.')
    return row('Microphone','green',f'I listen to {name}. Whether viewers hear you shows OBS.')

async def voice():
    sess = stage.session()
    kv = next((m for n in ('_maya_kv_direct','jarvis_plugin_kokoro_voice') if hasattr(m := sys.modules.get(n),'sound')),None)
    if not kv:
        return row('Voice','yellow','My voice is not loaded yet. Let me say something, then check again.')
    began = time.monotonic()
    made = await asyncio.wait_for(asyncio.to_thread(kv.sound,'This is only a silent test.'),20)       # made, not played
    if not made or len(made[0])<made[1]*.5:
        return row('Voice','red','I could not make a sentence with my voice. Restart me.')
    import sounddevice as sd
    out = (await asyncio.to_thread(sd.query_devices,None,'output'))['name']
    if sess and not sess.voice.output:
        return row('Voice','yellow','My voice works, but it is switched off.','voice')
    if sess and 'sound' in getattr(sess.voice,'lost',()):
        return row('Voice','red','The loudspeaker or headset I spoke through is gone. Plug it in again.')
    return row('Voice','green',f'Made a test sentence in {time.monotonic()-began:.1f} seconds, without playing it. It goes to {out}.')

def obs_keys(folder=None):
    """What OBS does with one of my safety keys, in words, or ''. Only the lines with keys are read from its settings."""
    import guard
    root = Path(folder) if folder else Path(os.environ.get('APPDATA') or '.')/'obs-studio'/'basic'
    mine,found = {k.rsplit('+',1)[1]:k for k,_ in guard.KEYS.values()},[]
    for file in [*root.glob('profiles/*/basic.ini'),*root.glob('scenes/*.json')]:
        try:
            text = file.read_text(encoding='utf-8-sig',errors='replace')
        except OSError:
            continue
        for m in re.finditer(r'(?:OBSBasic\.(\w+)=)?\{[^{}\n]*\{?[^{}\n]*"key":\s*"OBS_KEY_(F\d+)"[^{}]*\}|\{[^{}]*"key":\s*"OBS_KEY_(F\d+)"[^{}]*\}',text):
            key = m[2] or m[3]
            if key in mine and re.search(r'"control":\s*true',m[0]) and re.search(r'"alt":\s*true',m[0]) and not re.search(r'"shift":\s*true',m[0]):
                does = re.sub(r'(?<=[a-z])(?=[A-Z])',' ',m[1] or 'something').lower()
                found.append(f'{mine[key]} is "{does}"')
    return ', '.join(dict.fromkeys(found))

async def obs():
    """Several rows, because OBS is most of a stream."""
    tools = _obs()
    if not tools:
        return [row('OBS','red','The part for OBS is not loaded.')]
    try:
        now = await asyncio.to_thread(tools.look)
    except tools.Problem as exc:
        return [row('OBS','red',str(exc))]
    scene = now.get('scene') or ''
    out = [row('OBS','yellow' if now.get('live') else 'green','You are LIVE already.' if now.get('live') else f'Connected. Scene now: {scene}.')]
    if re.search(r'privacy|ending soon', scene, re.I):
        out.append(row('Right scene','red', f'OBS shows {scene}. Switch to Starting Soon or Just Chatting before you go live.'))
    else:
        out.append(row('Right scene','green', f'The scene is {scene or "unknown"}. That is fine to start.'))
    there = {s.casefold() for s in tools.scenes}
    import guard
    missing = [n for n in NEED if n.casefold() not in there]
    if missing:
        out.append(row('Scenes','yellow',f'Not there: {", ".join(missing)}.'))
    elif not missing:
        out.append(row('Scenes','green','All required scenes are there.'))
    def more():
        video,stats,special = tools.ask('GetVideoSettings'),tools.ask('GetStats'),tools.ask('GetSpecialInputs')
        muted = {}
        for key,name in special.items():
            if name:
                try:
                    muted[key] = (name,bool(tools.ask('GetInputMute',inputName=name).get('inputMuted')))
                except tools.Problem:
                    pass
        return video,stats,muted
    try:
        video,stats,muted = await asyncio.to_thread(more)
    except tools.Problem as exc:
        return [*out,row('OBS sound and picture','yellow',f'I could not read them. {exc}')]
    desk,mic = [v for k,v in muted.items() if k.startswith('desktop')],[v for k,v in muted.items() if k.startswith('mic')]
    if not desk or all(m for _,m in desk):
        out.append(row('My voice in OBS','red','The desktop sound is '+('muted' if desk else 'missing')+' in OBS, so viewers would not hear me or the game.'))
    else:
        out.append(row('My voice in OBS','green',f'{desk[0][0]} is on.'))
    out.append(row('Your voice in OBS','green',f'{next(n for n,m in mic if not m)} is on.') if any(not m for _,m in mic) else row('Your voice in OBS','yellow','Your microphone is '+('muted' if mic else 'missing')+' in OBS, so viewers would not hear you.'))
    w,h,fps = video.get('outputWidth') or 0,video.get('outputHeight') or 0,(video.get('fpsNumerator') or 0)/(video.get('fpsDenominator') or 1)
    if (w, h) != (1920, 1080):
        out.append(row('Picture size','yellow', f'OBS sends {w} by {h} at {fps:.0f} pictures a second. Set 1920 by 1080: Settings, Video, Output resolution.'))
    else:
        out.append(row('Picture size','green', f'{w} by {h} at {fps:.0f} pictures a second.'))
    free = (stats.get('availableDiskSpace') or 0)/1024
    if free and free<20:
        out.append(row('Recording disk','yellow',f'Only {free:.0f} GB are left where OBS records.'))
    lost,all_ = stats.get('renderSkippedFrames') or 0,stats.get('renderTotalFrames') or 0
    if all_>600 and lost/all_>.02:
        out.append(row('OBS speed','yellow',f'OBS lost {100*lost/all_:.0f} percent of its pictures. Close something heavy.'))
    return out

async def figure():
    """VTube Studio, only as a look. It never starts the program."""
    try:
        import psutil
        names = [(p.info.get('name') or '').lower() for p in psutil.process_iter(['name'])]
        if any('vtube' in n for n in names):
            return row('Maya figure','green','VTube Studio is running. If you use the figure, keep that one window in OBS.')
        return row('Maya figure','yellow','VTube Studio is not running. Start it if the scene uses Maya figure. If you do not use the figure, you can leave this.')
    except Exception:
        return row('Maya figure','yellow','I could not see whether VTube Studio is running. Look yourself if you use Maya figure.')

async def picture():
    import window
    if window.watchers:
        return row('My picture in OBS','green','OBS shows my lines of light'+(' and subtitles.' if window.overlay['subs'] else ', subtitles are off.'))
    return row('My picture in OBS','yellow','OBS does not show my picture right now. That is normal while a scene without me is on.')

async def twitch():
    """The same way in as for the chat: as a guest, only reading."""
    import twitch_chat
    name = getattr(stage.find('maya_vtuber'),'TWITCH_CHANNEL','')
    if not name:
        return row('Twitch chat','red','I do not know your channel.')
    done,began = asyncio.Event(),time.monotonic()
    job = asyncio.ensure_future(twitch_chat.read(name,lambda e:None,done.is_set,lambda t:done.set() if t.startswith('Joined') else None))
    try:
        await asyncio.wait_for(done.wait(),12)
        return row('Twitch chat','green',f'I can read the chat of {name}. It took {time.monotonic()-began:.1f} seconds. I only read, I never write there.')
    except asyncio.TimeoutError:
        return row('Twitch chat','red','I can not reach the Twitch chat. Check the internet.')
    finally:
        job.cancel()

async def safety():
    import guard
    if guard.on:
        return row('Safety keys','red','Privacy is still on, so I say nothing. End it when you are ready.','privacyOff')
    if stage.hushed():
        return row('Safety keys','yellow','I am still silent after a stop. Talk to me once, and I am back.')
    clash = obs_keys()
    if clash:
        return row('Safety keys','red',f'OBS uses my safety keys too: {clash}. One press does both. '+('That can put you LIVE. ' if 'stream' in clash else '')+'In OBS: Settings, Hotkeys, clear those keys.')
    held = [guard.KEYS[k][0] for k in guard.taken]
    if held:
        return row('Safety keys','yellow',f'Another program holds {", ".join(held)}. The buttons in the window still work.')
    if not guard.listening:
        return row('Safety keys','red','The safety keys do not work right now. Restart me before you stream. The buttons in the window still work.')
    return row('Safety keys','green','Quiet: Ctrl+Alt+F9. Microphone off: F10. Emergency stop: F12.')

async def windows():
    import eyes
    seen = await asyncio.to_thread(eyes.windows)
    found = sorted({w.exe.removesuffix('.exe') for w in seen if not w.own and PRIVATE.search(w.exe.removesuffix('.exe')+' '+(getattr(w,'title','') or ''))})
    if found:
        return row('Open windows','yellow',f'Something open looks private, in: {", ".join(found[:6])}. Close it, or show only the game in OBS.')
    return row('Open windows','green','I see no open window that looks private. I can not know them all, so look yourself too.')

async def others():
    import psutil
    import startup
    here = await asyncio.to_thread(startup.others)
    if here:
        return row('Other programs','red',f'{", ".join(n for _,n in here)} is running too. Two of me fight over the microphone. Close one.')
    names = [(p.info['name'] or '').lower() for p in psutil.process_iter(['name'])]
    if names.count('obs64.exe')>1:
        return row('Other programs','red','OBS is open twice. Close one.')
    load,memory = await asyncio.to_thread(psutil.cpu_percent,.5),psutil.virtual_memory()
    free = memory.available/2**30
    if load>85 or free<3:
        return row('Other programs','yellow',f'The PC is busy: processor {load:.0f} percent, {free:.0f} GB of memory free.')
    return row('Other programs','green',f'Nothing is open twice. Processor {load:.0f} percent, {free:.0f} GB of memory free.')

async def disk():
    free = shutil.disk_usage(places.ROOT).free/2**30
    crash = places.LOGS/'last-crash.txt'
    if crash.is_file() and time.time()-crash.stat().st_mtime<2*86400:
        return row('Disk and faults','yellow',f'I stopped by a fault on {time.strftime("%A at %H:%M",time.localtime(crash.stat().st_mtime))}. The details are in Logs.')
    return row('Disk and faults','green' if free>30 else 'yellow' if free>5 else 'red',f'{free:.0f} GB free, and no fault in the last two days.')

async def mode():
    import practice
    if practice.now:
        return row('Mode','red','Practice mode is on. Say: stop practice.')
    if stage.showing():
        return row('Mode','green','My show is running already.')
    return row('Mode','green','No practice is running. My show starts when you say: start co-host.')

CHECKS = dict(Brain=brain,Card=card,Microphone=ears,Voice=voice,OBS=obs,Picture=picture,Figure=figure,Twitch=twitch,Safety=safety,Windows=windows,Others=others,Disk=disk,Mode=mode)
async def run(checks=None,shown=None):
    """All rows. Every check has its own time limit, and one that breaks is a yellow row and stops nothing."""
    global last,_running
    if _running and not _running.done():
        return await asyncio.shield(_running)
    async def one(name,check):
        try:
            got = await asyncio.wait_for(check(),35)
        except Exception as exc:
            activity.event('prepare',name+' / '+type(exc).__name__)
            red = name in ('Brain','Twitch','OBS')
            got = row(name,'red' if red else 'yellow','My brain does not answer. Is Ollama running?' if name=='Brain' else f'This could not be checked ({type(exc).__name__}), so look yourself.','brain' if name=='Brain' else '')
        return got if isinstance(got,list) else [got]
    async def every():
        global last
        groups = await asyncio.gather(*(one(n,c) for n,c in (checks or CHECKS).items()))
        rows = [r for g in groups for r in g]
        last = dict(rows=rows,at=time.strftime('%H:%M'),state='red' if any(r['state']=='red' for r in rows) else 'yellow' if any(r['state']=='yellow' for r in rows) else 'green')
        return last
    _running = asyncio.ensure_future(every())
    return await asyncio.shield(_running)

def say(result):
    import guard
    if guard.on:                 # then OBS is hidden and muted on purpose, and every other fault only comes from that
        return 'Privacy is still on, so OBS is hidden and muted. End privacy first, then ask me again.'
    red,yellow = ([r for r in result['rows'] if r['state']==s] for s in ('red','yellow'))
    if red:
        return f'Not ready yet. {"One thing" if len(red)==1 else f"{len(red)} things"} must be fixed first. {red[0]["name"]}: {re.split(r"(?<=[.!?]) ",red[0]["text"])[0]}'
    if yellow:
        return f'Nothing stops you. {"One thing is" if len(yellow)==1 else f"{len(yellow)} things are"} worth a look: {", ".join(r["name"].lower() for r in yellow)}. You start the stream yourself in OBS.'
    return 'Everything that I can check is green. You start the stream yourself in OBS.'

def text(result):
    mark = dict(green='OK',yellow='LOOK',red='FIX')
    return '\n'.join([f'Prepare for stream, {result["at"]}',*(f'{mark[r["state"]]}  {r["name"]}: {r["text"]}' for s in ('red','yellow','green') for r in result['rows'] if r['state']==s)])

async def repair(what,session):
    """Only these, and only after a click."""
    if what=='mic':
        await session.receive('micSet',True)
    elif what=='voice':
        await session.receive('outputSet',True)
    elif what=='privacyOff':
        await session.privacy(False)
    elif what in ('room','brain'):
        from Brain import rescue
        import brains
        rescue.last = -1e9
        await rescue.free(_ollama(),brains.model())
        if what=='room':
            import aiohttp
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=8)) as s:
                async with s.get(_ollama()+'/api/ps') as r:
                    there = [m['name'] for m in (await r.json()).get('models') or []]
                for n in there:
                    if n.removesuffix(':latest')!=brains.model().removesuffix(':latest'):
                        async with s.post(_ollama()+'/api/generate',json=dict(model=n,keep_alive=0)) as r:
                            await r.read()
