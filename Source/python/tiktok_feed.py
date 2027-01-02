"""Where the events of the TikTok live come from. Two ways, and Maya picks by herself:

- TikFinity, when it runs on this PC: it offers the events of the live at ws://127.0.0.1:21213.
- The direct listener in %LOCALAPPDATA%/MayaDirectLive, a small program with a Python of its own. It needs no TikFinity.
When one of them is silent or fails, the other one gets its turn. Both are only read: nothing here starts a live, posts anything or changes a setting.
Every packet leaves this file in one shape, see read(). What a viewer wrote is text and never a command.
"""
import asyncio
import contextlib
import hashlib
from live_care import health
import json
import os
import re
import socket
import subprocess
import time
from pathlib import Path
import tiktok_host as rules

PORT = 21213
SILENT = 75                      # seconds. TikTok tells the number of viewers every few seconds, so this long a silence is a dead line
DIRECT_IDLE = 300   # Legacy workers emit no heartbeat in an empty room.
REST = 180                       # seconds before TikFinity gets another chance
READY = 45                       # seconds for the direct listener to reach the live
PICTURE = re.compile(r'https://[\w.-]{1,120}\.(?:tiktokcdn(?:-\w{2,8})?|ttlivecdn|ibyteimg|muscdn|tiktokv)\.com/[\x21-\x7e]{1,600}')
LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9 '&!.+-]{0,37}")
WHY = dict(UserOfflineError='You are not live on TikTok yet, or TikTok has not noticed it.',UserNotFoundError='TikTok does not know this name.',SignatureRateLimitError='The direct way is used too often right now. It tries again later.',
    WebcastBlocked200Error='TikTok refused the direct way for the moment.')

def folder():
    return Path(os.environ.get('LOCALAPPDATA') or Path.home()/'AppData'/'Local')/'MayaDirectLive'
def handle():
    """Robin's own name on TikTok, for the direct way and to know his own messages."""
    try:
        return str(json.loads((folder()/'settings.json').read_text('utf-8'))['handle']).lstrip('@').strip()
    except (OSError,ValueError,KeyError,TypeError):
        return ''

def label(name):
    """The name of a gift as it may be shown and said, or ''."""
    text = rules.clean(name,38)
    return text if LABEL.fullmatch(text) and not rules.BLOCK.search(text) else ''

def who(item,user):
    """(number, handle, the name that she says). A name with a link or strange signs in it is replaced by the handle, and user8273649 by a short one."""
    number = str(item.get('userId') or item.get('uid') or user.get('userId') or user.get('id') or '')
    number = number if re.fullmatch(r'\d{1,25}',number) and number!='0' else ''
    tag = rules.clean(item.get('uniqueId'),40)
    tag = tag if re.fullmatch(r'[\w.]{1,32}',tag) else ''
    shown = ' '.join(re.sub(r'[^\w .\'-]',' ',rules.clean(item.get('nickname'),40)).split())[:24].strip(" .'-")
    if not re.search(r'[^\W\d_]{2}',shown) or rules.BLOCK.search(shown) or rules.INJECT.search(shown):
        shown = re.sub(r'[._\d]+$','',tag)
        shown = '' if rules.BLOCK.search(shown) or rules.INJECT.search(shown) else shown
    if re.fullmatch(r'user\d*',shown,re.I) or not shown:
        shown = 'user'+re.sub(r'\D','',tag or number)[-3:] if re.sub(r'\D','',tag or number) else 'somebody'
    return number,tag,shown

KINDS = dict(chat='chat',gift='gift',follow='follow',share='share',subscribe='subscribe',like='like',roomUser='viewers',roomUserSeq='viewers',member='join',join='join',streamEnd='end')
def read(packet):
    """One packet of TikFinity or of the direct listener as a plain dict, or None when it is nothing for her."""
    if isinstance(packet,dict) and packet.get('event')=='directGift':
        # The Windows bridge emits one completed combo. Use its entire stable key.
        gift = packet.get('data')
        if not isinstance(gift,dict) or not isinstance(gift.get('gift'),str) or not gift['gift'].strip():
            return None
        key = str(gift.get('key') or '') if gift.get('identified') else ''
        packet = dict(event='gift',data=dict(uniqueId=gift.get('username'),userId=gift.get('uid'),
            giftName=gift.get('gift'),repeatCount=gift.get('count'),giftType=0,
            msgId=hashlib.sha256(key.encode()).hexdigest()[:32] if key else ''))
    if not isinstance(packet,dict) or packet.get('event') not in KINDS:
        return None
    kind = KINDS[packet['event']]
    data = packet.get('data') if isinstance(packet.get('data'),dict) else {}
    if kind=='end':
        return dict(kind='end')
    item = rules.flat(data)
    if kind=='viewers':
        return dict(kind=kind,n=rules.count(item.get('viewerCount'))) if 'viewerCount' in item else None
    if kind=='like' and not item.get('totalLikeCount'):
        return None
    number,tag,name = who(item,data.get('user') if isinstance(data.get('user'),dict) else {})
    out = dict(kind=kind,uid=number,handle=tag,name=name,id=rules.clean(item.get('msgId'),40))
    if not number and not tag:
        return dict(out,n=rules.count(item.get('totalLikeCount'))) if kind=='like' else None
    if kind=='chat':
        text = item.get('comment') if isinstance(item.get('comment'),str) else item.get('text')
        return dict(out,text=rules.clean(text,300)) if isinstance(text,str) and text.strip() else None
    if kind=='like':
        return dict(out,n=rules.count(item.get('totalLikeCount')))
    if kind=='gift':
        ended = str(item.get('repeatEnd','')).lower() in ('true','1')
        streak = str(item.get('giftType'))=='1' or 'giftType' not in item and 'repeatEnd' in item
        group = str(item.get('groupId') or '')
        picture = item.get('giftPictureUrl') or ''
        gift = label(item.get('giftName'))
        grouped = streak and group not in ('','0')
        which = '|'.join((number or tag,str(item.get('giftId') or gift),group if grouped else ''))       # the combo that it belongs to
        key = which if grouped else f"{which}{out['id']}" if out['id'] else ''                          # '' when nothing tells it apart from the next one
        return dict(out,gift=gift,n=max(1,rules.count(item.get('repeatCount') or 1)),coins=rules.count(item.get('diamondCount')),picture=picture if isinstance(picture,str) and PICTURE.fullmatch(picture) else '',
            key=key,combo=which,final=ended or not streak)
    return out

def open_port(port=PORT):
    try:
        with socket.create_connection(('127.0.0.1',port),timeout=.4):
            return True
    except OSError:
        return False

class Feed:
    """take(packet): gets every packet, raw. tell(): the state changed."""
    def __init__(self,take,tell=lambda:None,ended=lambda:False):
        self.take,self.tell,self.ended = take,tell,ended
        self.state,self.source,self.note = 'connecting','',''
        self.last_packet = None
        self.bad = 0.                    # TikFinity rests until then
        self.proc = None
        self.anew = False                # somebody wants a new line, see again()
    def again(self):
        """Only the line to TikTok is made anew. The room, the combos and what was seen already stay, so nothing is said twice."""
        self.anew,self.bad = True,0.
        proc = self.proc
        if proc and proc.poll() is None:
            proc.terminate()
            self.anew = False
    def say(self,state,source=None,note=''):
        new = state,self.source if source is None else source,note
        if new!=(self.state,self.source,self.note):
            self.state,self.source,self.note = new
            self.tell()
    async def run(self):
        wait = 5
        try:
            while not self.ended():
                began = time.monotonic()
                fine = False
                if time.monotonic()>=self.bad and await asyncio.to_thread(open_port):
                    fine = await self.tikfinity()
                    if not fine:
                        self.bad = time.monotonic()+(REST if (folder()/'listener.py').is_file() else 5)
                elif (folder()/'listener.py').is_file():
                    fine = await self.direct()
                else:
                    self.say('waiting','','Start TikFinity and connect it to your live. I keep looking for it.')
                if self.ended():
                    break
                wait = 5 if fine or time.monotonic()-began>120 else min(60,wait*2)
                until = time.monotonic()+wait
                while time.monotonic()<until and not self.ended():
                    await asyncio.sleep(.25)
                    if time.monotonic()>=self.bad and not self.ended() and int(time.monotonic()*4)%12==0 and await asyncio.to_thread(open_port):
                        break            # TikFinity was started in the meantime
        finally:
            self.close()
            self.say('off','','')
    async def tikfinity(self):
        """True when it brought events of the live."""
        import aiohttp
        self.say('connecting','TikFinity')
        got = False
        try:
            async with aiohttp.ClientSession() as client:
                async with client.ws_connect(f'ws://127.0.0.1:{PORT}/',heartbeat=20,max_msg_size=2**22) as ws:
                    last = time.monotonic()
                    self.say('waiting','TikFinity','TikFinity is there. I wait for your live.')
                    while not self.ended():
                        if self.anew:
                            self.anew = False
                            return True
                        if time.monotonic()-last>SILENT:
                            self.say('connecting','TikFinity','TikFinity went quiet, so I try the direct way.')
                            health.issue('TikFinity inactive')
                            return False
                        try:
                            msg = await asyncio.wait_for(ws.receive(),1)
                        except asyncio.TimeoutError:
                            continue
                        if msg.type!=aiohttp.WSMsgType.TEXT:
                            return got
                        try:
                            packet = json.loads(msg.data)
                        except ValueError:
                            continue
                        if isinstance(packet,dict) and packet.get('event') in KINDS:
                            last = time.monotonic()
                            got = True
                            self.say('live','TikFinity')
                            self._give(packet)
        except (OSError,asyncio.TimeoutError,aiohttp.ClientError) as exc:
            self.say('connecting','TikFinity','TikFinity did not answer: '+type(exc).__name__)
        return got
    async def direct(self):
        place = folder()
        self.say('connecting','direct',self.note if self.source=='direct' else '')
        ready,began = False,time.monotonic()
        try:
            self.proc = proc = subprocess.Popen([str(place/'venv/Scripts/python.exe'),'-I','-u',str(place/'listener.py')],cwd=place,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        except OSError as exc:
            self.say('waiting','direct','The direct listener did not start: '+type(exc).__name__)
            return False
        note,line = '',None
        last = began
        try:
            while not self.ended():
                line = line or asyncio.ensure_future(asyncio.to_thread(proc.stdout.readline))
                await asyncio.wait([line],timeout=1)
                now = time.monotonic()
                if ready and now-last > DIRECT_IDLE and not line.done():
                    note = 'No direct packets for five minutes. Renewing the connection.'
                    health.issue('Direct feed inactive')
                    break
                if not line.done():
                    if not ready and time.monotonic()-began>READY:
                        note = note or 'TikTok did not answer the direct way.'
                        break
                    continue
                raw,line = line.result(),None
                if not raw:
                    break
                try:
                    packet = json.loads(raw)
                except ValueError:
                    continue
                if not isinstance(packet,dict):
                    continue
                if packet.get('event')=='notice':
                    told = str((packet.get('data') or {}).get('message',''))[:120]
                    note = next((why for name,why in WHY.items() if name in told),told)
                elif packet.get('event')=='ready':
                    ready = True
                    last = now
                    self.say('live','direct')
                else:
                    last = now
                    self._give(packet)
        finally:
            self.close()
            if line:
                line.add_done_callback(lambda f:f.cancelled() or f.exception())
        if not self.ended():
            self.say('waiting','direct',note or 'The direct line broke. I try again.')
        return ready
    def _give(self,packet):
        self.last_packet = time.monotonic()
        try:
            self.take(packet)
        except Exception as exc:         # one odd event never ends the line
            import stage
            stage.problem('tiktok event',exc)
    def flash(self):
        """The old celebration in OBS, for who streams from there."""
        if self.proc and self.proc.poll() is None:
            with contextlib.suppress(OSError,ValueError):
                self.proc.stdin.write(b'flash\n')
                self.proc.stdin.flush()
    def close(self):
        proc,self.proc = self.proc,None
        if not proc:
            return
        with contextlib.suppress(OSError):
            proc.stdin.close()           # the listener ends by itself when nobody is there any more
        def end():
            try:
                proc.wait(timeout=6)
            except subprocess.TimeoutExpired:
                proc.kill()
        import threading
        threading.Thread(target=end,daemon=True,name='tiktok listener').start()
