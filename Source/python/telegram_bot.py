"""Jarvis on Telegram, for the one person whose number is in .env.

Jarvis asks Telegram for new messages himself (long polling), so no port of the router is opened. What comes from anybody else is dropped
before it is read. A sentence from here counts as one from the phone: what acts on this PC, or looks at it, only works at the PC."""
import asyncio
import collections
import contextlib
import io
import json
import logging
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
import activity
from config import TELEGRAM_ALLOWED_USER_ID as USER,TELEGRAM_BOT_TOKEN as TOKEN,env

SETUP = 'Telegram is not set up. Close me and run Telegram-Setup.cmd once.'
LONGEST = 120           # seconds of speech
OLD = 120               # a command that waited longer than this, while the PC was off, is not carried out
SERVER = 'https://api.telegram.org/bot'
get_session = None      # set by main.py
app = None              # while the line to Telegram is open
job = None
jobs = set()
_strangers = {}         # number: when it was last written to Logs
_opened = 0
_told = False

def on():
    return app is not None

def note(what,ms=None):
    activity.event('telegram',what,ms)

def why(exc):
    """The kind of error only. The text of some errors holds the token."""
    return type(exc).__name__

# ---- who may talk to him ----

def allowed(update):
    """Only the user himself, and only in his private chat with the bot, never in a group."""
    who,chat = update.effective_user,update.effective_chat
    if USER and who is not None and who.id==USER and chat is not None and chat.id==USER and chat.type=='private':
        return True
    number = getattr(who,'id',None) or getattr(chat,'id',None)
    if time.time()-_strangers.get(number,0)>600:              # one line in ten minutes, so nobody can fill Logs
        if len(_strangers)>500:
            _strangers.clear()
        _strangers[number] = time.time()
        note(f'refused / user {number}'+(' in a group' if who is not None and who.id==USER else ''))
    return False

# ---- sending ----

def pieces(text,most=4000):
    """Telegram takes 4096 characters a message."""
    text = text.strip()
    while len(text)>most:
        cut = max(text.rfind('\n',most//2,most),text.rfind('. ',most//2,most)+1,text.rfind(' ',most//2,most))
        cut = cut if cut>0 else most
        yield text[:cut].strip()
        text = text[cut:].strip()
    if text:
        yield text

async def send(text,**more):
    """To the user, never to anyone else. Without pictures of links: for those Telegram would visit the addresses."""
    if not on():
        raise RuntimeError('Telegram is not connected.')
    last = None
    parts = list(pieces(text))
    for n,part in enumerate(parts):
        last = await app.bot.send_message(USER,part,disable_web_page_preview=True,**(more if n==len(parts)-1 else {}))
    return last

async def alert(text,picture=None):
    """A message that he sends by himself. Returns True when Telegram took it."""
    if not on():
        return False
    try:
        if picture is not None:
            await app.bot.send_photo(USER,picture,caption=text[:1000] or None)
            text = text[1000:]
        if text.strip():
            await send(text)
    except Exception as exc:
        note('not sent / '+why(exc))
        return False
    note('sent'+(' / picture' if picture is not None else ''))
    return True

# ---- the answer to one message ----

class Far:
    """Collects what he says, and asks for a yes with buttons."""
    def __init__(self):
        self.text,self.said,self.asking = '',[],None
    def say(self,text,private,lang):
        if text.strip():
            self.said.append((text.strip(),private,lang))
    async def event(self,kind,data):
        if kind=='start':
            self.text += '\n\n' if self.text.strip() else ''
        elif kind=='token':
            self.text += data
        elif kind=='reminder' and data:
            await alert(str(data))               # something that comes later, such as the result of a long task
        elif kind=='approval':
            try:
                await self.approval(data)
            except Exception as exc:             # without the question nobody can say yes, so after a minute it counts as no
                note('question not sent / '+why(exc))
    async def approval(self,data):
        from telegram import InlineKeyboardButton as Button,InlineKeyboardMarkup
        if data:
            args = data['args']
            text = f"{data.get('who') or 'Maya'} asks: may I do this?\n\n{data['name']}\n"+(args if isinstance(args,str) else json.dumps(args,ensure_ascii=False,indent=1))
            self.asking = await send(text,reply_markup=InlineKeyboardMarkup([[Button('Allow once',callback_data='y:'+data['id']),Button('No',callback_data='n:'+data['id'])]]))
        elif self.asking:
            asked,self.asking = self.asking,None
            await asked.edit_reply_markup(None)

def sound(rows,voice):
    """His voice for these sentences: (samples, 24000 a second). The same voices, and the same choice for private text, as on the phone page."""
    import numpy as np
    import phone
    parts,length,epoch = [],0,phone.mouth.epoch
    for text,private,lang in rows:
        made = phone.mouth.sound(epoch,voice,text,private,lang)
        if not made or not made[0]:
            continue
        raw = np.frombuffer(made[0][:len(made[0])//2*2],np.int16).astype(np.float32)
        if made[1]!=24000:
            raw = np.interp(np.arange(0,len(raw),made[1]/24000),np.arange(len(raw)),raw)
        parts.append(raw)
        length += len(raw)
        if length>24000*180:
            break
    return np.concatenate(parts).clip(-32768,32767).astype(np.int16) if parts else np.zeros(0,np.int16)

def opus(samples,rate=24000):
    """The kind of file that Telegram shows as a voice message, or None when nothing here can make it."""
    import numpy as np
    try:
        import av
        wide = np.interp(np.arange(0,len(samples),rate/48000),np.arange(len(samples)),samples).astype(np.int16)
        wide = np.concatenate([wide,np.zeros(-len(wide)%960,np.int16)])
        out = io.BytesIO()
        with av.open(out,'w',format='ogg') as box:
            stream = box.add_stream('libopus',rate=48000)
            context = getattr(stream,'cctx',None) or stream.codec_context
            context.layout = 'mono'
            context.format = 's16'
            context.bit_rate = 32000
            for n in range(0,len(wide),960):
                frame = av.AudioFrame.from_ndarray(np.ascontiguousarray(wide[n:n+960][None,:]),format='s16',layout='mono')
                frame.sample_rate,frame.pts = 48000,n
                for packet in stream.encode(frame):
                    box.mux(packet)
            for packet in stream.encode(None):
                box.mux(packet)
        return out.getvalue()
    except Exception as exc:
        note('voice file / '+why(exc))
    exe = shutil.which('ffmpeg')
    if exe:
        done = subprocess.run([exe,'-loglevel','error','-f','s16le','-ar',str(rate),'-ac','1','-i','-','-c:a','libopus','-b:a','32k','-f','ogg','-'],
            input=samples.tobytes(),capture_output=True,timeout=60,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if done.returncode==0 and done.stdout:
            return done.stdout

async def speak(rows,voice):
    """A voice message with these sentences."""
    begun = time.perf_counter()
    try:
        samples = await asyncio.to_thread(sound,rows,voice)
        if not len(samples):
            return note('no voice for this answer')
        data = await asyncio.to_thread(opus,samples)
        if data:
            await app.bot.send_voice(USER,data,duration=max(1,round(len(samples)/24000)))
            note(f'voice message / {len(samples)/24000:.0f}s of speech in {time.perf_counter()-begun:.1f}s')
    except Exception as exc:                     # the written answer is there already
        note('voice failed / '+why(exc))

async def handle(text,picture=None,aloud=False):
    """One sentence through the same Jarvis as at the PC, and the answer back."""
    session,far = await get_session(),Far()
    begun = time.monotonic()
    task = await session.from_phone(text,picture,far)
    if task is None:
        return await send('Finish the current action first, or send: stop')
    typing = asyncio.create_task(busy())
    try:
        await asyncio.wait({task})
    finally:
        typing.cancel()
    if task.cancelled():
        return                                   # a newer sentence, or stop
    answer = far.text.strip()
    await send((f'"{text}"\n\n' if aloud else '')+(answer or 'That did not work. The reason is under Logs on the PC.'))
    note('answered',round((time.monotonic()-begun)*1000))
    if aloud and far.said:
        await speak(far.said,session.voice)

async def busy():
    """"Jarvis is typing"."""
    with contextlib.suppress(Exception):
        for _ in range(60):
            await app.bot.send_chat_action(USER,'typing')
            await asyncio.sleep(4.5)

# ---- what comes in ----

@contextlib.asynccontextmanager
async def fetched(item,ending):
    """The file of a message, for a moment. It is removed again, whatever happens."""
    folder = Path(await asyncio.to_thread(tempfile.mkdtemp,prefix='jarvis-telegram-'))
    try:
        path = folder/('file'+ending)
        await (await item.get_file()).download_to_drive(path)
        yield path
    finally:
        await asyncio.to_thread(shutil.rmtree,folder,True)

def heard(path):
    import phone
    return phone.listen(path.read_bytes(),LONGEST)

async def message(m):
    global _told
    if m.date and m.date.timestamp()<_opened-OLD:
        if not _told:
            _told = True
            await send('I was not running when you wrote this, so I did not do it. Send it again if you still want it.')
        return
    note('message / '+('voice' if m.voice or m.audio else 'photo' if m.photo or m.document else 'text'))
    if m.text:
        text = m.text.strip()[:4000]
        low = re.sub(r'[^\w /]','',text.lower()).strip()
        if low in ('/start','/help'):
            return await send('Online. Write to me, send a voice message, or send a photo with a question.\n\nThings that click, type or look at the PC only work at the PC.\nSend "stop" to stop me.')
        if low in ('stop','/stop','cancel','never mind'):
            session = await get_session()
            await session.interrupt('Stop on Telegram')
            return await send('Stopped.')
        return await handle(text.lstrip('/') if text.startswith('/') else text)
    if m.voice or m.audio:
        item = m.voice or m.audio
        length = item.duration.total_seconds() if hasattr(item.duration,'total_seconds') else item.duration or 0
        if length>LONGEST or (item.file_size or 0)>15_000_000:
            return await send(f'That is too long for me. I can listen to {LONGEST//60} minutes.')
        begun = time.perf_counter()
        try:
            async with fetched(item,'.ogg') as path:
                text = await asyncio.to_thread(heard,path)
        except Exception as exc:
            note('hearing failed / '+why(exc))
            return await send('I could not read that recording.')
        note(f'heard {length:.0f}s in {time.perf_counter()-begun:.1f}s'+('' if text else ' / nothing'))
        if not text:
            return await send('I heard nothing in that recording.')
        return await handle(text,aloud=True)
    file = m.photo[-1] if m.photo else m.document if m.document and str(m.document.mime_type).startswith('image/') else None
    if file:
        if (file.file_size or 0)>15_000_000:
            return await send('That picture is too large for me.')
        import sys
        try:
            async with fetched(file,'.jpg') as path:
                shot = await asyncio.to_thread(sys.modules['jarvis_plugin_vision'].from_file,path)
        except Exception as exc:
            note('picture failed / '+why(exc))
            return await send('I could not read that picture.')
        return await handle((m.caption or '').strip()[:300] or 'Describe what is in this image',shot)
    await send('I understand text, voice messages and photos.')

async def pressed(q):
    """Allow once, or No, under a question of his."""
    with contextlib.suppress(Exception):
        await q.answer()
    kind,_,ticket = str(q.data or '').partition(':')
    session = await get_session()
    if kind in ('y','n') and session.where=='phone' and session.far:
        session.gate.resolve(ticket,kind=='y')

async def safely(work):
    try:
        await work
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        note('failed / '+why(exc))

async def incoming(update,context=None):
    """Every message passes here first. The work runs next to it: while he waits for a yes, the button must still get through."""
    if not allowed(update):
        return
    work = pressed(update.callback_query) if update.callback_query else message(update.message) if update.message else None
    if work:
        task = asyncio.create_task(safely(work))
        jobs.add(task)
        task.add_done_callback(jobs.discard)

# ---- the line to Telegram ----

def make():
    from telegram import Update
    from telegram.ext import Application,TypeHandler
    logging.getLogger('httpx').setLevel(logging.WARNING)          # it would write addresses with the token in them
    made = Application.builder().token(TOKEN).base_url(SERVER).base_file_url(SERVER.replace('/bot','/file/bot')).build()
    made.add_handler(TypeHandler(Update,incoming))
    return made

async def keep():
    """Connects, and tries again as long as there is no internet."""
    global app,_opened,_told
    from telegram.error import Forbidden,InvalidToken,TelegramError
    made,wait,last = None,3,['',0]
    def trouble(exc):                            # polling goes on by itself after this
        if (why(exc),)!=(last[0],) or time.time()-last[1]>900:
            last[:] = why(exc),time.time()
            note('line / '+why(exc)+(' / another program uses this bot' if why(exc)=='Conflict' else ''))
    try:
        while True:
            made = make()
            try:
                await made.initialize()
                break
            except (InvalidToken,Forbidden):
                note('the token is not accepted')
                print('Telegram: the token is not accepted. Run Telegram-Setup.cmd again.')
                return
            except (TelegramError,OSError) as exc:
                trouble(exc)
                with contextlib.suppress(Exception):
                    await made.shutdown()
                await asyncio.sleep(wait)
                wait = min(wait*2,120)
        _opened,_told = time.time(),False
        await made.start()
        app = made
        await made.updater.start_polling(timeout=25,bootstrap_retries=-1,allowed_updates=['message','callback_query'],error_callback=trouble)
        note('connected')
        await asyncio.Event().wait()
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        note('stopped / '+why(exc))
    finally:
        app = None
        if made is not None:
            for step in ((made.updater.stop,made.updater.running),(made.stop,made.running),(made.shutdown,True)):
                with contextlib.suppress(Exception):
                    if step[1]:
                        await asyncio.wait_for(step[0](),5)

def start():
    """Next to Jarvis, and only when it is set up. Never an error that stops him."""
    global job
    if not TOKEN:
        return
    if not USER:
        note('TELEGRAM_ALLOWED_USER_ID is missing')
        print('Telegram: your number is missing in .env, so it stays off. Run Telegram-Setup.cmd.')
        return
    try:
        import telegram.ext              # noqa: F401
    except ImportError:
        note('not installed')
        print('Telegram: run Telegram-Setup.cmd once.')
        return
    job = asyncio.create_task(keep())

async def stop():
    global job
    for task in list(jobs):
        task.cancel()
    if job:
        job.cancel()
        with contextlib.suppress(asyncio.CancelledError,Exception):
            await job
        job = None

# ---- sentences at the PC ----

recent = lambda:''               # set by main.py: his last answer
PHONE = r'(?:my (?:phone|telegram)|telegram|me (?:on|by|via|in|over|through) telegram|my phone (?:on|by|via|over|through) telegram)'
def parse(s,away=False):
    """(tool, arguments) for "send that to my phone", else None."""
    s = re.sub(r'\s+',' ',s).strip(' .?!')
    shot = r'(?:screen ?shot|picture of (?:my|the|this) (?:screen|pc|desktop)|(?:my|the) screen)'
    if (re.fullmatch(rf'(?:take|make|send|give|show)(?: me)? (?:a |the )?{shot}(?: and send it)?(?: to| on| via| by| over)? {PHONE}',s,re.I)
            or re.fullmatch(rf'send {PHONE} (?:a |the )?{shot}',s,re.I)
            or away and re.fullmatch(rf'(?:(?:take|make|send|give|show)(?: me)? )?(?:a |the )?(?:screen ?shot|picture of (?:my|the) (?:screen|pc|desktop))',s,re.I)):
        return 'send_telegram_alert',dict(message='Your screen.',screenshot=True)
    if re.fullmatch(rf'(?:send|text|forward) (?:this|that|it|(?:that|the|your) (?:last )?answer)(?: to| on| via| by)? {PHONE}',s,re.I):
        return ('send_telegram_alert',dict(message=recent()[:3500])) if recent().strip() else None
    m = (re.fullmatch(rf'(?:text|notify|alert|message|ping|send)(?: a (?:message|note|text|notification|alert))?(?: to)? {PHONE}(?:(?: that| saying| to say)|[:,])? (.+)',s,re.I)
         or re.fullmatch(rf'send (?:the (?:message|text|words?) |a (?:message|text|note) (?:saying |that says )?)(.+) to {PHONE}',s,re.I))
    if m and not re.match(r'(?:when|if|as soon as|every|at \d|in \d|tomorrow|later|my |the |a |today)\b',m[1],re.I):       # a condition, or something he must look up first
        return 'send_telegram_alert',dict(message=m[1].strip(' "“”')[:3500])
