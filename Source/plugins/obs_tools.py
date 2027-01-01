"""OBS Studio through its own WebSocket server: recording, going live, scenes, replays and sound sources.

Going live and ending a live always ask first. Everything else can be undone, so it happens at once. When OBS is not open, he only says so.
"""
import asyncio
import re
import threading
import time
from difflib import SequenceMatcher
from importlib.util import find_spec
import activity
import config
from registry import jarvis_tool,schema

NOT_THERE = 'OBS is not connected. Open OBS, and check under Tools, WebSocket Server Settings, that the server is on.'
SETUP = 'Run OBS-Setup.cmd once. Then I can control OBS.'
NAME = dict(type='string',minLength=1,maxLength=100)
status = dict(on=False)          # what the page shows
emit = None                      # shows it on the page
scenes,inputs = [],[]            # names as OBS spelled them last time, so a sentence can be checked without asking OBS
_client = None
_seen_live = False               # OBS was streaming when it was last seen
_seen_recording = False          # the same for a recording
_screen = None                   # does the scene that is on show the screen, or Maya's window? None: not known
_lock = threading.Lock()

class Problem(RuntimeError):
    """A sentence for the user."""
class Refused(Problem):
    """OBS is there, but did not want to do this. code: OBS's own number."""
    def __init__(self,code,text):
        super().__init__(text)
        self.code = code

# ---- the line to OBS ----

def connect():
    global _client
    if _client:
        return _client
    if not find_spec('obsws_python'):
        raise Problem(SETUP)
    import logging
    logging.getLogger('obsws_python').setLevel(logging.CRITICAL)      # OBS that is closed is nothing for the console
    import obsws_python
    host,port,password = config.obs()
    try:
        _client = obsws_python.ReqClient(host=host,port=port,password=password,timeout=3)
    except Exception as exc:
        text = f'{type(exc).__name__} {exc}'
        activity.event('obs','no connection / '+type(exc).__name__)
        if re.search(r'auth|password|identif|4009',text,re.I):
            raise Problem('OBS does not accept my password. Run OBS-Setup.cmd and paste the one from Tools, WebSocket Server Settings, Show Connect Info.') from None
        raise Problem(NOT_THERE) from None
    return _client

def hang_up():
    global _client
    old,_client = _client,None
    if old:
        try:
            old.disconnect()
        except Exception:
            pass

def ask(request,again=True,**data):
    """One request. Returns OBS's answer as a dict. A line that broke, because OBS was started again, is made anew once."""
    with _lock:
        fresh = _client is None
        cl = connect()
        try:
            return cl.send(request,data or None,raw=True) or {}
        except Exception as exc:
            code = getattr(exc,'code',None)
            if isinstance(code,int):
                raise Refused(code,'OBS did not do that.') from None
            hang_up()
            if fresh or not again or not request.startswith(('Get','Set')):
                # "Start" is not sent twice: the first one may have arrived.
                raise Problem(NOT_THERE) from None
    return ask(request,False,**data)

def look():
    """The state of OBS for the badges, and the names that can be asked for."""
    now = dict(on=True)
    stream,record = ask('GetStreamStatus'),ask('GetRecordStatus')
    now.update(live=bool(stream.get('outputActive')),recording=bool(record.get('outputActive')),paused=bool(record.get('outputPaused')))
    found = ask('GetSceneList')
    scenes[:] = [s['sceneName'] for s in reversed(found.get('scenes') or []) if s.get('sceneName')]       # OBS gives the lowest one first
    now['scene'] = found.get('currentProgramSceneName') or ''
    inputs[:] = [i['inputName'] for i in ask('GetInputList').get('inputs') or [] if i.get('inputName')]
    mic = microphone()
    try:
        now['muted'] = bool(mic) and bool(ask('GetInputMute',inputName=mic).get('inputMuted'))
    except Refused:
        now['muted'] = False
    return now

def on_air():
    """Is OBS streaming, as far as is known? Instant. A line that broke during a stream is no proof that the stream ended."""
    return bool(status.get('live') or _seen_live)

def recording():
    """The same for a recording."""
    return bool(status.get('recording') or _seen_recording)

def shows_screen():
    """Could viewers read what stands on the screen? What is not known during a stream counts as yes."""
    return bool(_screen) or _screen is None and (on_air() or recording())
def _captures(scene,deep=0):
    """Is a picture of the screen, or of a browser window like Maya's, in this scene, also inside another scene or a group?"""
    for row in ask('GetGroupSceneItemList' if deep<0 else 'GetSceneItemList',sceneName=scene).get('sceneItems') or []:
        if row.get('sceneItemEnabled') is False:
            continue
        kind,name = str(row.get('inputKind') or ''),row.get('sourceName') or ''
        if 'monitor_capture' in kind or 'screen_capture' in kind or 'display_capture' in kind:
            return True
        if 'window_capture' in kind and re.search(r'chrome|msedge|maya',str((ask('GetInputSettings',inputName=name).get('inputSettings') or {}).get('window') or 'maya'),re.I):
            return True
        if not kind and name and (abs(deep)>4 or _captures(name,-abs(deep)-1 if row.get('isGroup') else abs(deep)+1)):
            return True
    return False

def screen_now():
    """The same, asked at this moment."""
    return _captures(ask('GetCurrentProgramScene').get('currentProgramSceneName') or '')

_drawn = False                  # her picture in OBS was loaded again since Maya started
def draw_again():
    """OBS keeps an empty picture when it was opened before Maya. Her own browser sources load their page once more, nothing else does."""
    mine = re.compile(rf'^http://(?:127\.0\.0\.1|localhost):{config.PORT}/\?(?:.*&)?view=obs(?:&|$)')
    for row in ask('GetInputList',inputKind='browser_source').get('inputs') or []:
        name = row.get('inputName') or ''
        if name and mine.match(str((ask('GetInputSettings',inputName=name).get('inputSettings') or {}).get('url') or '')):
            ask('PressInputPropertiesButton',inputName=name,propertyName='refreshnocache')

async def refresh():
    """Look again, and tell the page when something changed."""
    global status,_seen_live,_seen_recording,_screen,_drawn
    try:
        now = await asyncio.to_thread(look)
        _seen_live,_seen_recording = bool(now.get('live')),bool(now.get('recording'))
        if not _drawn and now.get('on'):
            _drawn = True
            try:
                await asyncio.to_thread(draw_again)
            except Exception as exc:
                activity.event('obs','her picture was not loaded again / '+type(exc).__name__)
        if _seen_live or _seen_recording:
            try:
                _screen = await asyncio.to_thread(_captures,now.get('scene') or '')
            except Exception:
                _screen = None
            if _screen is not False:
                import quiet_answer
                await quiet_answer.take_away()
        else:
            _screen = None
    except Problem:
        now = dict(on=False)
        if _seen_live or _seen_recording:
            still = await asyncio.to_thread(there)       # only when OBS is closed, the stream is surely over
            _seen_live,_seen_recording = _seen_live and still,_seen_recording and still
    if now!=status:
        began = any(now.get(k) and not status.get(k) for k in ('live','recording'))
        status = now
        if began:
            import discreet
            discreet.went_public()
        if emit:
            await emit('obs',now)
    return now

def there():
    """Is OBS open on this PC? Only then a connection is tried, so nothing knocks in vain all evening."""
    if config.obs()[0]!='127.0.0.1':
        return True
    import psutil
    return any((p.info['name'] or '').lower() in ('obs64.exe','obs32.exe','obs.exe','obs') for p in psutil.process_iter(['name']))

async def watch():
    """Runs with the page: finds OBS when it opens, and keeps the badges right."""
    if emit:
        await emit('obs',status)
    if not find_spec('obsws_python'):
        return
    while True:
        try:
            if status['on'] or _seen_live or await asyncio.to_thread(there):
                await refresh()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            activity.event('obs','looking failed / '+type(exc).__name__)
        await asyncio.sleep(3 if status['on'] else 12)

# ---- names ----

def flat(text):
    return re.sub(r'[^\w]','',text.lower())

def closest(said,names):
    """(name, []) for the one that was meant, or (None, the ones it could be)."""
    want = flat(said)
    exact = [n for n in names if flat(n)==want]
    if exact or not want:
        return (exact[0],[]) if exact else (None,[])
    part = [n for n in names if len(want)>2 and (want in flat(n) or len(flat(n))>2 and flat(n) in want)]
    if len(part)==1:
        return part[0],[]
    if part:
        return None,part
    rank = sorted(((SequenceMatcher(None,want,flat(n)).ratio(),n) for n in names),reverse=True)
    if rank and rank[0][0]>=.62:
        near = [n for r,n in rank if rank[0][0]-r<.08]
        return (near[0],[]) if len(near)==1 else (None,near)
    return None,[]

def either(names):
    return ', '.join(names[:-1])+' or '+names[-1] if len(names)>1 else ''.join(names)

def listed(names):
    return ', '.join(names[:-1])+' and '+names[-1] if len(names)>1 else ''.join(names)

MIC = r"(?:mic|mike|microphone|aux|mic(?:rophone)? audio|voice)"
DESK = r"(?:desktop(?: (?:audio|sound))?|(?:pc|computer|system|game) (?:audio|sound))"
def special(kind):
    """The sound source that OBS itself uses as the microphone or the desktop sound."""
    try:
        found = ask('GetSpecialInputs')
    except Refused:
        return ''
    return next((found[k] for k in ((kind+'1',kind+'2') if kind=='desktop' else ('mic1','mic2','mic3','mic4')) if found.get(k)),'')

def microphone():
    return special('mic') or next((n for n in inputs if re.search(r'\bmic\b|microphone|mikrofon|mic/aux',n,re.I)),'')

# ---- doing it ----

async def do(work):
    """Runs work in its own thread and turns trouble into a sentence. Then the badges."""
    try:
        said = await asyncio.to_thread(work)
    except Problem as exc:
        said = str(exc)
    await refresh()
    return said

def output(kind,start):
    """Start or stop recording or the replay buffer, and say what is true already."""
    status_of,name = dict(Record=('GetRecordStatus','recording'),ReplayBuffer=('GetReplayBufferStatus','the replay buffer'))[kind]
    try:
        running = bool(ask(status_of).get('outputActive'))
        if running==start:
            return ('OBS is already recording.' if start else 'OBS is not recording.') if kind=='Record' else f"The replay buffer is {'already' if start else 'not'} on."
        return ask(('Start' if start else 'Stop')+kind)
    except Refused as exc:
        if kind=='ReplayBuffer':
            return 'The replay buffer is not set up. In OBS, open Settings, Output, Replay Buffer, and switch it on.'
        return f"OBS could not {'start' if start else 'stop'} {name}. Check the recording settings in OBS."

@jarvis_tool('obs_start_recording','Start recording in OBS.',schema(),'low')
async def obs_start_recording():
    def work():
        said = output('Record',True)
        return said if isinstance(said,str) else 'OBS is recording.'
    return await do(work)

@jarvis_tool('obs_stop_recording','Stop recording in OBS.',schema(),'low')
async def obs_stop_recording():
    def work():
        said = output('Record',False)
        if isinstance(said,str):
            return said
        name = re.split(r'[\\/]',str(said.get('outputPath') or ''))[-1]
        return 'OBS stopped recording.'+(f' The file is {name}.' if name else '')
    return await do(work)

def pause(on):
    now = ask('GetRecordStatus')
    if not now.get('outputActive'):
        return 'OBS is not recording.'
    if bool(now.get('outputPaused'))==on:
        return 'The recording is already paused.' if on else 'The recording is not paused.'
    try:
        ask('PauseRecord' if on else 'ResumeRecord')
    except Refused:
        return 'OBS cannot pause with these recording settings.'
    return 'Recording paused.' if on else 'Recording goes on.'

@jarvis_tool('obs_pause_recording','Pause the recording in OBS.',schema(),'low')
async def obs_pause_recording():
    return await do(lambda:pause(True))

@jarvis_tool('obs_resume_recording','Go on with the paused recording in OBS.',schema(),'low')
async def obs_resume_recording():
    return await do(lambda:pause(False))

async def stream(start):
    """Asks first, always. The state is looked at again after the yes."""
    import eyes
    import registry
    import visual
    def running():
        return bool(ask('GetStreamStatus').get('outputActive'))
    import practice
    if start and practice.now:
        return 'We are practising, so I do not go live. Say stop practice first, then ask me again.'
    try:
        if await asyncio.to_thread(running)==start:
            await refresh()
            return 'You are already live.' if start else 'You are not live in OBS.'
    except Problem as exc:
        await refresh()
        return str(exc)
    now = await refresh()
    async def go(page=None):
        if not start:
            import stage
            try:
                await stage.close_show()       # she says goodbye while they can still hear it
            except Exception as exc:
                activity.event('obs','goodbye failed / '+type(exc).__name__)
        def work():
            if running()==start:
                return 'You are already live.' if start else 'The stream had already stopped.'
            try:
                ask('StartStream' if start else 'StopStream')
            except Refused:
                return 'OBS could not start the stream. Check the stream settings in OBS.' if start else 'OBS could not stop the stream. Stop it in OBS itself.'
            return 'You are going live.' if start else 'The stream has ended.'
        said = await do(work)
        activity.event('obs','stream / '+('start' if start else 'stop'))
        return said
    page = visual.out.get()
    if page and not registry.away():
        await page('look',dict(picture=None,ask=True))         # Yes and No on the page
    muted = 'Your microphone is muted. ' if now.get('muted') and start else ''
    scene = ', with the scene '+now['scene'] if now.get('scene') else ''
    return eyes.propose(f'{muted}Shall I go live now{scene}?' if start else 'You are live. Shall I end the stream?',go,'pc')

LATER = 'Shall I also end the stream in OBS when my time is up?'
def ask_for_later(row):
    """At the start of a show with a time limit. Only a clear yes counts, only for this show and only for its time limit."""
    import eyes
    import stage
    async def yes(page=None):
        if stage._show is not row:
            return 'That show is over already.'
        row.end_stream = True
        return 'Then I end the stream when my time is up.'
    question = eyes.propose(LATER,yes,'pc')
    eyes.pending['until'] = time.time()+15           # she begins when it is answered, or after this
    return question

async def end_as_agreed(row):
    """The time of this show is up. What was done, or '' without that yes."""
    if not getattr(row,'end_stream',False):
        return ''
    row.end_stream = False
    def work():
        if not ask('GetStreamStatus').get('outputActive'):
            return 'The stream had already stopped.'
        try:
            ask('StopStream')
        except Refused:
            return 'OBS could not stop the stream. Stop it in OBS itself.'
        return 'I ended the stream in OBS too, as you said.'
    said = await do(work)
    activity.event('obs','stream / stop, as agreed')
    return said

@jarvis_tool('obs_start_stream','Go live with OBS. It asks the user first.',schema(),'low')
async def obs_start_stream():
    return await stream(True)

@jarvis_tool('obs_stop_stream','End the live stream in OBS. It asks the user first.',schema(),'low')
async def obs_stop_stream():
    return await stream(False)

@jarvis_tool('obs_list_scenes','The scenes in OBS, and which one is on.',schema(),'low')
async def obs_list_scenes():
    def work():
        now = look()
        return (f'You have {listed(scenes)}. Now {now["scene"]} is on.' if scenes else 'OBS has no scenes.')
    return await do(work)

@jarvis_tool('obs_switch_scene','Switch OBS to a scene. The name may be heard a little wrong.',schema(['name'],name=NAME),'low')
async def obs_switch_scene(name):
    def work():
        now = look()
        found,maybe = closest(name,scenes)
        if not found:
            return f'Do you mean {either(maybe)}? Say the whole name.' if maybe else f'I see no scene like {name}. You have {listed(scenes)}.'
        if found==now['scene']:
            return f'{found} is already on.'
        ask('SetCurrentProgramScene',sceneName=found)
        return f'OBS shows {found}.'
    return await do(work)

@jarvis_tool('obs_start_replay_buffer','Switch on the replay buffer in OBS, so the last moments can be saved.',schema(),'low')
async def obs_start_replay_buffer():
    def work():
        said = output('ReplayBuffer',True)
        return said if isinstance(said,str) else 'The replay buffer is on. Say: clip that.'
    return await do(work)

@jarvis_tool('obs_stop_replay_buffer','Switch off the replay buffer in OBS.',schema(),'low')
async def obs_stop_replay_buffer():
    def work():
        said = output('ReplayBuffer',False)
        return said if isinstance(said,str) else 'The replay buffer is off.'
    return await do(work)

@jarvis_tool('obs_save_replay','Save the last moments from the replay buffer in OBS as a clip.',schema(),'low')
async def obs_save_replay():
    def work():
        try:
            if not ask('GetReplayBufferStatus').get('outputActive'):
                return 'The replay buffer is off, so that moment is not kept. Say: start the replay buffer.'
            ask('SaveReplayBuffer')
        except Refused:
            return 'The replay buffer is not set up. In OBS, open Settings, Output, Replay Buffer, and switch it on.'
        return 'Clipped.'
    return await do(work)

@jarvis_tool('obs_set_mute','Mute or unmute a sound source in OBS: the microphone, the desktop sound or a source by name.',schema(['source','muted'],source=NAME,muted=dict(type='boolean')),'low')
async def obs_set_mute(source,muted):
    def work():
        look()
        kind = 'mic' if re.fullmatch(r'(?:my |the )?'+MIC,source,re.I) else 'desktop' if re.fullmatch(r'(?:my |the )?'+DESK,source,re.I) else ''
        found = (microphone() if kind=='mic' else special('desktop')) if kind else ''
        maybe = []
        if not found:
            found,maybe = closest(source,inputs)
        if not found:
            return f'Do you mean {either(maybe)}? Say the whole name.' if maybe else f"I see no sound source like {source} in OBS."
        try:
            if bool(ask('GetInputMute',inputName=found).get('inputMuted'))==muted:
                return f"{found} is already {'muted' if muted else 'on'}."
            ask('SetInputMute',inputName=found,inputMuted=muted)
        except Refused:
            return f'{found} has no sound.'
        return f"{found} is {'muted' if muted else 'on'} in OBS."
    return await do(work)

# ---- how it is asked for ----

REC = r"(?:recordings?|record)"
P = r"(?: (?:please|now|again))?"
O = r"(?:(?:my |the )?obs )"
def full(pattern,s):
    return re.fullmatch(pattern,s,re.I)

def parse(s,elsewhere=False):
    """(tool, arguments), else None. elsewhere: another live or recording is open in Jarvis himself, which a bare "stop the stream" means."""
    s = re.sub(r'\s+',' ',s).strip(' .?!').replace('O B S','obs').replace('O.B.S','obs')
    s = re.sub(r'\b(?:obs studio|o\.b\.s\.?|obi s)\b','obs',s,flags=re.I)
    said = bool(re.search(r'\bobs\b',s,re.I))
    bare = re.sub(r'^(?:in|on) obs,? |(?:,? (?:in|on|with|using) (?:my )?obs)$','',s,flags=re.I)
    bare = re.sub(rf'(?<= ){O}','',re.sub(rf'^{O}(?=(?:start|stop|pause|resume|mute|unmute|save|clip|switch)\b)','',bare,flags=re.I),flags=re.I)
    ours = said or status['on'] and not elsewhere
    if full(rf"(?:clip|save) (?:that|this|it)(?: clip| moment)?{P}|(?:save|make|take) (?:the |a |that )?(?:instant )?(?:replay|clip)(?: of that)?{P}|clip it{P}",bare) and (ours or not re.search(r'^save (?:that|this|it)\b(?! (?:replay|clip|moment)\b)',bare,re.I)):
        return ('obs_save_replay',{}) if not full(r'save (?:that|this|it)(?! (?:replay|clip|moment)\b).*',bare) or said else None
    m = full(rf"(start|turn on|switch on|enable|stop|turn off|switch off|disable) (?:the |my )?(?:instant )?replays?(?: buffer)?{P}",bare)
    if m:
        return ('obs_start_replay_buffer' if m[1].lower() in ('start','turn on','switch on','enable') else 'obs_stop_replay_buffer'),{}
    bare = re.sub(rf'(?<=.) (?:on|to) twitch(?={P}$)','',re.sub(r'^((?:start|begin|stop|end|finish) (?:the |my |a )?)twitch (?=(?:live ?)?stream(?:ing)?\b)',r'\1',bare,flags=re.I),flags=re.I)
    if full(rf"go live{P}|(?:start|begin) (?:the |my |a )?(?:live ?)?stream(?:ing)?{P}|start (?:the |my )?live{P}",bare):
        return 'obs_start_stream',{}
    m = full(rf"(?:stop|end|finish) (?P<which>the |my )?(?:live ?)?(?:stream|streaming|live){P}|go offline{P}",bare)
    if m and (said or not elsewhere or (m['which'] or '').strip().lower()=='my' or status.get('live')):
        return 'obs_stop_stream',{}
    if ours:
        m = full(rf"(start|begin|stop|end|finish|pause|hold|resume|continue|unpause) (?:the |my |a )?(?:screen )?{REC}(?:ing)?{P}|(?P<only>record)(?: (?:my |the )?screen)?{P}",bare)
        if m:
            verb = (m[1] or 'start').lower()
            return dict(start='obs_start_recording',begin='obs_start_recording',pause='obs_pause_recording',hold='obs_pause_recording',resume='obs_resume_recording',unpause='obs_resume_recording')\
                .get(verb,'obs_resume_recording' if verb=='continue' else 'obs_stop_recording'),{}
    m = full(rf"(?:switch|change|set|go|move|cut|put)(?: (?:the|my))?(?: obs)?(?: (?:scene|layout))? (?:to|on)(?: (?:the|my))? (?P<n>.+?)(?P<w> (?:scene|layout))?{P}",s if said else bare)
    if m:
        name = re.sub(r"^(?:scene|layout) ",'',m['n'],flags=re.I)
        name = re.sub(r' (?:in|on) obs$','',name,flags=re.I)
        asked = said or m['w'] or re.search(r'\b(?:scene|layout)\b',s,re.I)
        if asked and not full(r'obs',name) or status['on'] and any(flat(x)==flat(name) for x in scenes):
            return 'obs_switch_scene',dict(name=name[:100])
    if full(rf"(?:(?:which|what)(?: (?:obs )?(?:scenes|layouts))(?: (?:do i have|are there|can you see|exist))?|(?:list|show)(?: me)? (?:my |the )?(?:obs )?(?:scenes|layouts)|(?:which|what) scene (?:am i on|is (?:on|active|live)))(?: (?:in|on) obs)?",s) and (said or 'scene' in s.lower() or status['on']):
        return 'obs_list_scenes',{}
    m = full(rf"(?P<v>mute|unmute|un-mute|silence|turn (?P<t>on|off)) (?P<n>.+?)(?: (?P<late>off|on))?{P}",bare)
    if m:
        name = re.sub(r'^(?:my|the) ','',m['n'],flags=re.I)
        off = m['v'].lower() in ('mute','silence') or (m['t'] or '').lower()=='off'
        turn = m['v'].lower().startswith('turn')
        if full(MIC,name) and not (turn and not said) and not full('voice',name) or full(DESK,name) and (ours or name.lower().startswith('desktop')) and not turn:
            return 'obs_set_mute',dict(source=name,muted=off)
        if not turn and (said or status['on'] and closest(name,inputs)[0]) and not full(r'(?:it|this|that|sound|volume|everything|all|pc|computer|yourself|you|obs)',name):
            return 'obs_set_mute',dict(source=name[:100],muted=off)
    return None
