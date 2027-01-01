"""TikTok in the page: finds out if someone is live, and passes the stream on to the player.

yt-dlp runs quietly as its own process. The player only talks to this PC, because TikTok refuses pages from elsewhere.
Everything that is fetched goes through fetching, so neither a stream nor a link can point back into the home network.
"""
import asyncio
import contextlib
import importlib
import json
import os
import re
import secrets
import subprocess
import sys
import threading
import time
from importlib.util import find_spec
from urllib.parse import urljoin,urlsplit
import activity
import fetching
from config import title,INTERFACE

HEADERS = {'User-Agent':'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36','Referer':'https://www.tiktok.com/','Origin':'https://www.tiktok.com'}
VENDOR = INTERFACE/'hud/vendor'
SETUP = 'Run Video-Obsidian-Setup.cmd once. Then I can open TikTok.'
current = None          # the stream that the page may fetch
doubt = None            # whose live did not open just now, and when: "yes, they are" looks again
_lock = threading.Lock()

class Problem(RuntimeError):
    """A sentence for the user."""
class Offline(Problem):
    pass
class Missing(Problem):
    pass

# ---- yt-dlp ----

async def ytdlp(*args,limit=35):
    """What yt-dlp prints. Its own settings files are not read, and it opens nothing."""
    if not find_spec('yt_dlp'):
        raise Problem(SETUP)
    proc = await asyncio.create_subprocess_exec(sys.executable,'-m','yt_dlp','--ignore-config','--no-playlist','--no-warnings','--no-progress','--socket-timeout','12','--retries','2',*args,
        env=dict(os.environ,PYTHONIOENCODING='utf-8',PYTHONUTF8='1'),creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    try:
        out,err = await asyncio.wait_for(proc.communicate(),limit)
    except asyncio.TimeoutError:
        raise Problem('TikTok did not answer in time.') from None
    finally:
        if proc.returncode is None:
            proc.kill()
            await proc.wait()
    if proc.returncode:
        text = err.decode('utf-8',errors='replace')
        if re.search(r'not currently live|livestream has ended|not live|is offline',text,re.I):
            raise Offline('They are not live at the moment, '+title()+'.')
        if re.search(r'HTTP Error 404|unable to find|does not exist|user not found|unable to extract .*(?:user|room)|unavailable|removed|private',text,re.I):
            raise Missing('I could not find that on TikTok.')
        raise Problem('TikTok did not let me look. If this keeps happening, run Video-Obsidian-Setup.cmd again to update the reader.')
    return out.decode('utf-8',errors='replace')

async def about(url,*args,limit=35):
    text = await ytdlp('--dump-json',*args,'--',url,limit=limit)
    try:
        return json.loads(next(line for line in text.splitlines() if line.startswith('{')))
    except (ValueError,StopIteration):
        raise Problem('TikTok gave an unclear answer.') from None

RANK = ['ao','origin','uhd','full_hd1','sd1','ld','sd2','sd','hd1','hd']        # better than hd costs a lot and is not visible in a window
def sources(info):
    """Every way to get this live, most likely one first. TikTok often gives HLS addresses that do not exist, so FLV comes first.
    HEVC comes last, because not every PC can show it in Firefox."""
    found = []
    for f in info.get('formats') or []:
        url,codec = str(f.get('url') or ''),str(f.get('vcodec') or '').lower()
        hls = 'm3u8' in str(f.get('protocol') or '') or '.m3u8' in urlsplit(url).path
        flv = not hls and (f.get('ext')=='flv' or urlsplit(url).path.endswith('.flv'))
        name = str(f.get('format_id') or '').lower()
        if not (hls or flv) or not url.startswith(('https://','http://')) or name.endswith('-ao') or codec=='none' or any(url==x['url'] for x in found):
            continue
        quality = name.split('-')[-1]
        headers = {k:v for k,v in (f.get('http_headers') or {}).items() if k.lower() in ('user-agent','accept','accept-language') and isinstance(v,str)}
        found.append(dict(url=url,kind='hls' if hls else 'flv',name=name[:30] or 'unnamed',headers=dict(HEADERS,**headers),
            rank=(not re.search(r'265|hevc|hev1|hvc1|bytevc',codec),flv,RANK.index(quality) if quality in RANK else 4)))
    return sorted(found,key=lambda x:x['rank'],reverse=True)

def codec_of(data):
    """'h264', 'hevc' or another name from the first bytes of an FLV stream, or '' when the picture has not begun yet."""
    if data[:3]!=b'FLV':
        raise OSError('not a video')
    at = int.from_bytes(data[5:9],'big')+4
    while at+12<=len(data):
        kind,size = data[at]&31,int.from_bytes(data[at+1:at+4],'big')
        if kind==9:
            first = data[at+11]
            if first&128:                      # the newer way to write it, with the name of the format
                four = data[at+12:at+16]
                return 'hevc' if four==b'hvc1' else 'h264' if four==b'avc1' else four.decode('ascii',errors='replace')
            return {7:'h264',12:'hevc'}.get(first&15,'other')
        at += 11+size+4
    return ''

def probe(source):
    """Does this address really send video? Returns the format, or raises OSError with the reason."""
    if source['kind']=='flv':
        data,until = b'',time.monotonic()+7
        for chunk in fetching.flow(source['url'],source['headers'],lambda:time.monotonic()>until):
            data += chunk
            found = codec_of(data) if len(data)>24 else ''
            if found or len(data)>1_500_000:
                return found or 'unknown'
        raise OSError('no picture')
    url = source['url']
    for _ in range(3):
        data,_,final = fetching.fetch(url,25_000_000,8,source['headers'],None)
        if data.lstrip()[:7]!=b'#EXTM3U':
            return 'h264' if len(data)>1000 else ''
        rows = [r.strip() for r in data.decode('utf-8',errors='replace').splitlines() if r.strip() and not r.startswith('#')]
        if not rows:
            raise OSError('empty list')
        url = urljoin(final,rows[-1] if '.m3u8' not in rows[0] else rows[0])
    raise OSError('no picture')

async def working(rows):
    """(the first source that sends video, the ones after it). What went wrong with the others is written in Logs."""
    spare = None
    for n,source in enumerate(rows[:8]):
        try:
            codec = await asyncio.to_thread(probe,source)
        except (OSError,ValueError) as exc:
            activity.event('tiktok video',f"{source['name']} / {str(exc)[:60] or type(exc).__name__}")
            continue
        activity.event('tiktok video',f"{source['name']} / {codec or 'unclear'}")
        if codec=='h264':
            return source,rows[n+1:]
        if spare is None:
            spare = source,rows[n+1:]
    return spare or (None,[])

# ---- is somebody live ----

ASK = dict(aid=1988,app_name='tiktok_web',device_platform='web_pc')
class Limited(Problem):
    pass

def api(url,**more):
    """One of TikTok's own answers for its website. ValueError when it says nothing useful."""
    from urllib.parse import urlencode
    data,_,_ = fetching.fetch(url+'?'+urlencode(dict(ASK,**more)),4_000_000,9,dict(HEADERS,Accept='application/json, text/plain, */*'))
    found = json.loads(data.decode('utf-8',errors='replace'))
    if not isinstance(found,dict):
        raise ValueError('no answer')
    return found

def dig(x,*keys):
    for k in keys:
        if isinstance(x,str):
            try:
                x = json.loads(x)
            except ValueError:
                return None
        x = x.get(k) if isinstance(x,dict) else None
    return x

def formats(*places):
    """The addresses in TikTok's answer, in the same form as yt-dlp gives them."""
    rows = []
    for place in places:
        for quality,stream in (dig(place,'pull_data','stream_data','data') or dig(place,'live_core_sdk_data','pull_data','stream_data','data') or {}).items():
            codec = dig(stream,'main','sdk_params','VCodec')
            for kind in ('flv','hls'):
                url = dig(stream,'main',kind)
                if url:
                    rows.append(dict(url=url,ext='flv' if kind=='flv' else 'mp4',protocol='https' if kind=='flv' else 'm3u8_native',format_id=f'{kind}-{quality}',vcodec=codec))
        if not isinstance(place,dict):
            continue
        for quality,url in (place.get('flv_pull_url') or {}).items() if isinstance(place.get('flv_pull_url'),dict) else ():
            rows.append(dict(url=url,ext='flv',protocol='https',format_id='flv-'+quality.lower(),vcodec=dig(place,'flv_pull_url_params',quality,'VCodec')))
        for key,ext in (('rtmp_pull_url','flv'),('hls_pull_url','mp4')):
            if place.get(key):
                rows.append(dict(url=place[key],ext=ext,protocol='https' if ext=='flv' else 'm3u8_native',format_id=key.split('_')[0]+'-pull',vcodec=dig(place,key+'_params','VCodec')))
    return [r for r in rows if isinstance(r['url'],str)]

def room_of(room):
    """(number of the room or '', status) in TikTok's answer about a user."""
    number = str(dig(room,'data','user','roomId') or '')
    status = dig(room,'data','liveRoom','status') or dig(room,'data','user','status')
    if status is None or not number.isdigit():
        if isinstance(dig(room,'data','user'),dict) and not number.strip('0'):
            raise Offline('not live')
        raise ValueError('unclear answer')
    return number,status

def judge(user,room,alive,more):
    """What yt-dlp would return. Offline only when TikTok clearly says so, twice."""
    _,status = room_of(room)
    if status==4 and alive is not True:
        raise Offline('not live')
    if status!=2 and alive is not True:
        raise ValueError(f'unclear status {status}')
    if isinstance(more,dict) and 'prompts' in more:
        raise Limited('limited')
    live = dig(room,'data','liveRoom')
    found = formats(more.get('stream_url') if isinstance(more,dict) else None,dig(live,'streamData'))
    if not found:
        raise ValueError('live, but no address')
    return dict(is_live=True,uploader=user,title=str(dig(live,'title') or dig(more,'title') or ''),webpage_url=f'https://www.tiktok.com/@{user}/live',formats=found)

def direct(user):
    """Ask TikTok itself."""
    room = api('https://www.tiktok.com/api-live/user/room/',uniqueId=user,sourceType=54)
    if room.get('message')=='user_not_found':
        raise Missing('I could not find that on TikTok.')
    return finish(user,room)

def finish(user,room):
    number,_ = room_of(room)
    alive,more = None,{}
    try:
        rows = api('https://webcast.tiktok.com/webcast/room/check_alive/',room_ids=number).get('data')
        alive = rows[0].get('alive') if isinstance(rows,list) and rows and isinstance(rows[0],dict) else None
    except (OSError,ValueError):
        pass
    try:
        more = api('https://webcast.tiktok.com/webcast/room/info/',room_id=number).get('data') or {}
    except (OSError,ValueError):
        pass
    return judge(user,room,alive,more)

def page(user):
    """The same facts from the public page of the live, as a browser gets it."""
    data,_,_ = fetching.fetch(f'https://www.tiktok.com/@{user}/live',4_000_000,9,dict(HEADERS,Accept='text/html,application/xhtml+xml'))
    m = re.search(r'<script id="SIGI_STATE" type="application/json">(.*?)</script>',data.decode('utf-8',errors='replace'),re.S)
    found = dig(m[1],'LiveRoom','liveRoomUserInfo') if m else None
    if not isinstance(found,dict):
        raise ValueError('page without facts')
    return finish(user,dict(data=found))

async def library(user):
    """Through TikTokLive, the library that already reads the chat."""
    if not find_spec('TikTokLive'):
        raise ValueError('no library')
    kit = await asyncio.to_thread(importlib.import_module,'TikTokLive')
    web = kit.TikTokLiveClient(unique_id='@'+user).web
    try:
        try:
            room = (await web.get(url='https://www.tiktok.com/api-live/user/room/',extra_params=dict(uniqueId=user,sourceType=54))).json()
        except Exception as exc:
            raise ValueError('library / '+type(exc).__name__) from None
        if dig(room,'message')=='user_not_found':
            raise Missing('I could not find that on TikTok.')
        number,_ = room_of(room)
        async def ask(name,**more):
            try:
                return dig((await web.get(url=f'https://webcast.tiktok.com/webcast/room/{name}/',extra_params=more)).json(),'data')
            except Exception:
                return None
        rows,more = await asyncio.gather(ask('check_alive',room_ids=number),ask('info',room_id=number))
        return judge(user,room,rows[0].get('alive') if isinstance(rows,list) and rows and isinstance(rows[0],dict) else None,more)
    finally:
        with contextlib.suppress(Exception):
            await web.close()

_first = 'direct'                # the way that gave a clear answer last time goes first
async def clear(user):
    """Three ways to ask the same question. The first clear answer counts. ValueError when none is clear."""
    global _first
    for name in sorted(('direct','library','page'),key=lambda n:n!=_first):
        try:
            found = await asyncio.wait_for(library(user),12) if name=='library' else await asyncio.to_thread(globals()[name],user)
        except Problem:
            _first = name
            raise
        except (OSError,ValueError,TypeError,AttributeError,asyncio.TimeoutError) as exc:
            activity.event('tiktok live',f'{name} / no clear answer / '+(str(exc)[:60] or type(exc).__name__))
            continue
        _first = name
        activity.event('tiktok live','live / '+name)
        return found
    raise ValueError('no clear answer')

def owner(url):
    """The user behind a short link from the TikTok app, or ''. Only the address it leads to is read."""
    for _ in range(4):
        found = re.search(r'tiktok\.com/@([\w.]{2,24})/live',url,re.I)
        if found:
            return found[1]
        try:
            data,_,url = fetching.once(url,3_000_000,time.monotonic()+8,HEADERS)
        except (OSError,ValueError):
            return ''
        if data is not None:
            return ''
    return ''

async def check(who,limit=35):
    """What TikTok knows about a live. who: a user name or an address. Raises Offline, Missing, Limited or Problem."""
    if re.match(r'https?://(?:(?:vm|vt)\.tiktok\.com|(?:www\.)?tiktok\.com/t)/',who,re.I):
        who = await asyncio.to_thread(owner,who) or who
    named = re.fullmatch(r'https://www\.tiktok\.com/@([\w.]{2,24})/live',who,re.I) or re.fullmatch(r'([\w.]{2,24})',who)
    if named:
        try:
            return await clear(named[1].lower())
        except Limited:
            activity.event('tiktok live','live / only for people who are signed in')
            raise Limited(f'@{named[1]} is live, but TikTok only shows this live to people who are signed in there, for example because of an age limit.') from None
        except Problem as exc:
            activity.event('tiktok live','not live' if isinstance(exc,Offline) else 'no such user')
            raise
        except ValueError:
            pass
    try:
        info = await about(who if '://' in who else f'https://www.tiktok.com/@{who}/live',limit=limit)
        if info.get('is_live') is False or info.get('live_status') in ('was_live','not_live'):
            raise Offline('not live')
        return info
    except Offline:
        # yt-dlp also says this when TikTok refuses to answer, so on its own it is not certain.
        activity.event('tiktok live','yt-dlp says not live')
        if named:
            raise Problem(f'TikTok did not tell me clearly if @{named[1]} is live. Try again in a minute, or copy the link of the live.') from None
        raise

async def resolve(who):
    """who: a user name or an address of TikTok."""
    if not (VENDOR/'hls.min.js').is_file() or not (VENDOR/'mpegts.js').is_file():
        raise Problem(SETUP)
    page = who if '://' in who else f'https://www.tiktok.com/@{who}/live'
    info = await check(who)
    chosen,rest = await working(sources(info))
    if not chosen and info.get('uploader'):
        # The live is there, but none of these addresses works. The other way may know more.
        try:
            known = {f['url'] for f in info['formats']}
            more = await about(page)
            chosen,rest = await working(sources(dict(formats=[f for f in more.get('formats') or [] if f.get('url') not in known])))
        except Problem:
            pass
    if not chosen:
        raise Problem('They are live, but TikTok does not send me the video now. Try again in a moment.')
    creator = str(info.get('uploader') or info.get('creator') or info.get('channel') or (re.search(r'@([\w.]+)',page) or ['','TikTok'])[1])
    user = re.search(r'tiktok\.com/@([\w.]{2,24})',page,re.I) or re.search(r'tiktok\.com/@([\w.]{2,24})',str(info.get('webpage_url') or ''),re.I)
    user = user[1].lower() if user else re.sub(r'[^\w.]','',creator).lower()
    return dict(user=user,id=secrets.token_hex(16),source=chosen,rest=rest,creator=creator,title=str(info.get('title') or creator+' live'),page=page,parts={},numbers={},next=0)

async def another(live,why):
    """The page could not play this source: take the next one that works. False when there is none."""
    activity.event('tiktok video',f"{live['source']['name']} / page: {why}")
    chosen,rest = await working(live['rest'])
    if not chosen or current is not live:
        return False
    with _lock:
        live.update(source=chosen,rest=rest,parts={},numbers={})
    return True

def start(live):
    global current
    stop()
    current = live

def stop():
    global current
    import tiktok_chat
    tiktok_chat.stop()
    current = None

# ---- passing it on ----

def number(live,url):
    with _lock:
        if url not in live['numbers']:
            live['next'] += 1
            live['numbers'][url],live['parts'][live['next']] = live['next'],url
            if len(live['parts'])>3000:           # a stream of many hours: the oldest pieces are gone anyway
                old = next(iter(live['parts']))
                live['numbers'].pop(live['parts'].pop(old),None)
        return live['numbers'][url]

def rewrite(live,text,base):
    """A playlist in which every address points to this PC."""
    here = lambda url:f'part?n={number(live,urljoin(base,url))}'
    rows = []
    for row in text.splitlines():
        row = row.strip()
        if row.startswith('#'):
            row = re.sub(r'URI="([^"]+)"',lambda m:'URI="'+here(m[1])+'"',row)
        elif row:
            row = here(row)
        rows.append(row)
    return '\n'.join(rows)+'\n'

def part(live,name,n=''):
    """(content type, bytes) of the playlist or one piece."""
    if name=='index.m3u8' and live['source']['kind']=='hls':
        url = live['source']['url']
    elif name=='part' and n.isdigit():
        url = live['parts'][int(n)]
    else:
        raise KeyError(name)
    data,kind,final = fetching.fetch(url,25_000_000,14,live['source']['headers'],None)
    if data.lstrip()[:7]==b'#EXTM3U':
        return 'application/vnd.apple.mpegurl',rewrite(live,data.decode('utf-8',errors='replace'),final).encode()
    if name=='index.m3u8':
        raise OSError('Not a playlist')
    return kind.split(';')[0] if re.match(r'(?:video|audio)/[\w.+-]+(?:;|$)',kind) else 'application/octet-stream',data

async def pieces(live):
    """An FLV stream has no pieces of its own, so it is passed on as it comes in."""
    loop,line,gone = asyncio.get_running_loop(),asyncio.Queue(64),threading.Event()
    source = live['source']
    stopped = lambda:gone.is_set() or current is not live or live['source'] is not source
    def read():
        end = None
        try:
            for chunk in fetching.flow(source['url'],source['headers'],stopped):
                asyncio.run_coroutine_threadsafe(line.put(chunk),loop).result(20)
        except Exception as exc:
            end = exc if isinstance(exc,OSError) else OSError('The stream stopped')
        if not gone.is_set():
            loop.call_soon_threadsafe(lambda:asyncio.ensure_future(line.put(end)))
    threading.Thread(target=read,daemon=True).start()
    try:
        while not stopped():
            try:
                chunk = await asyncio.wait_for(line.get(),1)
            except asyncio.TimeoutError:
                continue
            if chunk is None:
                return
            if isinstance(chunk,OSError):
                raise chunk
            yield chunk
    finally:
        gone.set()

# ---- how it is asked for ----

TT = r'(?:tik ?-?tok|tick ?-?tock|tic ?-?toc|tiktok\'?s)'
LIVE = r'(?:live(?: ?stream)?|stream)'
OPEN = r'(?:open|watch|play|show(?: me)?|start|put on|bring up|see|go to|join)(?: up)?'
USER = r"@?(?P<{}>[\w.][\w.'’ -]{{0,30}}?)"
WHO = (re.compile(rf"{OPEN} {USER.format('a')}(?P<own>['’]s|s['’])? {TT} {LIVE}",re.I),re.compile(rf"{OPEN} (?:the |a )?{TT} {LIVE} (?:(?:of|from|by|with|for)(?: (?:the )?(?:user|creator))?|user|creator|called|named) {USER.format('a')}",re.I),
       re.compile(rf"(?:{OPEN} |is ){USER.format('a')} (?:live )?(?:on {TT}(?: {LIVE})?|{LIVE} on {TT})(?: now| right now)?",re.I),re.compile(rf"{OPEN} {TT} {LIVE} {USER.format('a')}",re.I))
AGAIN = re.compile(r"(?:(?:yes|no|but|well|actually)[, ]+)*(?:they|he|she|it)(?:'?re|'?s| are| is)?(?: (?:really|definitely))?(?: (?:live|online|on))?(?: (?:right )?now)?|(?:please )?(?:check|look|try)(?: (?:it|that))? again|try (?:it )?(?:once more|one more time)",re.I)
THIS = re.compile(rf"{OPEN} (?:this|that|the|my|the copied)(?: copied)? (?:{TT} {LIVE}|{LIVE} (?:on|from) {TT}|{TT}(?: link)?)(?: (?:link|from (?:my |the )?clipboard))?",re.I)

# "Open this in TikTok live": words that point at something. They are never a name.
_FILL = r"(?:in|on|at|as|a|an|the|my|to|from|with|here|now|please|up|one|guy|girl|dude|man|woman|person|creator|user|streamer|account|profile|live|stream|link|video|page|clipboard|copied|thing|tik ?-?tok|for me)"
POINT = re.compile(rf"(?:{_FILL} )*(?:this|that|it|him|her|them|these)(?:['’]s)?(?: {_FILL}(?:['’]s)?)*|{_FILL}(?: {_FILL})*",re.I)

def link(text):
    """The address of a live in a text, else None."""
    m = re.search(r'https?://(?:www\.|m\.)?tiktok\.com/@([\w.]{2,24})/live\b|https?://(?:m\.|www\.)?tiktok\.com/share/live/(\d{5,25})|https?://((?:vm|vt)\.tiktok\.com/\w{5,20}|(?:www\.)?tiktok\.com/t/\w{5,20})',text or '',re.I)
    if not m:
        return None
    return f'https://www.tiktok.com/@{m[1]}/live' if m[1] else f'https://m.tiktok.com/share/live/{m[2]}' if m[2] else 'https://'+m[3]

def users(text):
    """User names have no spaces, and speech recognition cannot know that. The likely spellings, best first."""
    name = re.sub(r"['’]s$|['’]$",'',text.strip(' @.'),flags=re.I).lower().replace("'",'').replace('’','')
    found = [re.sub(r'[ -]','',name),re.sub(r'[ -]','_',name),re.sub(r'[ -]','.',name)]
    if name.endswith('s') and text.strip()[-1:].lower()=='s' and not re.search(r"['’]",text):
        found.insert(1,found[0][:-1])            # "charlies tiktok live"
    return [n for n in dict.fromkeys(found) if re.fullmatch(r'[a-z0-9_.]{2,24}',n)][:3]

def parse(s):
    """('tiktok_stream', arguments), else None. s is a tidied sentence."""
    url = link(s)
    if url:
        rest = re.sub(r'\S*tiktok\.com\S*','',s,flags=re.I).strip(' .?!:')
        return ('tiktok_stream',dict(user=url)) if ('/live' in url or re.search(r'\blive\b',rest,re.I)) and not re.search(r'summar|sum up|recap',rest,re.I) else None
    s = re.sub(r'\s+',' ',s).strip(' .?!')
    if doubt and time.time()-doubt[1]<120 and AGAIN.fullmatch(s):
        return 'tiktok_stream',dict(user=doubt[0])
    if THIS.fullmatch(s) or re.fullmatch(rf"{OPEN} (?:this|that|it|him|her|them)(?: (?:guy|girl|person|creator|user|one))?(?:['’]s)? (?:(?:in|on) (?:the |a )?)?{TT}(?: {LIVE})?(?: (?:for me|please|now))?",s,re.I):
        return 'tiktok_stream',{}
    for pattern in WHO:
        m = pattern.fullmatch(s)
        if m and POINT.fullmatch(m['a'].strip()) and re.search(r'\b(?:this|that|it|him|her|them)\b',m['a'],re.I):
            return 'tiktok_stream',{}
        if m and users(m['a']) and not re.fullmatch(r'(?:a|an|the|this|that|my|some|someone|anyone|it|me|tiktok)',m['a'].strip(),re.I):
            name = re.sub(r'(?: (?:on|in|at|the|a|over|up|live))+$','',m['a'].strip(),flags=re.I)       # "Alex on TikTok live"
            return 'tiktok_stream',dict(user=name+(m.groupdict().get('own') or ''))
    return None
