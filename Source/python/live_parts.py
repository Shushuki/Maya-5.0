"""The parts of Maya for the Live Control Center: how each one really is, how to begin only that one again, and who does it by himself when it breaks. Made on 2 January 2027.

A part is green only when it did its work just now or answers now. That its program exists is not enough. What nobody can know is grey and says so.
Most parts already look after themselves, and that stays: TikTok and Twitch connect again, a turn of her show that hangs is ended (live_care.guarded), the window that reads nothing is left out.
Here is only what nobody did: the brain program that is gone, her voice Lumi Spark that fell out, and the ears that gave up. Each one is tried a few times with longer and longer breaks, and then left alone.
Nothing in here speaks, begins a stream, or switches off a mute, a pause or the emergency stop.
"""
import asyncio
import json
import os
import re
import sys
import time
import activity
import places

began = time.time()
GREEN,BLUE,YELLOW,RED,OFF = 'green','blue','yellow','red','off'
rows = {}                        # {part: what is known about it}
def _row(id):
    return rows.setdefault(id,dict(state=OFF,text='Not looked at yet.',good=0,again=0,error='',tries=0,next=0.,since=time.time()))
def _find(name):
    import stage
    return stage.find(name)
def fault(where,exc):
    """stage.problem tells every fault, only its kind."""
    import live_update
    import traceback
    files = [os.path.basename(f.filename) for f in traceback.extract_tb(getattr(exc,'__traceback__',None))][::-1]
    for id,names in live_update.PARTS:
        if any(f in names for f in files[:1]):
            _row(id)['error'] = f'{time.strftime("%H:%M")} {type(exc).__name__}'
    return live_update.problem(exc)

# ---- how is it ----

async def _brain():
    import aiohttp
    from config import URL
    import brains
    began = time.monotonic()
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=4)) as client:
            async with client.get(URL+'/api/ps') as r:
                models = (await r.json())['models']
    except Exception:
        return RED,'Ollama, the program with her brain, does not answer.'
    name = brains.tagged(brains.model())
    short = name.rsplit('/',1)[-1]
    took = round((time.monotonic()-began)*1000)
    row = next((m for m in models if m.get('name')==name),None)
    if not row:
        return YELLOW,f'Ollama answers in {took} ms, but {short} is not loaded. The first answer takes longer.'
    size,card = row.get('size') or 0,row.get('size_vram') or 0
    if size and card<size*.95:
        return YELLOW,f'{short} is only to {100*card//size} % on the graphics card, so she is slow.'
    return GREEN,f'{short} is loaded, {card/2**30:.1f} GB on the graphics card. Ollama answers in {took} ms.'
def _voice():
    import lumi_voice
    switch = _find('lumi_switch')
    want = switch.chosen()=='lumi' if switch else False
    if lumi_voice.state=='ready':
        proc = getattr(lumi_voice.engine,'proc',None)
        if proc is None or proc.poll() is not None:
            return RED,'Lumi Spark says that it is on, but its program is gone.'
        if lumi_voice.misses:
            return YELLOW,f'Lumi Spark missed {lumi_voice.misses} lines in a row.'
        return GREEN,'Lumi Spark is on.'
    if lumi_voice.state=='loading':
        return BLUE,'Lumi Spark is loading. Until then she has her normal voice.'
    if want:
        return YELLOW,'Lumi Spark is not running, so she has her normal voice.'
    return GREEN if any(hasattr(sys.modules.get(n),'sound') for n in ('_maya_kv_direct','jarvis_plugin_kokoro_voice')) else OFF,'Her normal voice. Lumi Spark was not chosen.'
def _sound():
    import stage
    sess = stage.session()
    if not sess:
        return OFF,'Her window is closed.'
    if 'sound' in getattr(sess.voice,'lost',()):
        return RED,'The loudspeaker or headset is gone. She keeps looking for it.'
    if not sess.voice.output:
        return OFF,'You switched her voice off.'
    import speech_gate
    return GREEN,'She is speaking.' if speech_gate.now is not None else 'Ready.'
def _ears():
    import live
    import stage
    sess = stage.session()
    if not sess:
        return OFF,'Her window is closed.'
    if not sess.voice.enabled:
        return OFF,'You switched her ears off.'
    if 'microphone' in getattr(sess.voice,'lost',()):
        return RED,'The microphone is gone. She keeps looking for it.'
    one = live._engine
    if one and one.process.poll() is None:
        return GREEN,'She listens, with quick hearing.'
    return (YELLOW,'She listens, but the quick hearing stopped. The careful one does the work.') if live._tries>=3 else (GREEN,'She listens.')
def _twitch():
    import stage
    import twitch_chat
    if stage.showing() not in ('cohost','twitch'):
        return OFF,'No Twitch show is running.'
    return (GREEN,f'She has been in the chat for {_long(time.time()-twitch_chat.joined)}.') if twitch_chat.joined else (YELLOW,'No line to the Twitch chat. She tries again by herself.')
def _tiktok():
    import stage
    tik = _find('maya_tiktok_host')
    if stage.showing()!='tiktok' or not tik:
        return OFF,'She is not on TikTok.'
    feed = tik.FEED
    if feed and feed.state=='live':
        ago = time.monotonic()-feed.last_packet if feed.last_packet else None
        return GREEN,f'Connected, {"through TikFinity" if feed.source=="TikFinity" else "directly"}.'+(f' The last event came {_long(ago)} ago.' if ago is not None else '')
    return YELLOW,(feed.note if feed else '')[:160] or 'No line to TikTok. She tries again by herself.'
def _obs():
    obs = _find('obs_tools')
    if not obs:
        return OFF,'Not there.'
    s = obs.status
    return (GREEN,f'Connected. Scene: {str(s.get("scene",""))[:40]}.'+(' It is streaming.' if s.get('live') else '')) if s.get('on') else (OFF,'OBS is not open, or does not let her in.')
def _avatar():
    body = _find('maya_vtuber')
    v = body._VTS if body else {}
    if not v.get('connected'):
        return OFF,'VTube Studio is not open, or did not allow her yet.'
    return (YELLOW,'VTube Studio refuses something: '+v['error'][:120]) if v.get('error') else (GREEN,f'She moves {v.get("model") or "the model"}.')
def _show():
    import live_care
    import stage
    show = stage.showing()
    if not show:
        return OFF,'No show is running.'
    if stage.hushed():
        return OFF,'You stopped her. She stays silent until you say something.'
    body = _find('maya_vtuber')
    if getattr(body,'_CHAT_MUTED',False):
        return OFF,'You paused her chat.'
    told = live_care.health.told()
    if told['why'] and told['since']>60:
        return YELLOW,f'Quiet for {_long(told["since"])}: {told["why"]}.'
    return GREEN,f'{stage.SHOWS[show][0].upper()+stage.SHOWS[show][1:]} runs. Now: {told["phase"].lower()}.'+(f' {told["freed"]} turns that hung were ended.' if told['freed'] else '')
def _person():
    from Brain import personality,play,six
    six.who().format(where='')
    play.examples()
    return GREEN,('Maya 6.1' if six.one() else 'Maya 6.0' if six.on() else 'The Maya before 6')+f', preset {personality._now.get("name") or "usual"}.'
def _memory():
    from Brain import growth,life
    life.book()
    return GREEN,f'What she learned is version {growth.state()["version"]}. {len(life.every())} things in her own life.'
def _learning():
    learn = _find('maya_self_learning')
    if not learn:
        return OFF,'Not there.'
    if not learn.running():
        return OFF,'Nothing is being trained.'
    place = learn.folder()/'status.json'
    age = time.time()-place.stat().st_mtime if place.is_file() else 0
    return (YELLOW,f'A training runs, but it told nothing for {_long(age)}.') if age>600 else (GREEN,'A training runs.')
def _window():
    import window
    if not window.page:
        return OFF,'Her window is closed.'
    return (YELLOW,'The window does not read at the moment. She goes on without it.') if getattr(window.page,'deaf',False) else (GREEN,'Open.')
def _plugins():
    import registry
    n = sum(k.startswith('jarvis_plugin_') for k in sys.modules)
    return GREEN,f'{n} plugins with {len(registry.tools)} tools.'
def _updates():
    import live_update
    if not live_update.base:
        return YELLOW,'She is still reading her own files.'
    return (GREEN,f'Knows {len(live_update.base)} files that run.') if live_update._job and not live_update._job.done() else (RED,'It does not look for updates any more.')
def _long(s):
    s = int(s)
    return f'{s} s' if s<90 else f'{s//60} min' if s<5400 else f'{s//3600} h {s%3600//60} min'

# ---- begin one again ----

async def _again_brain():
    """Opens Ollama when it is gone, and loads her brain again."""
    import startup
    import stage
    from config import URL
    if not await asyncio.to_thread(startup.ollama,URL):
        import subprocess
        from pathlib import Path
        app = Path(os.environ.get('LOCALAPPDATA',''))/'Programs'/'Ollama'/'ollama app.exe'
        if not app.is_file():
            return False,'I did not find Ollama on this PC.'
        subprocess.Popen([str(app)],creationflags=getattr(subprocess,'DETACHED_PROCESS',0))
        if not await asyncio.to_thread(startup.ollama,URL,25):
            return False,'Ollama did not answer within 25 seconds.'
    stage.warm()
    return True,'Her brain answers again. It loads in the background.'
async def _again_voice():
    """Only Lumi Spark. While it loads she has her normal voice, so she is never without one. Nothing that was said before is said again."""
    import lumi_voice
    switch = _find('lumi_switch')
    if not switch or switch.chosen()!='lumi':
        return False,'Lumi Spark was not chosen, and her normal voice has nothing to begin again.'
    await asyncio.to_thread(lumi_voice.end)
    lumi_voice.hello = False                     # no word about it to anybody
    why = await asyncio.to_thread(lumi_voice.begin)
    if why and why!='on':
        return False,why
    for _ in range(240):
        await asyncio.sleep(.5)
        if lumi_voice.state=='ready':
            return True,'Lumi Spark is back.'
        if lumi_voice.state=='off':
            return False,'Lumi Spark did not start. She has her normal voice.'
    return False,'Lumi Spark takes too long. She has her normal voice until it is there.'
async def _again_ears():
    import live
    old,live._engine,live._tries = live._engine,None,0
    if old:
        await asyncio.to_thread(old.close)
    new = await asyncio.to_thread(live.engine)
    return (True,'The quick hearing begins again.') if new else (False,'The quick hearing did not start. The careful one goes on.')
async def _again_twitch():
    import twitch_chat
    return (True,'The line to Twitch is made anew. Old messages are not answered again.') if twitch_chat.again() else (False,'There is no line to Twitch now. Nothing to make anew.')
async def _again_tiktok():
    tik = _find('maya_tiktok_host')
    feed = tik.FEED if tik else None
    if not feed:
        return False,'She is not on TikTok.'
    feed.again()
    return True,'The line to TikTok is made anew. Gifts and messages that she knows are not taken twice.'
async def _again_obs():
    obs = _find('obs_tools')
    await asyncio.to_thread(obs.hang_up)
    await obs.refresh()
    return bool(obs.status.get('on')),'OBS is connected again.' if obs.status.get('on') else 'OBS does not answer. Is it open?'
async def _again_avatar():
    _find('maya_vtuber')._VTS['again'] = True
    return True,'The line to VTube Studio is made anew.'
async def _again_person():
    """Reads what Robin chose and what she learned from the disk again. Her mood and the talk stay."""
    from Brain import growth,life
    growth.reload()
    life.reload()
    return True,'Her settings, her own life and what she learned are read again. The talk goes on.'
async def _again_learning():
    learn = _find('maya_self_learning')
    if not learn or not learn.running():
        return False,'No training is running.'
    return True,str(learn.self_learning('stop'))
async def _again_window():
    import live_update
    if not live_update.tell:
        return False,'Her window is closed.'
    live_update.tell('','page')
    return True,'The window loads again.'

def _play(name):
    return __import__('sys').modules.get(name)
def _maker():
    m = _play('play_maker')
    if not m:
        return OFF,'Not used yet.'
    if m.busy():
        return GREEN,f'{m.job.phase}.'
    return (YELLOW,f'The last one did not work: {m.job.why}') if m.job and m.job.why and m.job.phase=='It did not work' else (GREEN,'Ready. Nothing is being built.')
async def _again_maker():
    m = _play('play_maker')
    return (True,'The building is stopped.') if m and m.stop('Begun again.') else (False,'Nothing is being built.')
def _boxes():
    s = _play('play_server')
    if not s or not s.server:
        return (RED,'The closed box did not open. Previews do not work.') if s and _play('playground') and _play('playground')._job else (OFF,'Not open yet.')
    seen = s.seen()
    return GREEN,(f'On the stream: {s.now["title"]}.' if s.now['on'] else 'Nothing is shown.')+(' OBS or LIVE Studio is looking.' if {'wide','tall'}&set(seen) else ' Nobody looks at the presentation now.')
async def _again_boxes():
    s = _play('play_server')
    if not s:
        return False,'It is not open yet.'
    await asyncio.to_thread(s.close)
    return (True,'The closed box is open again, and the presentation is empty.') if s.open_() else (False,'It could not be opened.')
def _finder():
    f = _play('play_find')
    return (OFF,'Not used yet.') if not f else (GREEN,f'Looking up: {f.working}.' if f.working else f'{len(f.finds)} finds are kept.')
def _dc():
    d = _play('play_discord')
    if not d or d.state['now']=='off':
        return OFF,'Not connected.'
    return {'on':(GREEN,f'Connected as {d.state["name"]}.'),'connecting':(YELLOW,'Connecting. '+d.state['why'])}.get(d.state['now'],(RED,d.state['why']))
async def _again_dc():
    d = _play('play_discord')
    return (True,'The line to Discord is made anew. Nothing is answered twice.') if d and d.again() else (False,'Discord is not connected.')

# id, name, what it is, how it is, begin again, what that interrupts
PARTS = (
    ('brain','Brain','Ollama and the model that thinks',_brain,_again_brain,'She does not think for some seconds. Chat is still read.'),
    ('personality','Personality','Who she is, her humour and playing along',_person,_again_person,'Nothing. Her mood and the talk stay.'),
    ('show','Show and conversation','Who she answers, hosting alone, activities',_show,None,''),
    ('memory','Memory and her own life','What she learned and tells about herself',_memory,_again_person,'Nothing.'),
    ('voice','Voice','Lumi Spark, and her normal voice behind it',_voice,_again_voice,'She has her normal voice for about half a minute.'),
    ('sound','Sound','The way to your headset and the stream',_sound,None,''),
    ('ears','Ears','Microphone and understanding you',_ears,_again_ears,'For some seconds only the careful, slower hearing works.'),
    ('twitch','Twitch','The line to the chat',_twitch,_again_twitch,'A few seconds without Twitch chat.'),
    ('tiktok','TikTok','The line to your live',_tiktok,_again_tiktok,'Some seconds without TikTok events.'),
    ('obs','OBS','Scenes, subtitles, live or not',_obs,_again_obs,'Nothing in the stream. Only her line to OBS.'),
    ('avatar','Avatar','VTube Studio',_avatar,_again_avatar,'Her face rests for a second.'),
    ('learning','Learning and training','Practice without viewers',_learning,_again_learning,'Stops the training that runs. What was ready is kept.'),
    ('window','Window','What you see now',_window,_again_window,'The window is gone for about two seconds. She goes on.'),
    ('maker','Building','Websites, games and quizzes that she makes',_maker,_again_maker,'Stops what is being built. What is kept stays.'),
    ('boxes','Closed box and presentation','Previews, and the picture for OBS and TikTok',_boxes,_again_boxes,'The presentation is empty afterwards.'),
    ('finder','Discovery','Wikipedia and free pictures',_finder,None,''),
    ('discord','Discord','Her own bot account',_dc,_again_dc,'Some seconds without Discord.'),
    ('plugins','Plugins','Tools and small helpers',_plugins,None,''),
    ('updates','Live updates','This page',_updates,None,''))
BY = {p[0]:p for p in PARTS}
def join(id,name,text,look,again=None,stops=''):
    """One more part, from sections.py. With the same id it takes the place of the old one."""
    global PARTS
    leave(id)
    PARTS = (*PARTS,(id,name,text,look,again,stops))
    BY[id] = PARTS[-1]
def leave(id):
    global PARTS
    PARTS = tuple(p for p in PARTS if p[0]!=id)
    BY.pop(id,None)
    rows.pop(id,None)
async def look(ids=None):
    """Asks every part how it is."""
    async def one(p):
        row = _row(p[0])
        try:
            got = p[3]()
            state,text = await asyncio.wait_for(got,8) if asyncio.iscoroutine(got) else got
        except Exception as exc:
            state,text = RED,f'It could not be asked: {type(exc).__name__}.'
            row['error'] = f'{time.strftime("%H:%M")} {type(exc).__name__}'
        if state!=row['state']:
            row['since'] = time.time()
        row.update(state=state,text=text,at=time.time())
        if state==GREEN:
            row['good'] = time.time()
    await asyncio.gather(*(one(p) for p in PARTS if ids is None or p[0] in ids))
    return rows
_busy = set()
async def again(id,asked=True):
    """Begins one part again. Everything else goes on. (worked, a sentence)"""
    p = BY.get(id)
    if not p or not p[4]:
        return False,'This part can not begin again by itself.'
    if id in _busy:
        return False,'That is being done already.'
    _busy.add(id)
    row = _row(id)
    try:
        good,text = await p[4]()
    except Exception as exc:
        good,text = False,f'That did not work: {type(exc).__name__}.'
    finally:
        _busy.discard(id)
    row['again'] += 1
    if asked:
        row['tries'],row['next'] = 0,0.
    activity.event('part',f'{id} / '+('again' if good else 'did not begin again'))
    await look([id])
    return good,text

# ---- by itself ----

MOST,BREAKS = 3,(20,90,300)      # tries, and the seconds before each one
healed = []                      # [(when, part, a sentence)]
def _needs(id):
    """Is it really broken, and may somebody repair it now? A pause, a mute or a stop of Robin is no fault."""
    import team
    row = rows.get(id,{})
    if id=='brain':
        return row.get('state')==RED
    if id=='voice':
        import lumi_voice
        switch = _find('lumi_switch')
        return bool(switch and switch.chosen()=='lumi' and not team.gaming and (row.get('state')==RED or lumi_voice.state=='off' and getattr(switch,'_back',None) is not None and switch._back.done()))
    if id=='ears':
        return row.get('state')==YELLOW
    return False
async def heal():
    """One look at the three. True when something was done."""
    import live_update
    done = False
    for id in ('brain','voice','ears'):
        row = _row(id)
        if not _needs(id):
            if row['tries'] and time.time()-row['since']>600:
                row['tries'] = 0                 # it held, so the next fault begins from the front
            row['next'] = 0. if not row['tries'] else row['next']
            continue
        if row['tries']>=MOST:
            continue                             # left alone. Robin can still click
        if not row['next']:
            row['next'] = time.monotonic()+BREAKS[row['tries']]
            continue
        if time.monotonic()<row['next']:
            continue
        row['tries'] += 1
        row['next'] = 0.
        good,text = await again(id,False)
        healed.append((time.time(),id,text))
        del healed[:-30]
        live_update.say(f'{BY[id][1]}: {text}'+('' if good or row['tries']<MOST else ' I leave it alone now. You can try it in the Live Control Center.'),'ok' if good else 'bad')
        done = True
    return done
_job = None
async def _run():
    import live_update
    step = 0
    while True:
        try:
            await look(None if step%3==0 else ['brain','voice','ears','show'])
            if live_update.settings()['heal']:
                await heal()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            activity.event('parts',type(exc).__name__)
        step += 1
        await asyncio.sleep(10)
def start():
    global _job
    if _job is None or _job.done():
        _job = asyncio.get_running_loop().create_task(_run())

# ---- the page ----

_top = dict(ram=0.,vram=0.)
def numbers():
    """Only what was measured. What nobody measured is None, and the page says so."""
    import desk
    import psutil
    import stage
    import threading
    s = desk.stats
    me = psutil.Process()
    mine = me.memory_info().rss/2**30
    _top['ram'],_top['vram'] = max(_top['ram'],mine),max(_top['vram'],s.get('vram') or 0)
    told = desk.clock.told()
    body = _find('maya_vtuber')
    line = getattr(body,'_CHAT_BUFFER',None)
    try:
        tasks = len(asyncio.all_tasks())
    except RuntimeError:
        tasks = None
    show = stage._show if stage.showing() else None
    import live_care
    return dict(up=round(time.time()-began),show=round(time.monotonic()-show.since) if show else None,cpu=s.get('cpu'),ram=s.get('ram'),ram_total=s.get('ram_total'),gpu=s.get('gpu'),vram=s.get('vram'),vram_total=s.get('vram_total'),temp=s.get('temp'),mine=round(mine,2),mine_top=round(_top['ram'],2),vram_top=round(_top['vram'],1) or None,
        first=(told.get('token') or {}).get('middle'),sound=(told.get('sound') or {}).get('middle'),answers=(told.get('sound') or {}).get('of'),queue=len(line.rows) if line is not None else None,threads=threading.active_count(),tasks=tasks,
        answered=desk.counts.get('answered',0),skipped=desk.counts.get('skipped',0),lost=live_care.health.dropped,faults=sum(desk.faults.values()),silence=round(desk.clock.silence) if desk.clock.silence else None)
def page():
    import live_update as u
    import brains
    import lumi_voice
    import stage
    hist = u.history()
    good = next((r for r in reversed(hist) if r['state']=='done'),None)
    build = u._read(u.BUILD,{})
    return dict(version=u.VERSION,build=str(build.get('commit',''))[:10],branch=build.get('branch',''),settings=u.settings(),modes=[dict(id=k,name=v[0],text=v[1]) for k,v in u.MODES.items()],
        mode=stage.SHOWS.get(stage.showing(),'') or 'No show',live=bool(stage.live()),brain=brains.model().rsplit('/',1)[-1],voice='Lumi Spark' if lumi_voice.state=='ready' else 'Normal voice',numbers=numbers(),
        parts=[dict(id=i,name=n,text=t,**{k:_row(i)[k] for k in ('state','again','error','good','tries')},says=_row(i)['text'],can=bool(a),stops=s,now=i in _busy) for i,n,t,_,a,s in PARTS],
        updates=[x.row() for x in sorted(u.waiting.values(),key=lambda x:x.at)],bad=[dict(name=k,why=v) for k,v in u._bad.items()],busy=u._one.locked(),
        next=[dict(id=p.name,title=u._read(p/'update.json',{}).get('title','Update')) for p in u.NEXT.iterdir() if (p/'update.json').is_file()] if u.NEXT.is_dir() else [],
        history=[dict(r,files=r['files'][:40],count=len(r['files']),can=r['state']=='done' and bool(r.get('point')) and (u.POINTS/r['point']).is_dir() and not any(h['state']=='back' and h.get('point')==r.get('point') for h in hist)) for r in hist[::-1][:40]],
        last=dict(title=good['title'],at=good['at']) if good else None,healed=[dict(at=a,part=BY[i][1],text=t) for a,i,t in healed[::-1][:12]],folder=str(u.INBOX),keeper=u.can_again(),again=u.again or '')
def report():
    """For Claude or ChatGPT. No words of anybody, no names, no keys, no folders of Robin."""
    import platform
    import stage
    d = page()
    d.pop('folder')
    d['settings'] = {k:v for k,v in d['settings'].items() if k!='repo'}
    d['python'],d['system'] = platform.python_version(),platform.platform()
    d['faults'] = dict(__import__('desk').faults)
    d['events'] = [dict(zip(('at','tool','event','ms'),r)) for r in activity.recent()[:200] if r[1] in ('stage','live update','parts','part','tiktok_health','voice','obs','guard','desk','brain','graphics card','window','session')]
    text = json.dumps(d,ensure_ascii=False,indent=1,default=str)
    from pathlib import Path
    for secret in {str(Path.home()),str(Path.home()).replace('\\','\\\\'),Path.home().name}:
        if len(secret)>2:
            text = text.replace(secret,'…')
    text = re.sub(r'[\w.+-]+@[\w-]+\.[\w.]+|\b(?:gh[pousr]_|sk-|oauth:)[\w-]+','…',text)
    to = places.OUTPUT/f'Maya diagnostic report {time.strftime("%Y-%m-%d %H-%M")}.json'
    to.parent.mkdir(parents=True,exist_ok=True)
    to.write_text(text,'utf-8')
    return to
async def panel(data=None):
    """A click on the page. Only main.py calls this, for the window on this PC."""
    import live_update as u
    said = ''
    if isinstance(data,dict) and len(data)==1:
        (key,value), = data.items()
        if key=='do':
            if value=='scan':
                await asyncio.to_thread(u.scan,True)
                said = f'{len(u.waiting)} update{"" if len(u.waiting)==1 else "s"} there.' if u.waiting else 'Nothing is new.'
                _spawn(check_all())
            elif value=='github':
                said = await asyncio.to_thread(u.github)
                _spawn(check_all())
            elif value in ('safe','all'):
                said = await every(value=='all')
            elif value=='health':
                await look()
                bad = [p[1] for p in PARTS if rows[p[0]]['state'] in (RED,YELLOW)]
                said = 'All parts that are on work.' if not bad else 'Look at: '+', '.join(bad)+'.'
            elif value=='undo':
                said = await u.undo()
            elif value=='report':
                said = f'Saved as {report().name} in Data, output. No words of viewers and no keys are in it.'
            elif value=='restart' and u.can_again():
                u.leave()
                said = 'I start again. Her window comes back by itself.'
            elif value=='restart_later' and u.can_again():
                u.again = None if u.again=='stream' else 'stream'
                said = 'I start again when no show has run for a minute.' if u.again else 'I do not start again.'
            elif value in ('restart','restart_later'):
                said = 'She was not started with "Start Maya 5.0.bat" of this version, so nobody could open her again. Close and open her yourself.'
        elif key=='apply' and isinstance(value,str):
            _spawn(u.apply(value,True))
            said = 'I take it at the next good moment.'
        elif key=='check' and isinstance(value,str) and value in u.waiting:
            _spawn(asyncio.to_thread(u.judge,u.waiting[value]))
        elif key=='undo' and isinstance(value,str):
            said = await u.undo(value)
        elif key=='again' and isinstance(value,str):
            _spawn(_tell_again(value))
            said = 'A moment.'
        elif key=='test' and value in BY:
            await look([value])
            said = f'{BY[value][1]}: {rows[value]["text"]}'
        elif key=='mode' or key in u.USUAL:
            said = 'Saved.' if u.choose(key,value) else 'That is not possible.'
    return dict(page(),said=said)
async def check_all():
    import live_update as u
    for x in list(u.waiting.values()):
        if x.state=='found':
            await asyncio.to_thread(u.judge,x)
    if u.tell:
        u.tell('','look')
async def every(all_=False):
    """The safe ones, or also those for which one part begins again. What needs a start of Maya is put down for it with "all"."""
    import live_update as u
    await asyncio.to_thread(u.scan,u.settings()['local'])
    out = []
    for x in sorted(u.waiting.values(),key=lambda x:x.at):
        if x.state=='found':
            await asyncio.to_thread(u.judge,x)
        if x.state=='ready' and (all_ or x.level<4) or x.state=='next' and all_:
            out.append(await u.apply(x.id,True))
    left = [x for x in u.waiting.values() if x.state in ('ready','next')]
    return ' '.join(out) if out else 'One of them needs a part or Maya to begin again. Look at it first.' if left else 'There is nothing that can be taken now.'
async def _tell_again(id):
    import live_update
    good,text = await again(id)
    live_update.say(text,'ok' if good else 'bad')
_jobs = set()
def _spawn(work):
    job = asyncio.ensure_future(work)
    _jobs.add(job)
    job.add_done_callback(_jobs.discard)
