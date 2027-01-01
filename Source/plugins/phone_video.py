"""A finished video to the user's own phone, over Telegram, with the caption in a message of its own to copy. The user posts it himself.

Only videos from the folder of the video factory, and only to the one person in .env. Nothing is posted anywhere.
Telegram takes files up to 50 MB from a bot. A larger video goes as a smaller copy; the original stays as it is."""
import asyncio
import dataclasses
import html
import json
import re
import sys
import tempfile
from pathlib import Path
import activity
import agent
import armory
import phrases
import registry
import telegram_bot
from registry import jarvis_tool,schema

LIMIT = 49_500_000          # bytes. Telegram says 50 MB, and the request itself takes a little too
AIM = 45_000_000            # of a smaller copy
SOUND = 128_000             # bits a second in that copy
LOWEST = 700_000            # bits a second for the picture. Below that it is not worth looking at
COPY = 2200                 # letters of a caption
VIDEOS = ('.mp4','.mov','.m4v')
FILLER = set('the a my that this last latest newest new recent finished ready short tiktok tik tok meme one'.split())

def P(name):
    return sys.modules['jarvis_plugin_'+name]

# ---- which video ----

def videos():
    """The finished videos, the newest first. A .part file is still being written."""
    try:
        rows = [(p.stat().st_mtime,p) for p in P('video_factory').output().iterdir()
                if p.is_file() and p.suffix.lower() in VIDEOS and not p.stem.lower().endswith('.part')]
    except (KeyError,OSError,RuntimeError):
        return []
    return [p for _,p in sorted(rows,key=lambda r:r[0],reverse=True)]

def about(path):
    """What the video factory wrote about it. A meme over a video has the caption of that video. {} when there is nothing."""
    first = re.sub(r'_meme(?: ?\(\d+\))?$','',path.stem)
    for stem in dict.fromkeys((path.stem,first)):
        try:
            data = json.loads(path.with_name(stem+'.json').read_text(encoding='utf-8'))
            if isinstance(data,dict):
                return data
        except (OSError,ValueError):
            pass
    return {}

def words(text):
    return re.findall(r'\w+',str(text).lower())

def pick(which=''):
    """The newest video, or the newest one with these words in its name or title. None when there is no such video."""
    wanted = [w for w in words(which) if w not in FILLER and w!='video']
    for path in videos():
        if not wanted:
            return path
        there = ' '.join(words(path.stem.replace('_',' '))+words(about(path).get('title') or ''))
        if all(re.search(r'\b'+re.escape(re.sub(r'(?:es|s)$','',w) if len(w)>4 else w),there) for w in wanted):
            return path
    return None

def caption(data):
    """The text for under the post, with the maker of the music when the licence asks for that."""
    post = data.get('post') if isinstance(data.get('post'),dict) else {}
    text = str(post.get('content') or '').strip()
    credit = [str(c) for c in data.get('credits') or [] if str(c).startswith('Music: ')]
    return '\n\n'.join(p for p in (text,'\n'.join(credit)) if p)[:COPY]

# ---- small enough ----

async def smaller(path,seconds,size,out):
    """A copy that Telegram takes. The picture is made smaller only when there are too few bits for a large one."""
    s = P('subtitle_tools')
    rate = AIM*8/max(seconds,1)-SOUND
    if rate<LOWEST:
        raise RuntimeError(f'{path.name} is {seconds/60:.0f} minutes long. That is too much for Telegram, which takes 50 MB. It is in {path.parent}.')
    rate = min(rate,12_000_000)
    side = min(min(size),1080 if rate>=1_500_000 else 720)//2*2
    shape = f'scale={side}:-2' if size[0]<=size[1] else f'scale=-2:{side}'
    for part in (1,.8):
        bits = round(rate*part)
        await s.run('-i',path,'-map','0:v:0','-map','0:a:0?','-vf',shape+',setsar=1','-c:v','libx264','-preset','fast','-pix_fmt','yuv420p','-b:v',bits,'-maxrate',round(bits*1.3),'-bufsize',bits*2,
                    '-c:a','aac','-b:a',SOUND,'-ar','48000','-movflags','+faststart','-y',out)
        if out.stat().st_size<=LIMIT:
            return out
    raise RuntimeError(f'I could not make {path.name} small enough for Telegram, which takes 50 MB. It is in {path.parent}.')

# ---- to the phone ----

async def deliver(path):
    """Sends it, and says what arrived."""
    tell = P('comfy_tools').tell
    data = about(path)
    look = await P('meme_editor').look(path)
    if not look['picture'] or not look['seconds'] or not all(look['size']):
        raise RuntimeError(f'There is no picture in {path.name}.')
    with tempfile.TemporaryDirectory(prefix='jarvis_phone_',ignore_cleanup_errors=True) as temp:
        file,shrunk = path,path.stat().st_size>LIMIT
        if shrunk:
            busy = P('comfy_tools').playing()
            if busy:
                raise RuntimeError(f'That video is too large for Telegram, and I cannot make it smaller while {busy}. Ask again afterwards.')
            await tell('Video · making a smaller copy for Telegram')
            file = await smaller(path,look['seconds'],look['size'],Path(temp)/'video.mp4')
            look = await P('meme_editor').look(file)
        await tell('Video · sending it to your phone')
        raw = await asyncio.to_thread(file.read_bytes)
        note = str(data.get('title') or path.stem)[:200]
        if data.get('visuals')=='comfyui':
            note += '\n\nBefore you post: TikTok wants "AI-generated content" switched on, under More options, because these pictures were made by AI.'
        if not telegram_bot.on():
            raise RuntimeError('I have no connection to Telegram right now.')
        try:
            await telegram_bot.app.bot.send_video(telegram_bot.USER,raw,caption=note,filename=path.stem+'.mp4',duration=round(look['seconds']),width=look['size'][0],height=look['size'][1],
                                                  supports_streaming=True,write_timeout=120,read_timeout=300,connect_timeout=20)
        except Exception as exc:                    # the kind only: the text of some errors holds the token
            telegram_bot.note('video not sent / '+telegram_bot.why(exc))
            if telegram_bot.why(exc)=='TimedOut':   # it may have arrived all the same, so it is not sent twice
                raise RuntimeError('Telegram did not confirm the video. Look on your phone before you ask again.') from None
            raise RuntimeError(f'Telegram did not take the video. It is in {path.parent}.') from None
    telegram_bot.note('sent / video')
    said = 'The video is on your phone.'+(' It is a smaller copy, because Telegram takes 50 MB at most.' if shrunk else '')
    text = caption(data)
    if not text:
        return said+' I have no caption for this one.'
    try:
        # As code, because a tap on that copies all of it
        await telegram_bot.send('<code>'+html.escape(text,quote=False)+'</code>',parse_mode='HTML')
    except Exception as exc:
        telegram_bot.note('caption not sent / '+telegram_bot.why(exc))
        return said+' The caption did not get through.'
    return said+' Tap the caption under it to copy it.'

@jarvis_tool('send_video_to_phone',"Send a finished video that Maya made to the user's own phone with Telegram, with its caption to copy. It cannot reach anybody else and posts nothing. "
             'Only when the user asks for it. Without which it is the newest video.',
             schema(which=dict(type='string',maxLength=100,description='Words from the name or title, only when the user named one, such as octopus')),'low')
async def send_video_to_phone(which=''):
    # What is wrong is returned and not raised, because a tool that fails after a direct sentence is only shown, not said aloud
    if not telegram_bot.on():
        return telegram_bot.SETUP if not (telegram_bot.TOKEN and telegram_bot.USER) else 'I have no connection to Telegram right now.'
    path = pick(which)
    if not path:
        return f'I have no finished video about {which}.' if which and videos() else 'There is no finished video yet. Make one first: write a video script, and then say build the video.'
    try:
        return await deliver(path)
    except (RuntimeError,OSError) as exc:
        activity.event('send_video_to_phone','failed / '+type(exc).__name__)
        return str(exc)[:400] if isinstance(exc,RuntimeError) else f'I could not read {path.name}.'

# ---- sentences ----

VERB = r'(?:send|text|forward|put|get|share|transfer|move|copy)'
WHICH = r"(?:the|that|this|my)(?P<{}>(?: [\w'-]+){{0,5}}?) video(?: (?:about|of|on|with) (?P<{}>[\w' -]{{2,60}}?))?"
TO = r'(?:to|on|onto|over to|via|by|through|in)'
PHONE = r'(?:my (?:phone|mobile|telegram)|telegram|me (?:on|by|via|in|over|through) telegram|my phone (?:on|by|via|over|through|with|using) telegram)'
END = r'(?: (?:now|again))?(?:,? (?:so (?:that )?i can|for me to|to|and i will|and i\'ll) (?:post|upload|share|put) (?:it )?(?:(?:on|to) )?(?:tik ?tok|instagram|youtube|insta)?(?: myself)?)?'
SEND = re.compile(rf"{VERB}(?: me)? {WHICH.format('a','b')} {TO} {PHONE}{END}|{VERB} {PHONE} {WHICH.format('c','d')}{END}",re.I)
FROM_PHONE = re.compile(rf"(?:send|give|show)(?: me)? {WHICH.format('a','b')}(?: here)?{END}",re.I)
IT = re.compile(rf"{VERB}(?: me)? (?:it|that|this) {TO} {PHONE}{END}",re.I)

def parse(text):
    """(tool, arguments) for "send that video to my phone", else None."""
    s = phrases.tidy(text)
    # Right after "Your video is ready", "send it to my phone" is about the video and not about that sentence
    if IT.fullmatch(s):
        return ('send_video_to_phone',{}) if telegram_bot.recent().strip().startswith('Your video is ready') else None
    m = SEND.fullmatch(s) or (FROM_PHONE.fullmatch(s) if registry.away() else None)
    if not m:
        return None
    got = m.groupdict()
    which = ' '.join(w for w in ((got.get('a') or got.get('c') or '')+' '+(got.get('b') or got.get('d') or '')).split() if w.lower() not in FILLER)
    if not which:
        return 'send_video_to_phone',{}
    # "Send the YouTube video to my phone" is about something else, unless there is a video with that name
    return ('send_video_to_phone',dict(which=which)) if pick(which) else None

_direct = agent.direct
def direct(text):
    return (parse(text) if len(text)<200 else None) or _direct(text)
agent.direct = direct

card = armory.BY.get('telegram')
if card and 'send_video_to_phone' not in card.tools:          # on the card of Telegram, so pausing that one pauses this too
    new = dataclasses.replace(card,tools=card.tools+('send_video_to_phone',))
    armory.CARDS = tuple(new if c is card else c for c in armory.CARDS)
    armory.BY['telegram'] = new
