"""Beast, Local and Ghost Mode, by voice, by typing, or with the buttons on the page. The page gets messages of the kind 'mode': {mode, on}.

Beast Mode is the heavy brain. Local Mode is the standard brain with the voice of this PC. Ghost Mode puts the page away and shows a small
light in the corner of the screen that mouse clicks go through. The other sentences here only move something on the page."""
import contextlib
import ctypes
import json
import queue
import re
import subprocess
import sys
import threading
import agent
import armory
import brains
import phone
import phrases
import registry
import visual
import voice
from config import INTERFACE
from registry import choice,jarvis_tool,schema

ON = r'(?:(?:activate|enter|start|enable|engage|use|turn on|switch on|go into|go to|go back to|back to|switch to|switch back to|change to|return to) )?'
OFF = r'(?:deactivate|exit|leave|stop|end|quit|disable|turn off|switch off|get out of|come out of) '
NAMES = r'(?:the |your )?(?P<mode>beast|local|ghost|standard|normal|noctilux)[ -]?mode'
LEAVE,ENTER = re.compile(rf'(?:{OFF}{NAMES}|{NAMES.replace("mode>","late>")} off)',re.I),re.compile(rf'{ON}{NAMES}(?: on| now)?',re.I)
PAGE = [(re.compile(p,re.I),name) for p,name in (
    (r'(?:show|open)(?: me)? (?:your|the) (?:neural )?(?:network|nodes)','network'),
    (r'(?:show|open)(?: me)? your memor(?:y|ies)','memory'),
    (r'(?:expand|enlarge|maximi[sz]e) (?:the |your )?visuali[sz]er','visualizer'),
    (r'(?:minimi[sz]e|hide|collapse) (?:your|the) (?:interface|nodes)','minimize'))]

def parse(text):
    """(tool, arguments), else None."""
    s = phrases.tidy(text)
    if m := LEAVE.fullmatch(s):
        mode = (m['mode'] or m['late']).lower()
        return ('noctilux_mode',dict(mode=mode,on=False)) if mode in ('beast','local','ghost') else None
    if m := ENTER.fullmatch(s):
        mode = m['mode'].lower()
        return 'noctilux_mode',dict(mode=mode if mode in ('beast','local','ghost') else 'standard',on=True)
    return next((('noctilux_page',dict(show=name)) for p,name in PAGE if p.fullmatch(s)),None)

armory.INSIDE |= {"noctilux_mode","noctilux_page"} # parts of Jarvis himself, so no card in the Tool armory
_direct = agent.direct
def direct(text):
    # These are about the page and the voice of the PC, so a sentence from the phone goes on as before.
    return (None if registry.away() else parse(text)) or _direct(text)
agent.direct = direct

def session():
    for name in ('__main__','main'):
        found = getattr(sys.modules.get(name),'present',None)
        if found:
            return found

async def tell(mode,on=True):
    emit = visual.out.get()
    if emit:
        await emit('mode',dict(mode=mode,on=on))

before = {}              # what a mode changed, to put it back: brain, voice

async def leave_beast():
    if brains.active[0]=='heavy' and 'brain' in before:
        await brains.switch(before['brain'])
    before.pop('brain',None)

async def leave_local():
    if before.pop('cloud',False) and session():
        await session().receive('fishSet',True)

@jarvis_tool('noctilux_mode','Beast Mode, Local Mode, Ghost Mode, or the standard mode of the page.',schema(['mode','on'],mode=choice('beast','local','ghost','standard'),on=dict(type='boolean')),'low')
async def noctilux_mode(mode,on):
    if mode=='ghost':
        if on:
            ghost.start()
        else:
            ghost.stop()
        await tell('ghost',on)
        if not on:
            return 'I am back.'
        here = session()
        return 'Ghost Mode. '+('I am still listening.' if here and here.voice.enabled else f'Press {voice.spoken_key()} to talk to me.')
    if not on or mode=='standard':
        if mode in ('beast','standard'):
            await leave_beast()
        if mode in ('local','standard'):
            await leave_local()
        await tell('standard')
        return 'Back to the standard mode, with my '+(brains.active[0] or brains.spoken(brains.active[1]))+' brain.'
    if mode=='beast':
        await leave_local()
        old = brains.active
        said = await brains.switch('heavy')
        if brains.active[0]!='heavy':
            return said                      # not on this PC, or Ollama is not running: then there is no Beast Mode either
        if old[0]!='heavy':
            before['brain'] = old[0] or old[1]
        await tell('beast')
        return 'Beast Mode. '+said
    here = session()
    if brains.active[0]=='heavy':
        before.setdefault('brain','standard')
        await leave_beast()
    if here and here.voice.fish and not here.voice.fast():
        before['cloud'] = True
        await here.receive('fishSet',False)
    await tell('local')
    return 'Local Mode. My brain and my voice both stay on this PC. I only use the internet when you ask for something from it.'

@jarvis_tool('noctilux_page','Show the neural nodes, open the memory list, enlarge the visualizer, or fold the interface away.',schema(['show'],show=choice('network','memory','visualizer','minimize')),'low')
async def noctilux_page(show):
    if show=='visualizer' and not (visual.current or visual.stream):
        return 'There is nothing in the visualizer now. Ask me to show you something first.'
    await tell(show)
    return dict(network='Here is my neural network.',memory='This is what I remember. It stays covered until you open it.',visualizer='Expanded.',minimize='Folded away.')[show]

# ---- Ghost Mode ----

class Ghost:
    """A small light in the corner, in a program of its own, so it never slows a conversation down. It gets the same signals as the page."""
    KINDS = ('state','record','playing','level','mic')
    def __init__(self):
        self.program,self.lines,self.window = None,None,0
        self.last = {}
    def hear(self,kind,data):
        if kind in self.KINDS:
            if kind!='level':
                self.last[kind] = data
            self.put(kind,data)
        elif kind=='log' and str(data).startswith(('Tool failed','Request failed')):
            self.put('error',True)
    def put(self,kind,data):
        if self.lines:
            with contextlib.suppress(queue.Full):        # a light that is behind may miss something
                self.lines.put_nowait((kind,data))
    def start(self):
        if self.program and self.program.poll() is None:
            return
        self.program = subprocess.Popen([sys.executable,str(INTERFACE/'ghost'/'overlay.py')],stdin=subprocess.PIPE,text=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        self.lines = queue.Queue(60)
        for kind,data in self.last.items():
            self.put(kind,data)
        threading.Thread(target=self.write,args=(self.program,self.lines),daemon=True).start()
        self.page(True)
    def write(self,program,lines):
        # Ends by itself when the page is gone: without it he hears nothing, and then no light may say he does.
        with contextlib.suppress(OSError,ValueError):
            while True:
                try:
                    row = lines.get(timeout=2)
                except queue.Empty:
                    row = 'here',True
                if row is None or not session():
                    break
                program.stdin.write(json.dumps(row)+'\n')
                program.stdin.flush()
        with contextlib.suppress(OSError,ValueError):
            program.stdin.close()
    def stop(self):
        if self.lines:
            with contextlib.suppress(queue.Full):
                self.lines.put_nowait(None)
        self.program = self.lines = None
        self.page(False)
    def page(self,away):
        """Minimise the window of the page, and bring that same window back."""
        if sys.platform!='win32' or '--no-hotkeys' in sys.argv:
            return
        user = ctypes.windll.user32
        user.GetWindowTextW.argtypes = ctypes.c_void_p,ctypes.c_wchar_p,ctypes.c_int
        user.ShowWindow.argtypes = ctypes.c_void_p,ctypes.c_int
        user.IsIconic.argtypes = user.IsWindowVisible.argtypes = ctypes.c_void_p,
        if not away:
            if self.window and user.IsIconic(self.window):
                user.ShowWindow(self.window,9)
            self.window = 0
            return
        found = []
        @ctypes.WINFUNCTYPE(ctypes.c_bool,ctypes.c_void_p,ctypes.c_void_p)
        def look(handle,_):
            text = ctypes.create_unicode_buffer(200)
            user.GetWindowTextW(handle,text,200)
            if text.value.startswith(('Maya •','J.A.R.V.I.S. •')) and user.IsWindowVisible(handle) and not user.IsIconic(handle):
                found.append(handle)
            return True
        user.EnumWindows(look,0)
        if found:
            self.window = found[0]
            user.ShowWindow(self.window,7)

ghost = Ghost()
_mirror = phone.mirror
def mirror(kind,data,where):
    # Everything the page gets passes here
    ghost.hear(kind,data)
    return _mirror(kind,data,where)
phone.mirror = mirror
