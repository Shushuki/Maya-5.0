"""What Robin can do at any moment, also when the brain, the page or the whole program hangs: quiet, microphone off, emergency stop.

It has a thread, keys and a line to OBS of its own, asks no brain and waits for no other part. The keys are registered with Windows one by one, so no
other key is ever seen here. Nothing in here ends or starts a stream, and nothing in here comes near the commands of the health log.

The old OBS scene helper remains for compatibility only. Maya no longer activates it.
"""
import asyncio
import json
import os
import re
import threading
import time
import activity
import places
import speech_gate
import stage

KEYS = {'quiet':('Ctrl+Alt+F9',0x78),'mic':('Ctrl+Alt+F10',0x79),'emergency':('Ctrl+Alt+F12',0x7B)}
FILE = places.STATE/'guard.json'
SCENE = re.compile(r'privacy|private|hidden',re.I)
CALM = re.compile(r'\bstarting\b',re.I)
SPARE = re.compile(r'\b(?:be right back|brb|pause|break|technical|intermission)\b',re.I)      # better than the open screen
on = False                       # privacy is on
_unused = None
taken = set()                    # keys that another program holds
listening = False                # Windows gives the keys to this program
loop = None                      # the loop of the program
tell = None                      # shows the state on the page
_row = {}                        # what to give back: scene, inputs
_one = threading.RLock()

def state():
    return dict(privacy=on,told=_row.get('told',''),scene=bool(_row.get('shown')),keys={k:v[0] for k,v in KEYS.items() if k not in taken} if listening else {})

def _keep():
    try:
        if on:
            FILE.write_text(json.dumps(_row),'utf-8')
        else:
            FILE.unlink(missing_ok=True)
    except OSError as exc:
        activity.event('guard','not kept / '+type(exc).__name__)

def wake():
    """After a crash in the middle of it, privacy is still on. It never goes off by itself."""
    global on
    try:
        row = json.loads(FILE.read_text('utf-8'))
    except (OSError,ValueError):
        return
    if isinstance(row,dict):
        _row.clear()
        _row.update(row)
        on = True

def _show():
    if tell and loop and not loop.is_closed():
        loop.call_soon_threadsafe(lambda:asyncio.ensure_future(tell('guard',state())))

# ---- a line to OBS that nobody else can block ----

def _obs():
    import config
    import logging
    import obsws_python
    logging.getLogger('obsws_python').setLevel(logging.CRITICAL)
    host,port,password = config.obs()
    return obsws_python.ReqClient(host=host,port=port,password=password,timeout=3)

def _hide(cl):
    """Returns (the scene that is shown now or '', the one before)."""
    found = cl.send('GetSceneList',None,raw=True) or {}
    names,before = [s['sceneName'] for s in found.get('scenes') or []],found.get('currentProgramSceneName') or ''
    want = next((n for n in names if SCENE.search(n)),None) or next((n for n in names if SPARE.search(n)),None)
    if want and want!=before:
        cl.send('SetCurrentProgramScene',dict(sceneName=want),raw=True)
        try:                         # with the studio mode on, the preview must not come back with one click either
            cl.send('SetCurrentPreviewScene',dict(sceneName=want),raw=True)
        except Exception:
            pass
    return want or '',before

def _silence(cl):
    """Every source with a sound that is not silent already. Returns their names."""
    done = []
    for row in (cl.send('GetInputList',None,raw=True) or {}).get('inputs') or []:
        name = row.get('inputName')
        try:
            if not (cl.send('GetInputMute',dict(inputName=name),raw=True) or {}).get('inputMuted'):
                cl.send('SetInputMute',dict(inputName=name,inputMuted=True),raw=True)
                done.append(name)
        except Exception as exc:
            if not isinstance(getattr(exc,'code',None),int):
                raise                # the line broke. A picture has no sound, and OBS says that with a number
    return done

# ---- the four ----

def quiet():
    """She is silent at once. The show goes on with the next line."""
    speech_gate.stop()
    return 'Quiet.'

def mic(open_=None):
    """Maya's ears. What viewers hear of Robin is the microphone in OBS, see privacy."""
    sess = stage.session()
    if not sess:
        return ''
    open_ = not sess.voice.enabled if open_ is None else open_
    if loop and not loop.is_closed():
        asyncio.run_coroutine_threadsafe(sess.receive('micSet',bool(open_)),loop)
    if not open_:
        sess.voice.enabled = False               # at once, also when the loop hangs
    return 'My ears are '+('on.' if open_ else 'off.')

def privacy(want=True):
    """Blocking, up to a few seconds when OBS does not answer. Returns a sentence for the page."""
    global on
    with _one:
        return _privacy(want)

def _no_cards():
    try:
        import window
        window.clear_cards()
    except Exception:
        pass                     # privacy never waits for a picture

def _privacy(want):
    global on
    if want:
        stage.private = True
        _no_cards()
        speech_gate.stop()
        first = not on
        on = True
        if first:
            _row.clear()
        _row['told'] = 'Privacy is on. I am silent. Asking OBS…'
        _show()
        try:
            cl = _obs()
        except Exception as exc:
            activity.event('guard','no line to OBS / '+type(exc).__name__)
            _row['told'] = 'Privacy is on, and I am silent. I could not reach OBS: if you are live, hide the picture there yourself.'
        else:
            shown,problem = '',False
            try:
                shown,before = _hide(cl)
                if first or not _row.get('scene'):
                    _row['scene'] = before if before!=shown else ''
            except Exception as exc:
                activity.event('guard','scene / '+type(exc).__name__)
                problem = True
            try:
                _row['inputs'] = sorted({*(_row.get('inputs') or []),*_silence(cl)})
            except Exception as exc:
                activity.event('guard','sound / '+type(exc).__name__)
                problem = True
            finally:
                try:
                    cl.disconnect()
                except Exception:
                    pass
            _row['shown'] = shown
            _row['told'] = ('Privacy is on. OBS shows "'+shown+'"' if shown else 'Privacy is on, but OBS has no scene for it, so viewers may still see the screen. Hide it there')+(', and every sound in OBS is off.' if not problem else '. Something in OBS did not answer, so look there.')
        _keep()
        _show()
        return _row['told']
    if not on:
        return 'Privacy was not on.'
    left,moved = [],''
    if _row.get('scene') or _row.get('inputs'):
        try:
            cl = _obs()
        except Exception:
            _row['told'] = 'I cannot reach OBS, so privacy stays on. Open OBS and try again.'
            _show()
            return _row['told']
        try:
            found = {}
            try:                         # the collection in OBS may be another one since then
                found = cl.send('GetSceneList',None,raw=True) or {}
                there = {r.get('inputName') for r in (cl.send('GetInputList',None,raw=True) or {}).get('inputs') or []}
            except Exception:
                there = None
            for name in _row.get('inputs') or []:
                if there is not None and name not in there:
                    continue
                try:
                    cl.send('SetInputMute',dict(inputName=name,inputMuted=False),raw=True)
                except Exception:
                    left.append(name)
            names = [s['sceneName'] for s in found.get('scenes') or []]
            if names and _row.get('scene') not in names:       # gone, so one without anything private in it. Which one viewers see next is Robin's choice
                calm = next((n for n in names if CALM.search(n)),'') or next((n for n in names if SPARE.search(n)),'')
                if _row.get('scene') and SCENE.search(found.get('currentProgramSceneName') or ''):
                    _row['scene'] = calm
                    moved = f' OBS shows "{calm}" now.' if calm else ' OBS still shows the privacy picture. Choose a scene there.'
                else:
                    _row['scene'] = ''
            if _row.get('scene'):
                try:
                    cl.send('SetCurrentProgramScene',dict(sceneName=_row['scene']),raw=True)
                except Exception:
                    left.append(_row['scene'])
        finally:
            try:
                cl.disconnect()
            except Exception:
                pass
    on = False
    _row.clear()
    _keep()
    stage.private = False
    _show()
    return 'Privacy is off.'+(' This did not come back in OBS: '+', '.join(left)+'.' if left else '')+moved

def stop_all():
    """Silence first, then her show and her texts. When the program hangs, the silence is there already."""
    stage.hush()
    speech_gate.stop()
    sess = stage.session()
    if sess and loop and not loop.is_closed():
        asyncio.run_coroutine_threadsafe(sess.emergency(),loop)
    return 'Emergency stop.'

DO = dict(quiet=quiet,mic=lambda:mic(False),privacy=lambda:privacy(True),emergency=stop_all)       # a key only ever makes it safer. Back again is a click or a sentence

# ---- by voice ----

ON = re.compile(r"(?:(?:hey |ok(?:ay)? )?maya[,.! ]+)?(?:(?:switch to |turn on |activate |go (?:in)?to |start )?(?:the )?(?:emergency )?privacy (?:mode|screen|scene)(?: on)?|privacy(?: on| now)?|hide everything|go private|hide my screen from (?:the )?(?:stream|viewers|chat))(?: (?:now|please|maya))*[ .!]*",re.I)
OFF = re.compile(r"(?:(?:hey |ok(?:ay)? )?maya[,.! ]+)?(?:(?:turn off |leave |end |stop |exit |deactivate )(?:the )?privacy(?: (?:mode|screen|scene))?|privacy(?: (?:mode|screen))? off|(?:the )?privacy(?: mode)? is over)(?: (?:now|please|maya))*[ .!]*",re.I)
def asked(text):
    """True: privacy on. False: off. None: something else."""
    if not isinstance(text,str) or len(text)>90:
        return None
    text = text.strip()
    return False if OFF.fullmatch(text) else True if ON.fullmatch(text) else None

# ---- the keys ----

def _press(name):
    activity.event('guard','key / '+name)
    try:
        DO[name]()
    except Exception as exc:
        activity.event('guard',name+' / '+type(exc).__name__)

def _listen():
    global listening
    import ctypes
    from ctypes import wintypes
    user = ctypes.windll.user32
    names = dict(enumerate(KEYS,0x4D41))
    for number,name in names.items():
        if not user.RegisterHotKey(None,number,0x0001|0x0002|0x4000,KEYS[name][1]):          # Alt, Ctrl, and not again while it is held
            taken.add(name)
            activity.event('guard','key is taken / '+name)
    listening = len(taken)<len(KEYS)
    _show()
    msg = wintypes.MSG()
    while user.GetMessageW(ctypes.byref(msg),None,0,0)>0:
        if msg.message==0x0312 and msg.wParam in names:
            threading.Thread(target=_press,args=(names[msg.wParam],),daemon=True).start()       # one that waits for OBS holds up no other key

_began = False
def start(running,emit,keys=True):
    """With every page that connects. The keys are asked for once."""
    global loop,tell,_began
    loop,tell = running,emit
    if _began:
        return
    if keys and os.name=='nt':       # the keys first: nothing that goes wrong further down may cost them
        threading.Thread(target=_listen,daemon=True,name='guard').start()
    _began = True
    # Legacy OBS snapshots stay untouched. Never change OBS on startup.
