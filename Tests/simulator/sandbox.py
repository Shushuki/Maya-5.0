"""Shuts a practice show in, and gives it a clock that jumps over waiting.

After arm() this process can reach nothing but the local Ollama: no internet, no other program, no sound, mouse or keyboard. It writes only inside
its own folder and reads nothing of the real Maya's data, of C:\\Jarvis or of a .env file. An audit hook of Python can not be taken off again.
"""
import asyncio
import contextlib
import os
import re
import selectors
import sys
import time
from pathlib import Path
HERE = Path('.')                 # set by run.py: the folder of this practice show
OLLAMA = ('127.0.0.1',11434)
real_clock = time.perf_counter

# ---- shut in ----

class Blocked(OSError):
    pass
blocked = []                     # what was tried
_armed = False
NO_IMPORT = {'pyautogui','pynput','keyboard','mouse','sounddevice','soundfile','pyaudio','obsws_python','simpleobsws','websockets','telegram','pyvts','pygetwindow','comtypes','winsound'}
NO_EVENT = ('subprocess.Popen','os.system','os.startfile','os.exec','os.spawn','os.posix_spawn','webbrowser.open','winsound.','smtplib.','ftplib.','telnetlib.','winreg.Set','winreg.Create','winreg.Delete','os.kill')
def _inside(path):
    try:
        p = os.path.normcase(os.path.abspath(os.fspath(path)))
    except TypeError:
        return True              # a number of a file that is open already
    return p.startswith(os.path.normcase(str(HERE))+os.sep)
def _private(path):
    try:
        p = os.path.normcase(os.path.abspath(os.fspath(path)))
    except TypeError:
        return False
    if _inside(path):
        return False
    return p.startswith('c:\\jarvis') or 'learned_data' in p or re.search(r'[\\/]maya-\d[\w.]*[\\/](?:data|config|logs)[\\/]',p) or os.path.basename(p).startswith('.env') or p.endswith('.jsonl')
def _guard(event,args):
    if not _armed:
        return
    def no(what):
        blocked.append(what[:160])
        raise Blocked('practice: '+what[:160])
    if event=='socket.connect' or event=='socket.sendto':
        address = args[1]
        if not (isinstance(address,tuple) and tuple(address[:2])==OLLAMA):
            no(f'{event} {address}')
    elif event=='socket.bind':
        no(f'socket.bind {args[1]}')
    elif event=='socket.getaddrinfo':
        if args[0] not in ('127.0.0.1','localhost',b'127.0.0.1',None):
            no(f'lookup {args[0]}')
    elif event=='import':
        if args[0].split('.')[0] in NO_IMPORT:
            no('import '+args[0])
    elif event=='open':
        path,mode,flags = (*args,None,None)[:3]
        writes = (isinstance(mode,str) and set(mode)&set('wax+')) or (isinstance(flags,int) and flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND))
        if writes and not _inside(path) and str(path).lower() not in ('nul','\\\\.\\nul'):
            no(f'write {path}')
        if _private(path):
            no(f'read {path}')
    elif event=='sqlite3.connect':
        if args[0] not in (':memory:',b':memory:') and not _inside(args[0]):
            no(f'database {args[0]}')
    elif event in ('os.remove','os.rename','os.rmdir','os.mkdir','shutil.rmtree','shutil.move','shutil.copyfile'):
        target = args[1] if event in ('os.rename','shutil.move','shutil.copyfile') else args[0]
        if not _inside(target) or event in ('os.rename','shutil.move') and not _inside(args[0]):
            no(f'{event} {target}')
    elif event.startswith(NO_EVENT):
        no(event)
def arm():
    global _armed
    if not _armed:
        for name in [m for m in sys.modules if m.split('.')[0] in NO_IMPORT]:
            del sys.modules[name]
        sys.addaudithook(_guard)
        _armed = True

# ---- the clock ----

class Clock:
    """now moves when everybody waits, and while Maya's brain works. Not while pretend viewers are being written."""
    def __init__(self):
        self.now,self.works,self.frozen = 0.,0,0
        self.zero = 1_800_000_000.
clock = Clock()
class Jump(selectors.SelectSelector):
    def select(self,timeout=None):
        if clock.works or clock.frozen:
            before = real_clock()
            found = super().select(.02 if timeout is None else min(timeout,.02))
            if clock.works and not clock.frozen:
                clock.now += real_clock()-before
            return found
        found = super().select(0)
        if not found:
            if timeout is None:
                raise RuntimeError('everybody waits for ever')
            clock.now += max(0.,timeout)
        return found
def set_clock():
    time.monotonic = lambda:1000.+clock.now
    time.time = lambda:clock.zero+clock.now
    time.sleep = lambda s:setattr(clock,'now',clock.now+s)
@contextlib.contextmanager
def works():
    clock.works += 1
    try: yield
    finally: clock.works -= 1
@contextlib.contextmanager
def frozen():
    clock.frozen += 1
    try: yield
    finally: clock.frozen -= 1
