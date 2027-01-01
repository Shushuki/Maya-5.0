"""Resolve only explicit numbered navigation, never model-generated clicks."""
import asyncio
import contextvars
import ctypes
import os
import re
import secrets
import subprocess
from pathlib import Path
from config import CODE

session = contextvars.ContextVar('results_session',default=None)
numbers = ('first','second','third','fourth','fifth','sixth','seventh','eighth','ninth','tenth')
counts = ('one','two','three','four','five','six','seven','eight','nine','ten')
indices = {n:i for seq in (numbers,counts) for i,n in enumerate(seq,1)}
indices.update({str(i):i for i in range(1,11)})
indices.update({str(i)+('st' if i==1 else 'nd' if i==2 else 'rd' if i==3 else 'th'):i for i in range(1,11)})
indices['top']=1
number = '(?:'+'|'.join(indices)+')'
noun = r'(?:(?:google |organic )?(?:search )?(?:link|result|hit|website|one))'

def followup(s):
    s = re.sub(r'[,!?]+',' ',s)
    s = re.sub(r'\s+',' ',s).strip(' .')
    s = re.sub(r'^(?:(?:now|then|please|and|can you|could you|would you|maya) )+','',s)
    cmd = r'(?:click(?: on)?|open|follow|select|go to|visit|press(?: on)?|take me to)'
    tail = r'(?: (?:on|from|in|of|out of) (?:the |my |that |this )?(?:google(?: search)?(?: results?)?|search(?: results?)?|results?|page|list|firefox)(?: page)?)?(?: please)?'
    m = re.fullmatch(cmd+r' (?:the )?(?:('+number+r') '+noun+'|'+noun+r' (?:number |#)?('+number+r')|('+number+r'))'+tail,s)
    if m:
        return 'google_result',dict(position=indices[next(x for x in m.groups() if x)])
    if re.match(cmd+' ',s) and re.search(r'\b(?:links?|results?|hits?|one)\b',s) and re.search(r'\b'+number+r'\b|\b(?:\d+|last|next|eleventh|twelfth)\b',s):
        return 'google_result',dict(position=0)
    return None

ERRORS = {
    'missing':'Keep your Google results visible in Firefox, then say “Click the first link”.',
    'unclear':'Say “Click the first link” or choose a result from one to ten.',
    'absent':'I could not find that numbered result. I left the page alone.',
    'changed':'The results tab changed. Please repeat the command on the right tab.',
    'unavailable':'I cannot read this Firefox tab. See the Firefox helper instructions in docs/README.md.',
    'timeout':'I could not verify the click in time. Check the tab before trying again.',
}

async def native(index):
    if os.name!='nt':
        return 'unavailable'
    user = ctypes.windll.user32
    user.GetForegroundWindow.restype = ctypes.c_void_p
    handle = user.GetForegroundWindow()
    if not handle:
        return 'missing'
    exe = Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
    # Only a hardware window handle and validated ordinal pass to the fixed script.
    code = (CODE/'firefox_results.ps1').read_text(encoding='utf-8-sig')
    proc = await asyncio.create_subprocess_exec(str(exe),'-NoProfile','-NonInteractive','-Command',code,
        env=dict(os.environ,JARVIS_HWND=str(handle),JARVIS_INDEX=str(index)),
        creationflags=subprocess.CREATE_NO_WINDOW,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    try:
        out,_ = await asyncio.wait_for(proc.communicate(),9)
        return out.decode('ascii',errors='ignore').strip() or 'unavailable'
    except asyncio.TimeoutError:
        return 'timeout'
    finally:
        if proc.returncode is None:
            try:
                proc.kill()
            except ProcessLookupError:
                pass
            await proc.wait()

class Elsewhere(Exception):
    """Google is not in front, so the local model should handle the request."""

class ResultBridge:
    def __init__(self,emit):
        self.emit=emit
        self.pending=None
        self.ready=False
        self.site_ready=False
        self.google_ready=False
        self.search_ready=False
        self.shop_ready=False
        self.page_ready=False

    def receive(self,packet):
        if not isinstance(packet,dict):
            return
        if packet.get('state')=='ready':
            self.ready=True
            self.site_ready=packet.get('site') is True
            self.google_ready=packet.get('google') is True
            self.search_ready=packet.get('search') is True
            self.shop_ready=packet.get('shop') is True
            self.page_ready=packet.get('page') is True
        elif self.pending and packet.get('id')==self.pending[0]:
            f=self.pending[1]
            if not f.done():
                f.set_result(packet.get('state'))

    async def choose(self,index):
        if not self.ready:
            return await native(index)
        return await self.request(dict(position=index))

    async def page(self,command):
        return await self.request(dict(page=command))

    async def request(self,payload):
        key=secrets.token_hex(16)
        future=asyncio.get_running_loop().create_future()
        self.pending=key,future
        try:
            await self.emit('resultRequest',dict(**payload,id=key))
            return await asyncio.wait_for(future,5)
        except asyncio.TimeoutError:
            self.ready=False
            self.site_ready=False
            self.google_ready=False
            return {'status':'timeout'} if 'page' in payload else 'timeout'
        finally:
            self.pending=None
