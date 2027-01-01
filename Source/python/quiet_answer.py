"""Robin's decision of 31 December 2026: while a stream or a recording runs, the answers of the health log are not spoken. They stand in the window that only Robin sees.

The plugin stays as it is, byte for byte. Its command is carried out before anything here is asked, and this only decides how the answer comes to Robin:
1. in Maya's window, which says back that the answer can be seen there;
2. when the scene in OBS shows the screen, in a small note that Windows keeps out of every picture of the screen;
3. when that does not work, she says it as always. A lost answer is worse than one that viewers hear.
The call of the timer after some minutes is no answer. It is spoken and shown as before.
"""
import asyncio
import contextlib
import itertools
import os
import sys
import threading

WAIT = 1.2                       # seconds in which the window has to say that the answer is there
STAYS = 60                       # seconds that a note stands there, or until a click
_reminder = threading.local()
_open,_number = {},itertools.count(1)

def watched():
    """Do strangers hear this PC now, or could they? Instant: what is known about OBS already."""
    import stage
    obs = sys.modules.get('jarvis_plugin_obs_tools')
    if obs and (obs.on_air() or obs.recording()):
        return True
    show = stage.showing()
    if show=='tiktok':                # LIVE Studio streams without OBS, so what OBS says proves nothing
        return True
    return bool(show and show!='practice' and not (obs and obs.status.get('on')))      # a show runs, and nobody knows what OBS does

def seen(data):
    """From the window: this answer is there, and the window can be seen."""
    if isinstance(data,dict) and (wait := _open.get(data.get('id'))) and not wait.done():
        wait.set_result(data.get('visible') is True)

async def _window(here,text):
    global _here
    import window
    wire = here.ws
    if not isinstance(wire,window.Wire) or wire.closed:
        return False
    key = next(_number)
    _open[key] = wait = asyncio.get_running_loop().create_future()
    _here = here
    try:
        async def go():
            await wire.send('quietAnswer',dict(id=key,text=text))
            return await wait
        return await asyncio.wait_for(go(),WAIT)
    except Exception:
        return False
    finally:
        _open.pop(key,None)

_here = None                     # the window that shows an answer now
async def take_away():
    """A scene came on that shows the screen: what still stands in the window goes."""
    global _here
    here,_here = _here,None
    if here:
        with contextlib.suppress(Exception):
            await here.ws.send('quietAnswer',dict(gone=True))

def note(text,place=None,stays=STAYS):
    """The small note, in a thread of its own. True when it stands there and Windows keeps it out of recordings."""
    if os.name!='nt':
        return False
    done,good = threading.Event(),[]
    def run():
        root = None
        try:
            import ctypes
            import tkinter
            user = ctypes.windll.user32
            state = ctypes.c_int()
            if ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state))==0 and state.value==3:
                return               # a game has the whole screen for itself, so nobody would see it
            root = tkinter.Tk()
            root.withdraw()
            root.overrideredirect(True)
            root.attributes('-topmost',True)
            root.configure(bg='#151127')
            tkinter.Label(root,text='Only you see this',bg='#151127',fg='#9875FF',font=('Segoe UI',10)).pack(anchor='w',padx=18,pady=(12,0))
            tkinter.Label(root,text=text,bg='#151127',fg='#E8EAF4',font=('Segoe UI',15),wraplength=420,justify='left').pack(anchor='w',padx=18,pady=(2,14))
            root.bind_all('<Button-1>',lambda e:root.destroy())
            root.update_idletasks()
            x,y = place or (root.winfo_screenwidth()-root.winfo_reqwidth()-24,24)
            root.geometry(f'+{x}+{y}')
            top = user.GetAncestor
            top.restype,top.argtypes = ctypes.c_void_p,(ctypes.c_void_p,ctypes.c_uint)
            handle = ctypes.c_void_p(top(root.winfo_id(),2))
            user.SetWindowLongW(handle,-20,user.GetWindowLongW(handle,-20)|0x08000000|0x80)           # never takes the keyboard away
            held = ctypes.c_uint()
            if not user.SetWindowDisplayAffinity(handle,0x11) or not user.GetWindowDisplayAffinity(handle,ctypes.byref(held)) or held.value!=0x11:
                return
            root.deiconify()
            root.update()
            user.GetWindowDisplayAffinity(handle,ctypes.byref(held))
            if held.value!=0x11 or not root.winfo_viewable():
                return
            good.append(True)
            done.set()
            root.after(int(stays*1000),root.destroy)
            root.mainloop()
        except Exception as exc:
            print('Quiet answer: no note,',type(exc).__name__)
        finally:
            done.set()
            if root:
                with contextlib.suppress(Exception):
                    root.destroy()
    threading.Thread(target=run,daemon=True,name='quiet answer').start()
    return done.wait(2) and bool(good)

async def deliver(here,text,aloud):
    obs = sys.modules.get('jarvis_plugin_obs_tools')
    try:
        plain = text.replace('1 1 3','113')
        filmed = False
        if obs and (obs.on_air() or obs.recording()):
            try:                     # the scene may have changed since the last look
                filmed = await asyncio.wait_for(asyncio.to_thread(obs.screen_now),.6)
            except Exception:
                filmed = True        # not known counts as yes
        if filmed:
            shown = await asyncio.to_thread(note,plain)
        else:
            shown = await _window(here,plain)
        if shown:
            return 'shown'
    except Exception as exc:
        print('Quiet answer: a problem,',type(exc).__name__)
    if aloud(here,text):
        return 'spoken'
    return 'shown' if await asyncio.to_thread(note,text.replace('1 1 3','113')) else 'lost'      # her sound is off and the window is gone

_jobs = set()
def join(module):
    """Right after the plugin is loaded. Only two of its names lead through here: how an answer is spoken, and the call of the timer, which stays as it was."""
    aloud,call = module.speak,module.call
    def reminder(*a,**k):
        _reminder.on = True
        try:
            return call(*a,**k)
        finally:
            _reminder.on = False
    def speak(here,text):
        try:
            quiet = not getattr(_reminder,'on',False) and watched()
            loop = asyncio.get_running_loop() if quiet else None
        except Exception:
            quiet = False
        if not quiet:
            return aloud(here,text)
        with contextlib.suppress(Exception):
            if here.task and not here.task.done():           # like a spoken answer: what she was saying ends
                here.voice.quiet = True
            here.voice.interrupt_speech()
        job = loop.create_task(deliver(here,text,aloud))
        _jobs.add(job)
        job.add_done_callback(_jobs.discard)
        return True
    module.speak,module.call = speak,reminder
